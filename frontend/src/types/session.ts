export enum SessionStatus {
    CREATED = "CREATED",
    CV_UPLOADED = "CV_UPLOADED",
    IN_PROGRESS = "IN_PROGRESS",
    COMPLETED = "COMPLETED",
    FAILED = "FAILED",
}

export interface SessionCreateRequest {
    user_name: string;
    role: string;
    level: string;
    language?: string;
}

export interface SessionCreateResponse {
    session_id: string;
    status: SessionStatus;
    max_turns: number;
}

export interface SessionEndRequest {
    session_id: string;
}

export interface SessionEndResponse {
    status: SessionStatus;
}
