"""Room tokens that also dispatch the Arzi voice agent into the new room."""

import json
import uuid
from datetime import timedelta

from livekit import api

from arzi.core.config import Settings


def create_session_token(settings: Settings, metadata: dict[str, object]) -> tuple[str, str]:
    """Return ``(room_name, jwt)`` for a fresh room with the agent dispatched into it.

    Identity and room are random ids: no personal data goes into LiveKit names or logs.
    """
    assert settings.livekit_api_key and settings.livekit_api_secret
    room = f"arzi-{uuid.uuid4().hex[:12]}"
    token = (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret.get_secret_value())
        .with_identity(f"user-{uuid.uuid4().hex[:8]}")
        .with_name("user")
        .with_ttl(timedelta(minutes=15))
        .with_grants(api.VideoGrants(room_join=True, room=room))
        .with_room_config(
            api.RoomConfiguration(
                agents=[
                    api.RoomAgentDispatch(
                        agent_name=settings.agent_name, metadata=json.dumps(metadata)
                    )
                ]
            )
        )
        .to_jwt()
    )
    return room, token
