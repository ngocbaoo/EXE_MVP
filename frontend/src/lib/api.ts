import axios from 'axios';
import { SessionCreateRequest, SessionCreateResponse, SessionEndRequest, SessionEndResponse } from '../types/session';
import { CVUploadResponse } from '../types/cv';
import { InterviewNextTurnRequest, InterviewNextTurnResponse, InterviewStartRequest, InterviewStartResponse } from '../types/interview';
import { FinalReport } from '../types/report';
import { STTTranscribeResponse } from '../types/stt';
import { TTSRequest, TTSResponse } from '../types/tts';
import { AvatarSessionEndRequest, AvatarSessionEndResponse, AvatarSessionStartRequest, AvatarSessionStartResponse } from '../types/avatar';
import {
    RealtimeSessionStartRequest,
    RealtimeSessionStartResponse,
    RealtimeSessionStateResponse,
    RealtimeSessionStopRequest,
    RealtimeSessionStopResponse,
} from '../types/realtime';

type TranscribeAudioOptions = {
    sessionId?: string;
    roleId?: string;
    browserInterim?: string;
    language?: string;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8787/api';

const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

export const api = {
    createSession: async (data: SessionCreateRequest) => {
        const res = await apiClient.post<SessionCreateResponse>('/session/create', data);
        return res.data;
    },
    uploadCV: async (sessionId: string, file: File) => {
        const formData = new FormData();
        formData.append('session_id', sessionId);
        formData.append('file', file);
        const res = await apiClient.post<CVUploadResponse>('/cv/upload', formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
        });
        return res.data;
    },
    startInterview: async (data: InterviewStartRequest) => {
        const res = await apiClient.post<InterviewStartResponse>('/interview/start', data);
        return res.data;
    },
    nextTurn: async (data: InterviewNextTurnRequest) => {
        const res = await apiClient.post<InterviewNextTurnResponse>('/interview/next-turn', data);
        return res.data;
    },
    transcribeAudio: async (
        audioBlob: Blob,
        filename = 'recording.webm',
        options: TranscribeAudioOptions = {}
    ) => {
        const formData = new FormData();
        formData.append('audio_file', audioBlob, filename);
        if (options.sessionId) {
            formData.append('session_id', options.sessionId);
        }
        if (options.roleId) {
            formData.append('role_id', options.roleId);
        }
        if (options.browserInterim) {
            formData.append('browser_interim', options.browserInterim);
        }
        formData.append('language', options.language || 'vi');

        const res = await apiClient.post<STTTranscribeResponse>('/stt/transcribe', formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
        });
        return res.data;
    },
    synthesizeTTS: async (data: TTSRequest) => {
        const res = await apiClient.post<TTSResponse>('/tts', data);
        return res.data;
    },
    startAvatarSession: async (data: AvatarSessionStartRequest) => {
        const res = await apiClient.post<AvatarSessionStartResponse>('/avatar/session/start', data);
        return res.data;
    },
    endAvatarSession: async (data: AvatarSessionEndRequest) => {
        const res = await apiClient.post<AvatarSessionEndResponse>('/avatar/session/end', data);
        return res.data;
    },
    startRealtimeSession: async (data: RealtimeSessionStartRequest) => {
        const res = await apiClient.post<RealtimeSessionStartResponse>('/realtime/session/start', data);
        return res.data;
    },
    stopRealtimeSession: async (data: RealtimeSessionStopRequest) => {
        const res = await apiClient.post<RealtimeSessionStopResponse>('/realtime/session/stop', data);
        return res.data;
    },
    getRealtimeSessionState: async (sessionId: string) => {
        const res = await apiClient.get<RealtimeSessionStateResponse>(`/realtime/session/${sessionId}/state`);
        return res.data;
    },
    endSession: async (data: SessionEndRequest) => {
        const res = await apiClient.post<SessionEndResponse>('/session/end', data);
        return res.data;
    },
    getReport: async (sessionId: string) => {
        const res = await apiClient.get<FinalReport>(`/session/${sessionId}/report`);
        return res.data;
    },
};
