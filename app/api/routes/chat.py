# =============================================================================
# MCP NEXUS — Chat Route (SSE Streaming)
# =============================================================================
#
# PURPOSE:
# --------
# Streams the LLM response back to the frontend via Server-Sent Events (SSE).
# Includes proper error handling for API failures with user-friendly messages.
# =============================================================================

import json
import logging
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional

from app.services.llm_orchestrator import LLMOrchestrator, get_llm_orchestrator

router = APIRouter()
logger = logging.getLogger("nexus.api.chat")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    prompt: str
    history: List[ChatMessage] = []


@router.post("/stream")
async def chat_stream(
    request: Request,
    chat_req: ChatRequest,
    orchestrator: LLMOrchestrator = Depends(get_llm_orchestrator),
):
    """
    Streams the LLM response, including tool execution statuses, back to the client via SSE.

    The orchestrator handles retry + fallback internally, so this route just
    streams whatever the orchestrator yields and catches any remaining errors.
    """

    async def event_generator():
        try:
            history_dicts = [{"role": msg.role, "content": msg.content} for msg in chat_req.history]

            # The orchestrator yields dictionaries that we serialize to JSON and format as SSE
            async for chunk in orchestrator.generate_response(chat_req.prompt, history_dicts):
                if await request.is_disconnected():
                    logger.info("Client disconnected from chat stream")
                    break

                data = json.dumps(chunk)
                yield f"data: {data}\n\n"

        except Exception as e:
            logger.error("Error in chat stream: %s", e, exc_info=True)

            # Provide user-friendly error messages based on exception type
            error_message = _format_error_message(e)
            error_data = json.dumps({"type": "error", "message": error_message})
            yield f"data: {error_data}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


def _format_error_message(error: Exception) -> str:
    """Convert exceptions into user-friendly error messages."""
    error_str = str(error)

    if "503" in error_str or "UNAVAILABLE" in error_str:
        return (
            "⚠️ The cloud LLM is temporarily unavailable (503). "
            "The system attempted automatic retry and fallback. "
            "Please wait 30 seconds and try again."
        )
    elif "429" in error_str or "rate" in error_str.lower() or "quota" in error_str.lower():
        return (
            "⏳ Rate limit exceeded on the LLM API. "
            "Please wait ~60 seconds for the limit to reset, then try again. "
            "Tip: Ollama (local) has no rate limits — it will be used automatically as a fallback if running."
        )
    elif "401" in error_str or "auth" in error_str.lower():
        return "🔑 Invalid API key. Please check your .env file and restart the server."
    elif "connection" in error_str.lower() or "connect" in error_str.lower():
        return (
            "🔌 Cannot connect to any LLM provider. "
            "Please check your internet connection. "
            "For local inference, start Ollama: set CUDA_VISIBLE_DEVICES=-1 && ollama serve"
        )
    else:
        return f"An error occurred: {error_str}"
