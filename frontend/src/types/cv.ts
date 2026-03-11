export interface CVProfile {
    skills: string[];
    experience_years: number;
    summary: string;
    candidate_summary?: string;
    experience?: Array<{
        company?: string | null;
        title?: string | null;
        start_date?: string | null;
        end_date?: string | null;
        highlights: string[];
    }>;
    projects?: Array<{
        name?: string | null;
        role?: string | null;
        tech_stack: string[];
        impact?: string | null;
        highlights: string[];
    }>;
    education?: Array<{
        school?: string | null;
        degree?: string | null;
        major?: string | null;
        graduation_year?: string | null;
    }>;
    strength_signals?: string[];
    risk_points?: string[];
    probe_questions?: string[];
    parse_status?: "ok" | "partial" | "failed";
    parse_warnings?: string[];
    sections?: Record<string, string>;
    raw_text_preview?: string | null;
}

export interface CVUploadResponse {
    cv_profile: CVProfile;
}
