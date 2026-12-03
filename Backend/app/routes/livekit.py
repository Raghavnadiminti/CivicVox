from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, HTTPException, status
from livekit.api import (
    AccessToken,
    CreateAgentDispatchRequest,
    LiveKitAPI,
    VideoGrants,
)
from pydantic import BaseModel, Field

from app.core.config import get_settings

router = APIRouter(prefix="/api/v1/livekit", tags=["livekit"])


class LiveKitTokenRequest(BaseModel):
    room_name: str = Field(default="municipal-voice", min_length=2, max_length=120)
    participant_name: str = Field(default="Citizen", min_length=1, max_length=120)


class LiveKitTokenResponse(BaseModel):
    url: str
    token: str
    room_name: str


@router.post("/token", response_model=LiveKitTokenResponse)
async def create_livekit_token(payload: LiveKitTokenRequest) -> LiveKitTokenResponse:
    settings = get_settings()
    if not settings.livekit_url or not settings.livekit_api_key or not settings.livekit_api_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "livekit_not_configured",
                "detail": "LiveKit URL, API key, and API secret must be configured.",
            },
        )

    room_name = re.sub(r"[^a-zA-Z0-9_-]", "-", payload.room_name.strip())
    participant_name = " ".join(payload.participant_name.split())
    identity = f"citizen-{uuid.uuid4().hex[:12]}"

    token = (
        AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(identity)
        .with_name(participant_name)
        .with_grants(
            VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=True,
            )
        )
        .to_jwt()
    )

    api = LiveKitAPI(settings.livekit_url, settings.livekit_api_key, settings.livekit_api_secret)
    try:
        dispatch = await api.agent_dispatch.create_dispatch(
        CreateAgentDispatchRequest(
            agent_name="municipal-complaint-agent",
            room=room_name,
            metadata=participant_name,
            deployment="dev-d5a62a8c",
        )
    )

        print("AGENT DISPATCH CREATED:", dispatch, flush=True)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "agent_dispatch_failed",
                "detail": "The LiveKit voice agent could not be dispatched.",
            },
        ) from exc
    finally:
        await api.aclose()

    return LiveKitTokenResponse(url=settings.livekit_url, token=token, room_name=room_name)
