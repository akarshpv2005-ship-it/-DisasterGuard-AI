from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.auth import require_user
from backend.services.chatbot_service import respond_to_message

router = APIRouter(
    tags=["disaster safety assistant"],
    dependencies=[Depends(require_user)],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@router.post("/api/chat")
def chat(body: ChatRequest) -> dict[str, str]:
    return {"reply": respond_to_message(body.message)}
