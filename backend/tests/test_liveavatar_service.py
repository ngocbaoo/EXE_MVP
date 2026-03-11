from app.adapters.ai.liveavatar_service import LiveAvatarService


def test_liveavatar_service_parses_full_mode_fields_from_connection_meta():
    service = LiveAvatarService(api_key="test-key", mode="full")

    def fake_post(path, payload, headers=None):
        if path.endswith("/token"):
            return {
                "data": {
                    "session_id": "ext-1",
                    "session_token": "st-1",
                }
            }
        return {
            "data": {
                "session_id": "ext-1",
                "ws_url": "wss://avatar.example/ws",
                "connection_meta": {
                    "room_url": "wss://livekit.example/ws",
                    "room_name": "interview-room",
                    "client_token": "client-token",
                    "agent_token": "agent-token",
                    "token_source": "provider",
                },
            }
        }

    service._post = fake_post  # type: ignore[method-assign]
    result = service.start_session(session_id="s1")

    assert result["external_session_id"] == "ext-1"
    assert result["ws_url"] == "wss://avatar.example/ws"
    assert result["livekit_room_url"] == "wss://livekit.example/ws"
    assert result["livekit_room_name"] == "interview-room"
    assert result["livekit_client_token"] == "client-token"
    assert result["livekit_agent_token"] == "agent-token"
    assert result["token_source"] == "provider"
    assert result["connection_meta"]["session_token"] == "st-1"


def test_liveavatar_service_retries_start_path_when_primary_404():
    service = LiveAvatarService(
        api_key="test-key",
        mode="lite",
        start_path="/v1/session/start",  # wrong singular path -> should retry plural
    )
    called_paths: list[str] = []

    def fake_post(path, payload, headers=None):
        called_paths.append(path)
        if path.endswith("/token"):
            return {
                "data": {
                    "session_id": "ext-2",
                    "session_token": "st-2",
                }
            }
        if path == "/v1/session/start":
            raise RuntimeError('LiveAvatar HTTP 404: {"detail":"Not Found"}')
        if path == "/v1/sessions/start":
            return {
                "data": {
                    "session_id": "ext-2",
                    "ws_url": "wss://avatar.example/ws2",
                }
            }
        raise AssertionError(f"Unexpected path: {path}")

    service._post = fake_post  # type: ignore[method-assign]
    result = service.start_session(session_id="s2")

    assert result["external_session_id"] == "ext-2"
    assert result["ws_url"] == "wss://avatar.example/ws2"
    assert "/v1/session/start" in called_paths
    assert "/v1/sessions/start" in called_paths
