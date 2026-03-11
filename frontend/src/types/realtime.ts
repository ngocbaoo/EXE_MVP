export interface RealtimeSessionStartRequest {
    session_id: string;
    transport?: "livekit_full" | "legacy";
}

export interface RealtimeSessionStartResponse {
    transport: string;
    session_id: string;
    room_url?: string | null;
    room_name?: string | null;
    livekit_client_token?: string | null;
    candidate_identity?: string | null;
    interviewer_identity?: string | null;
    avatar_external_session_id?: string | null;
    agent_status: string;
    token_source?: string | null;
    first_question: string;
    fallback_mode?: string | null;
}

export interface RealtimeSessionStopRequest {
    session_id: string;
    reason?: string;
}

export interface RealtimeSessionStopResponse {
    status: string;
    agent_status: string;
    avatar_status: string;
}

export interface RealtimeSessionStateResponse {
    session_id: string;
    transport?: string | null;
    room_url?: string | null;
    room_name?: string | null;
    token_source?: string | null;
    candidate_identity?: string | null;
    interviewer_identity?: string | null;
    avatar_status?: string | null;
    agent_status?: string | null;
    agent_error?: string | null;
    agent_last_heartbeat_at?: string | null;
}
