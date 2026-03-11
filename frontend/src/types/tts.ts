export interface TTSRequest {
    text: string;
    voice?: string;
    output_type?: "url" | "base64";
}

export interface TTSResponse {
    audio_url: string;
    audio_base64?: string;
    mime_type?: string;
    sample_rate?: number;
}
