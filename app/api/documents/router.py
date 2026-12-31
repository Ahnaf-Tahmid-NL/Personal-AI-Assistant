from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.api.auth.controller import get_current_user
from app.api.documents.controller import (
    DocumentController,
    get_document_service,
)
from app.api.documents.service import DocumentService
from app.database.models.user import User
from app.schemas.document import DocumentItemResponse, DocumentUploadResponse

router = APIRouter(prefix="/documents", tags=["documents"])
controller = DocumentController()


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    conversation_id: int | None = Form(default=None),
    has_prompt: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> DocumentUploadResponse:
    return await controller.upload_document(
        file=file,
        user=current_user,
        service=service,
        conversation_id=conversation_id,
        has_prompt=has_prompt,
    )


@router.get(
    "/conversation/{conversation_id}",
    response_model=list[DocumentItemResponse],
)
async def list_conversation_documents(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> list[DocumentItemResponse]:
    return await controller.list_by_conversation(
        conversation_id=conversation_id,
        user=current_user,
        service=service,
    )


@router.get("/{document_id}/download")
async def download_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> Response:
    return await controller.download_document(
        document_id=document_id,
        user=current_user,
        service=service,
    )
