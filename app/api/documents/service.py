import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.models.user import User
from app.database.repositories.conversation_repository import (
    ConversationRepository,
)
from app.database.repositories.document_repository import DocumentRepository
from app.database.repositories.user_role_repository import UserRoleRepository
from app.schemas.document import DocumentItemResponse, DocumentUploadResponse
from app.services.chunking_service import chunk_by_paragraph
from app.services.embedding_service import EmbeddingService
from app.services.storage_service import SupabaseStorageService
from app.services.text_extractor import (
    ALLOWED_EXTENSIONS,
    UnsupportedFileTypeError,
    extract_text,
    get_file_extension,
)

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB

DEFAULT_MAX_FILE_UPLOADS_PER_CHAT = {
    "free": 1,
    "tier-1": 3,
    "tier-2": 10,
    "admin": 10,
}


class FileTooLargeError(Exception):
    pass


class FileUploadLimitExceededError(Exception):
    pass


class ConversationNotFoundError(Exception):
    pass


class DocumentNotFoundError(Exception):
    pass


class DocumentService:
    """Handles file validation, Supabase upload, chunking, and vectorization."""

    def __init__(
        self,
        db: AsyncSession,
        storage_service: SupabaseStorageService,
        embedding_service: EmbeddingService,
    ) -> None:
        self.db = db
        self.storage_service = storage_service
        self.embedding_service = embedding_service
        self.document_repo = DocumentRepository(db)
        self.conversation_repo = ConversationRepository(db)
        self.user_role_repo = UserRoleRepository(db)

    async def get_upload_limit(self, user: User) -> int:
        tier_name = user.subscription or "free"
        user_role = await self.user_role_repo.get_by_role(tier_name)
        if user_role is not None:
            return user_role.max_file_uploads_per_chat
        return DEFAULT_MAX_FILE_UPLOADS_PER_CHAT.get(tier_name, 1)

    async def upload_and_index(
        self,
        user: User,
        file: UploadFile,
        conversation_id: int | None = None,
        has_prompt: bool = False,
    ) -> DocumentUploadResponse:
        filename = Path(file.filename or "untitled").name
        ext = get_file_extension(filename)
        if ext not in ALLOWED_EXTENSIONS:
            supported = ", ".join(sorted(ALLOWED_EXTENSIONS))
            raise UnsupportedFileTypeError(
                f"Unsupported file type '{ext or 'unknown'}'. "
                f"Currently supported: {supported}"
            )

        if conversation_id is not None:
            conversation = await self.conversation_repo.get_by_id_and_user(
                conversation_id, user.id
            )
            if conversation is None:
                raise ConversationNotFoundError("Conversation not found.")

            upload_limit = await self.get_upload_limit(user)
            current_uploads = await self.document_repo.count_by_conversation(
                user.id, conversation_id
            )
            if current_uploads >= upload_limit:
                raise FileUploadLimitExceededError(
                    f"File upload limit of {upload_limit} per chat reached "
                    f"for your tier."
                )

        content = await file.read()
        file_size = len(content)
        if file_size == 0:
            raise ValueError("Uploaded file is empty.")
        if file_size > MAX_FILE_SIZE_BYTES:
            raise FileTooLargeError("File size exceeds the 50 MB limit.")

        # Extract text & chunk paragraph-wise before persisting
        text = extract_text(filename, content)
        paragraphs = chunk_by_paragraph(text)
        if not paragraphs:
            raise ValueError("No readable text content found in the file.")

        # Upload raw file to Supabase Object Storage
        content_type = file.content_type or "text/plain"
        object_path = f"users/{user.id}/{uuid.uuid4().hex}_{filename}"
        stored_path = await self.storage_service.upload_file(
            object_path=object_path,
            content=content,
            content_type=content_type,
        )

        # If uploaded at the start of a new chat, create the conversation now
        created_conversation_title: str | None = None
        if conversation_id is None:
            created_conversation_title = "New chat" if has_prompt else filename
            conversation = await self.conversation_repo.create(
                user.id, title=created_conversation_title
            )
            conversation_id = conversation.id

        # Save document record
        document = await self.document_repo.create_document(
            user_id=user.id,
            conversation_id=conversation_id,
            file_name=filename,
            file_type=ext.lstrip(".") or content_type,
            file_path=stored_path,
            file_size=file_size,
            storage_provider="supabase",
        )

        # Vectorize chunks locally with HuggingFace model
        embeddings = await self.embedding_service.embed_texts(paragraphs)
        chunk_records = [
            {
                "chunk_index": idx,
                "content": chunk_text,
                "embedding": embedding,
                "metadata": {
                    "file_name": filename,
                    "file_type": ext.lstrip("."),
                    "chunk_index": idx,
                    "char_count": len(chunk_text),
                    "embedding_model": settings.EMBEDDING_MODEL_NAME,
                },
            }
            for idx, (chunk_text, embedding) in enumerate(
                zip(paragraphs, embeddings)
            )
        ]
        await self.document_repo.create_chunks(document.id, chunk_records)

        await self.db.commit()
        await self.db.refresh(document)

        return DocumentUploadResponse(
            id=document.id,
            user_id=document.user_id,
            conversation_id=document.conversation_id,
            conversation_title=created_conversation_title,
            file_name=document.file_name,
            file_type=document.file_type,
            file_path=document.file_path,
            file_size=document.file_size,
            storage_provider=document.storage_provider,
            chunk_count=len(chunk_records),
            created_at=document.created_at,
        )

    async def list_by_conversation(
        self, user: User, conversation_id: int
    ) -> list[DocumentItemResponse]:
        conversation = await self.conversation_repo.get_by_id_and_user(
            conversation_id, user.id
        )
        if conversation is None:
            raise ConversationNotFoundError("Conversation not found.")
        docs = await self.document_repo.list_by_conversation(
            user.id, conversation_id
        )
        return [DocumentItemResponse.model_validate(d) for d in docs]

    async def download_document(
        self, user: User, document_id: int
    ) -> tuple[bytes, str, str]:
        document = await self.document_repo.get_by_id_and_user(
            document_id, user.id
        )
        if document is None:
            raise DocumentNotFoundError("Document not found.")
        content = await self.storage_service.download_file(document.file_path)
        media_type = (
            "text/plain; charset=utf-8"
            if document.file_type == "txt"
            else "application/octet-stream"
        )
        return content, document.file_name, media_type
