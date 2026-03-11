import { useCallback, useMemo, useRef, useState } from "react";

import { api } from "@/lib/api";

export type AiAvatarVisualMode = "phase1_local" | "phase2_liveavatar";
export type AiAvatarState = "idle" | "connecting" | "ready" | "speaking" | "error" | "fallback";

export type SpeakPayload = {
    text: string;
    audioBase64?: string;
    mimeType?: string;
    sampleRate?: number;
};

type UseAiAvatarParams = {
    sessionId: string;
    visualMode: AiAvatarVisualMode;
    avatarId: string;
};

type UseAiAvatarResult = {
    state: AiAvatarState;
    error: string;
    externalSessionId: string | null;
    remoteVideoUrl: string | null;
    connectionMeta: Record<string, unknown> | null;
    start: () => Promise<void>;
    stop: () => Promise<void>;
    beginSpeaking: (payload: SpeakPayload) => Promise<void>;
    endSpeaking: () => void;
};

function decodeBase64ToArrayBuffer(base64: string): ArrayBuffer {
    const clean = (base64 || "").trim();
    if (!clean) {
        return new ArrayBuffer(0);
    }
    const raw = atob(clean);
    const bytes = new Uint8Array(raw.length);
    for (let index = 0; index < raw.length; index += 1) {
        bytes[index] = raw.charCodeAt(index);
    }
    return bytes.buffer;
}

function encodeBytesToBase64(bytes: Uint8Array): string {
    let binary = "";
    for (let i = 0; i < bytes.length; i += 1) {
        binary += String.fromCharCode(bytes[i]);
    }
    return btoa(binary);
}

async function wavToPcm16Base64(audioBase64: string, targetSampleRate = 24000): Promise<string> {
    if (!audioBase64) {
        return "";
    }
    const inputBuffer = decodeBase64ToArrayBuffer(audioBase64);
    if (inputBuffer.byteLength === 0) {
        return "";
    }

    const AudioContextCtor = window.AudioContext || (window as typeof window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioContextCtor) {
        return "";
    }

    const audioContext = new AudioContextCtor();
    try {
        const decoded = await audioContext.decodeAudioData(inputBuffer.slice(0));
        const sourceRate = decoded.sampleRate;
        const outputLength = Math.max(1, Math.round((decoded.length / sourceRate) * targetSampleRate));
        const pcm16 = new Int16Array(outputLength);

        for (let i = 0; i < outputLength; i += 1) {
            const sourcePos = (i * sourceRate) / targetSampleRate;
            const index0 = Math.floor(sourcePos);
            const index1 = Math.min(index0 + 1, decoded.length - 1);
            const frac = sourcePos - index0;

            let mixed = 0;
            for (let channel = 0; channel < decoded.numberOfChannels; channel += 1) {
                const data = decoded.getChannelData(channel);
                const sample = data[index0] * (1 - frac) + data[index1] * frac;
                mixed += sample;
            }
            mixed /= Math.max(1, decoded.numberOfChannels);
            const clamped = Math.max(-1, Math.min(1, mixed));
            pcm16[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
        }

        const pcmBytes = new Uint8Array(pcm16.buffer);
        return encodeBytesToBase64(pcmBytes);
    } finally {
        await audioContext.close().catch(() => undefined);
    }
}

export function useAiAvatar(params: UseAiAvatarParams): UseAiAvatarResult {
    const { sessionId, visualMode } = params;

    const [state, setState] = useState<AiAvatarState>("idle");
    const [error, setError] = useState("");
    const [externalSessionId, setExternalSessionId] = useState<string | null>(null);
    const [remoteVideoUrl, setRemoteVideoUrl] = useState<string | null>(null);
    const [connectionMeta, setConnectionMeta] = useState<Record<string, unknown> | null>(null);
    const wsRef = useRef<WebSocket | null>(null);
    const externalSessionIdRef = useRef<string | null>(null);

    const isLiveMode = useMemo(
        () => visualMode === "phase2_liveavatar",
        [visualMode]
    );

    const closeWebSocket = useCallback(() => {
        if (wsRef.current) {
            wsRef.current.onopen = null;
            wsRef.current.onclose = null;
            wsRef.current.onerror = null;
            wsRef.current.onmessage = null;
            try {
                wsRef.current.close();
            } catch {
                // Ignore closing errors.
            }
            wsRef.current = null;
        }
    }, []);

    const start = useCallback(async () => {
        setError("");
        if (!isLiveMode) {
            setState("ready");
            return;
        }

        setState("connecting");
        try {
            const started = await api.startAvatarSession({ session_id: sessionId });
            setExternalSessionId(started.external_session_id);
            externalSessionIdRef.current = started.external_session_id;
            setConnectionMeta(started.connection_meta || {});

            const maybeRemoteVideo =
                typeof started.connection_meta?.video_url === "string"
                    ? started.connection_meta.video_url
                    : typeof started.connection_meta?.stream_url === "string"
                        ? started.connection_meta.stream_url
                        : typeof started.connection_meta?.player_url === "string"
                            ? started.connection_meta.player_url
                            : null;
            setRemoteVideoUrl(maybeRemoteVideo || null);

            if (!started.ws_url) {
                setState("fallback");
                setError("Avatar session started but ws_url is missing.");
                return;
            }

            const ws = new WebSocket(started.ws_url);
            wsRef.current = ws;
            ws.onopen = () => {
                setState("ready");
                setError("");
            };
            ws.onerror = () => {
                setState("fallback");
                setError("Live avatar websocket error. Switched to local visual.");
            };
            ws.onclose = () => {
                setState((previous) => (previous === "idle" ? previous : "fallback"));
            };
        } catch (err) {
            setState("fallback");
            setError(err instanceof Error ? err.message : "Failed to initialize avatar session.");
        }
    }, [isLiveMode, sessionId]);

    const stop = useCallback(async () => {
        closeWebSocket();
        const external = externalSessionIdRef.current;
        externalSessionIdRef.current = null;
        setExternalSessionId(null);
        setRemoteVideoUrl(null);
        setConnectionMeta(null);
        setState("idle");
        setError("");

        if (!isLiveMode || !external) {
            return;
        }

        try {
            await api.endAvatarSession({
                session_id: sessionId,
                external_session_id: external,
            });
        } catch {
            // Ignore remote cleanup errors during page leave.
        }
    }, [closeWebSocket, isLiveMode, sessionId]);

    const beginSpeaking = useCallback(
        async (payload: SpeakPayload) => {
            setState("speaking");
            if (!isLiveMode || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
                return;
            }
            if (!payload.audioBase64) {
                return;
            }

            try {
                const pcm16Base64 = await wavToPcm16Base64(payload.audioBase64, 24000);
                if (!pcm16Base64) {
                    return;
                }

                wsRef.current.send(
                    JSON.stringify({
                        type: "agent.speak",
                        text: payload.text,
                        audio: {
                            encoding: "pcm_s16le",
                            sample_rate: 24000,
                            channels: 1,
                            data: pcm16Base64,
                        },
                    })
                );
            } catch (err) {
                setState("fallback");
                setError(err instanceof Error ? err.message : "Failed to stream voice to live avatar.");
            }
        },
        [isLiveMode]
    );

    const endSpeaking = useCallback(() => {
        setState((previous) => {
            if (previous === "fallback" || previous === "error") {
                return previous;
            }
            return "ready";
        });
    }, []);

    return {
        state,
        error,
        externalSessionId,
        remoteVideoUrl,
        connectionMeta,
        start,
        stop,
        beginSpeaking,
        endSpeaking,
    };
}
