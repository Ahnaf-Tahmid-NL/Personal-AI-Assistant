from fastapi import Depends, HTTPException, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.documents.service import (
    ConversationNotFoundError,
    DocumentNotFoundError,
    DocumentService,
    FileTooLargeError,
    FileUploadLimitExceededError,
)
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.document import DocumentItemResponse, DocumentUploadResponse
from app.services.embedding_service import EmbeddingService
from app.services.storage_service import (
    StorageUploadError,
    SupabaseStorageService,
)
from app.services.text_extractor import UnsupportedFileTypeError

_embedding_service = EmbeddingService()
_storage_service = SupabaseStorageService()


def get_document_service(
    db: AsyncSession = Depends(get_db),
) -> DocumentService:
    return DocumentService(
        db=db,
        storage_service=_storage_service,
        embedding_service=_embedding_service,
    )


class DocumentController:
    async def upload_document(
        self,
        file: UploadFile,
        user: User,
        service: DocumentService,
        conversation_id: int | None = None,
        has_prompt: bool = False,
    ) -> DocumentUploadResponse:
        try:
            return await service.upload_and_index(
                user=user,
                file=file,
                conversation_id=conversation_id,
                has_prompt=has_prompt,
            )
        except UnsupportedFileTypeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except FileTooLargeError as exc:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=str(exc),
            ) from exc
        except FileUploadLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        except ConversationNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except StorageUploadError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc

    async def list_by_conversation(
        self,
        conversation_id: int,
        user: User,
        service: DocumentService,
    ) -> list[DocumentItemResponse]:
        try:
            return await service.list_by_conversation(user, conversation_id)
        except ConversationNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc

    async def download_document(
        self,
        document_id: int,
        user: User,
        service: DocumentService,
    ) -> Response:
        try:
            content, filename, media_type = await service.download_document(
                user, document_id
            )
            return Response(
                content=content,
                media_type=media_type,
                headers={
                    "Content-Disposition": f'attachment; filename="{filename}"'
                },
            )
        except DocumentNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc
        except StorageUploadError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
