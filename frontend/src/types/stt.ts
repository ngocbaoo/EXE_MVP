export interface STTTranscribeResponse {
    text: string;
    language: string;
    source?: string;
    is_final?: boolean;
    provider?: string;
    latency_ms?: number;
    raw_text?: string;
    normalized_text?: string;
    corrections?: string[];
    prompt_version?: string;
    raw?: Record<string, unknown>;
}
