export interface AvatarSessionStartRequest {
    session_id: string;
    quality?: string;
    encoding?: string;
    sandbox?: boolean;
}

export interface AvatarSessionStartResponse {
    provider: string;
    mode: string;
    avatar_id: string;
    external_session_id: string;
    ws_url: string;
    expires_at?: string | null;
    livekit_room_url?: string | null;
    livekit_room_name?: string | null;
    livekit_client_token?: string | null;
    livekit_agent_token?: string | null;
    token_source?: string | null;
    connection_meta: Record<string, unknown>;
}

export interface AvatarSessionEndRequest {
    session_id: string;
    external_session_id?: string;
}

export interface AvatarSessionEndResponse {
    status: string;
}
