import { api } from '@/lib/api';
import { STTTranscribeResponse } from '@/types/stt';

export interface UploadAudioOptions {
    audioBlob: Blob;
    filename?: string;
    sessionId?: string;
    roleId?: string;
    browserInterim?: string;
    language?: string;
}

export const uploadAudioForTranscription = async (
    options: UploadAudioOptions
): Promise<STTTranscribeResponse> => {
    return api.transcribeAudio(options.audioBlob, options.filename || 'recording.webm', {
        sessionId: options.sessionId,
        roleId: options.roleId,
        browserInterim: options.browserInterim,
        language: options.language || 'vi',
    });
};
