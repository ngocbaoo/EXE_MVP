export interface ErrorResponse {
    status: "error";
    error_code: string;
    message: string;
    details?: Record<string, any>;
}
