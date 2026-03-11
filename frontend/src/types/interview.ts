export interface InterviewStartRequest {
    session_id: string;
}

export interface InterviewStartResponse {
    session_status: string;
    first_question: string;
}

export interface InterviewNextTurnRequest {
    session_id: string;
    turn_index: number;
    current_question: string;
    transcript_text: string;
    transcript_raw_text?: string;
    stt_input_quality?: string;
    stt_confidence?: number;
    stt_provider?: string;
    stt_corrections?: string[];
}

export interface InterviewNextTurnResponse {
    assistant_text: string;
    intent: string;
    focus: string;
    is_completed: boolean;
    stage?: string;
    question_type?: string;
    topic_id?: string;
    depth_score?: number;
    evidence_tags?: string[];
    depth_tags?: string[];
    planner_decision?: Record<string, unknown>;
    llm_decision?: Record<string, unknown>;
    detected_issues?: string[];
}
