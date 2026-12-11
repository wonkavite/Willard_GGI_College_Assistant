
import logging
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator
from fastapi.responses import StreamingResponse

from app.services.rag_pipeline import run_rag_pipeline


logger = logging.getLogger(__name__)


chat_router = APIRouter(
    prefix="/api",
    tags=["Chat"]
)


# ============================================================
# CHAT REQUEST SCHEMA
# ============================================================

class ChatRequest(BaseModel):
    user_id: UUID
    query: str = Field(min_length=1, max_length=5000)
    history: list[dict[str, str]] = Field(default_factory=list)
    timezone: str = "Asia/Kolkata"

    @field_validator("timezone", mode="before")
    @classmethod
    def validate_timezone(cls, value):
        if not isinstance(value, str) or not value.strip():
            return "Asia/Kolkata"

        timezone_name = value.strip()

        try:
            ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            return "Asia/Kolkata"

        return timezone_name


# ============================================================
# CHAT ENDPOINT
# ============================================================

@chat_router.post("/chat")
async def chat(request: ChatRequest):

    async def response_stream():
        try:
            async for chunk in run_rag_pipeline(
                query=request.query,
                history=request.history,
                timezone=request.timezone
            ):
                yield chunk
        except Exception:
            logger.exception("Chat response streaming failed")
            yield "WONKA_ERROR"
        else:
            yield "WONKA_COMPLETE"

    return StreamingResponse(
        response_stream(),
        media_type="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )
