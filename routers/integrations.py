"""Optional local/cloud transcription and YouTube OAuth integration endpoints."""
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel

from services import integrations

router = APIRouter(prefix="/api", tags=["integrations"])


class IntegrationInput(BaseModel):
    whisper_model: Optional[str] = None
    openai_key: Optional[str] = None
    youtube_client_id: Optional[str] = None
    youtube_client_secret: Optional[str] = None


@router.get("/integrations")
def integration_status():
    return integrations.status()


@router.post("/integrations")
def save_integrations(req: IntegrationInput):
    return integrations.configure(req.model_dump(exclude_none=True))


@router.post("/integrations/openai/clear")
def clear_openai_key():
    return integrations.clear_openai_key()


@router.post("/integrations/youtube/connect")
def connect_youtube():
    return integrations.start_youtube_oauth()


@router.post("/integrations/youtube/disconnect")
def disconnect_youtube():
    return integrations.disconnect_youtube()
