from fastapi import APIRouter, Depends

from app.api.auth.controller import get_current_user
from app.api.chat.controller import ChatController, get_chat_service
from app.api.chat.service import ChatService
from app.database.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])
controller = ChatController()


@router.post("", response_model=ChatResponse)
async def send_message(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    return await controller.send_message(payload, current_user, service)
