from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.document import Document
from app.database.models.document_chunk import DocumentChunk


class DocumentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def count_by_conversation(
        self, user_id: int, conversation_id: int
    ) -> int:
        result = await self.db.execute(
            select(func.count(Document.id)).where(
                Document.user_id == user_id,
                Document.conversation_id == conversation_id,
            )
        )
        return int(result.scalar_one())

    async def list_by_conversation(
        self, user_id: int, conversation_id: int
    ) -> list[Document]:
        result = await self.db.execute(
            select(Document)
            .where(
                Document.user_id == user_id,
                Document.conversation_id == conversation_id,
            )
            .order_by(Document.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_id_and_user(
        self, document_id: int, user_id: int
    ) -> Document | None:
        result = await self.db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def count_chunks_by_conversation(
        self,
        user_id: int,
        conversation_id: int,
        document_id: int | None = None,
    ) -> int:
        stmt = (
            select(func.count(DocumentChunk.id))
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                Document.user_id == user_id,
                Document.conversation_id == conversation_id,
            )
        )
        if document_id is not None:
            stmt = stmt.where(Document.id == document_id)
        result = await self.db.execute(stmt)
        return int(result.scalar_one())

    async def get_all_chunks_by_conversation(
        self,
        user_id: int,
        conversation_id: int,
        document_id: int | None = None,
    ) -> list[tuple[DocumentChunk, str]]:
        stmt = (
            select(DocumentChunk, Document.file_name)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                Document.user_id == user_id,
                Document.conversation_id == conversation_id,
            )
        )
        if document_id is not None:
            stmt = stmt.where(Document.id == document_id)
        stmt = stmt.order_by(Document.id.asc(), DocumentChunk.chunk_index.asc())
        result = await self.db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def search_similar_chunks(
        self,
        user_id: int,
        conversation_id: int,
        query_embedding: list[float],
        limit: int = 12,
        document_id: int | None = None,
    ) -> list[tuple[DocumentChunk, str]]:
        """Retrieve top relevant document chunks ordered by original sequence."""
        distance = DocumentChunk.embedding.cosine_distance(query_embedding)
        stmt = (
            select(DocumentChunk, Document.file_name)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                Document.user_id == user_id,
                Document.conversation_id == conversation_id,
            )
        )
        if document_id is not None:
            stmt = stmt.where(Document.id == document_id)
        stmt = stmt.order_by(distance.asc()).limit(limit)
        result = await self.db.execute(stmt)
        matches = [(row[0], row[1]) for row in result.all()]
        # Re-sort in reading order so the LLM can follow paragraphs sequentially
        matches.sort(key=lambda item: (item[0].document_id, item[0].chunk_index))
        return matches

    async def create_document(
        self,
        user_id: int,
        file_name: str,
        file_type: str,
        file_path: str,
        file_size: int,
        storage_provider: str = "supabase",
        conversation_id: int | None = None,
    ) -> Document:
        doc = Document(
            user_id=user_id,
            conversation_id=conversation_id,
            file_name=file_name,
            file_type=file_type,
            file_path=file_path,
            file_size=file_size,
            storage_provider=storage_provider,
        )
        self.db.add(doc)
        await self.db.flush()
        return doc

    async def create_chunks(
        self,
        document_id: int,
        chunks: list[dict[str, Any]],
    ) -> list[DocumentChunk]:
        records = [
            DocumentChunk(
                document_id=document_id,
                chunk_index=chunk["chunk_index"],
                content=chunk["content"],
                embedding=chunk["embedding"],
                chunk_metadata=chunk.get("metadata"),
            )
            for chunk in chunks
        ]
        self.db.add_all(records)
        await self.db.flush()
        return records
