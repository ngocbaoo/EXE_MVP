from __future__ import annotations

from typing import Optional


class LiveKitTokenResult:
    def __init__(
        self,
        *,
        room_url: str,
        room_name: str,
        client_token: str,
        agent_token: str,
        token_source: str,
    ):
        self.room_url = room_url
        self.room_name = room_name
        self.client_token = client_token
        self.agent_token = agent_token
        self.token_source = token_source


def _normalize_room_url(raw: str) -> str:
    value = (raw or "").strip().rstrip("/")
    if value.startswith("http://"):
        return "ws://" + value[len("http://") :]
    if value.startswith("https://"):
        return "wss://" + value[len("https://") :]
    return value


def mint_livekit_tokens(
    *,
    livekit_url: str,
    api_key: str,
    api_secret: str,
    room_name: str,
    candidate_identity: str,
    interviewer_identity: str,
) -> Optional[LiveKitTokenResult]:
    normalized_url = _normalize_room_url(livekit_url)
    if not normalized_url or not api_key or not api_secret or not room_name:
        return None

    try:
        from livekit import api  # type: ignore
    except Exception:
        return None

    try:
        candidate_token = (
            api.AccessToken(api_key, api_secret)
            .with_identity(candidate_identity)
            .with_name(candidate_identity)
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
            .to_jwt()
        )
        agent_token = (
            api.AccessToken(api_key, api_secret)
            .with_identity(interviewer_identity)
            .with_name(interviewer_identity)
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
            .to_jwt()
        )
    except Exception:
        return None

    return LiveKitTokenResult(
        room_url=normalized_url,
        room_name=room_name,
        client_token=candidate_token,
        agent_token=agent_token,
        token_source="self_managed",
    )
