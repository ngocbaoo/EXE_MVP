"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import { Room, RoomEvent, Track, type RemoteParticipant, type RemoteTrack } from "livekit-client";
import axios from "axios";

import { api } from "@/lib/api";

export type LivekitInterviewState =
    | "idle"
    | "starting"
    | "connecting"
    | "ready"
    | "fallback"
    | "error";

type UseLivekitInterviewSessionParams = {
    sessionId: string;
    enabled: boolean;
    onFirstQuestion?: (text: string) => void;
};

type UseLivekitInterviewSessionResult = {
    state: LivekitInterviewState;
    error: string;
    agentState: string;
    roomName: string;
    remoteAiStream: MediaStream | null;
    localStream: MediaStream | null;
    start: () => Promise<void>;
    stop: (reason?: string) => Promise<void>;
};

function participantLooksLikeAi(participant: RemoteParticipant): boolean {
    const identity = (participant.identity || "").toLowerCase();
    return identity.includes("ai_interviewer") || identity.includes("interviewer");
}

function buildMediaStreamFromTrack(track: RemoteTrack): MediaStream | null {
    const mediaStreamTrack = track.mediaStreamTrack;
    if (!mediaStreamTrack) {
        return null;
    }
    const stream = new MediaStream();
    stream.addTrack(mediaStreamTrack);
    return stream;
}

function extractApiErrorMessage(error: unknown): string {
    if (axios.isAxiosError(error)) {
        const detail = error.response?.data?.detail || error.response?.data?.message;
        if (typeof detail === "string" && detail.trim()) {
            return detail.trim();
        }
    }
    if (error instanceof Error && error.message.trim()) {
        return error.message.trim();
    }
    return "Khong the khoi tao realtime session.";
}

export function useLivekitInterviewSession(
    params: UseLivekitInterviewSessionParams
): UseLivekitInterviewSessionResult {
    const { sessionId, enabled, onFirstQuestion } = params;
    const [state, setState] = useState<LivekitInterviewState>("idle");
    const [error, setError] = useState("");
    const [agentState, setAgentState] = useState("idle");
    const [roomName, setRoomName] = useState("");
    const [remoteAiStream, setRemoteAiStream] = useState<MediaStream | null>(null);
    const [localStream, setLocalStream] = useState<MediaStream | null>(null);
    const roomRef = useRef<Room | null>(null);
    const audioElementRef = useRef<HTMLAudioElement | null>(null);
    const startInFlightRef = useRef<Promise<void> | null>(null);

    const clearMedia = useCallback(() => {
        setRemoteAiStream(null);
        setLocalStream(null);
        if (audioElementRef.current) {
            audioElementRef.current.srcObject = null;
        }
    }, []);

    const ensureAudioElement = useCallback(() => {
        if (audioElementRef.current) {
            return audioElementRef.current;
        }
        const audio = document.createElement("audio");
        audio.autoplay = true;
        audio.style.display = "none";
        document.body.appendChild(audio);
        audioElementRef.current = audio;
        return audio;
    }, []);

    const attachRemoteAudio = useCallback(
        (track: RemoteTrack) => {
            if (track.kind !== Track.Kind.Audio) {
                return;
            }
            const stream = buildMediaStreamFromTrack(track);
            if (!stream) {
                return;
            }
            const audio = ensureAudioElement();
            audio.srcObject = stream;
            void audio.play().catch(() => undefined);
        },
        [ensureAudioElement]
    );

    const handleRemoteTrack = useCallback(
        (participant: RemoteParticipant, track: RemoteTrack) => {
            if (!participantLooksLikeAi(participant)) {
                return;
            }
            if (track.kind === Track.Kind.Video) {
                const stream = buildMediaStreamFromTrack(track);
                if (stream) {
                    setRemoteAiStream(stream);
                }
                return;
            }
            attachRemoteAudio(track);
        },
        [attachRemoteAudio]
    );

    const stop = useCallback(
        async (reason = "leave_page") => {
            startInFlightRef.current = null;
            const room = roomRef.current;
            roomRef.current = null;

            if (room) {
                try {
                    room.disconnect();
                } catch {
                    // Ignore disconnect errors.
                }
            }

            clearMedia();
            setRoomName("");
            setState("idle");
            setAgentState("idle");
            setError("");

            if (!enabled) {
                return;
            }
            try {
                await api.stopRealtimeSession({
                    session_id: sessionId,
                    reason,
                });
            } catch {
                // Keep UX smooth on page leave.
            }
        },
        [clearMedia, enabled, sessionId]
    );

    const start = useCallback(async () => {
        if (startInFlightRef.current) {
            await startInFlightRef.current;
            return;
        }

        const runStart = async () => {
            setError("");
            if (!enabled) {
                setState("fallback");
                setAgentState("legacy");
                return;
            }

            setState("starting");
            let startResult;
            try {
                startResult = await api.startRealtimeSession({
                    session_id: sessionId,
                    transport: "livekit_full",
                });
            } catch (err) {
                setState("fallback");
                setAgentState("legacy");
                setError(extractApiErrorMessage(err));
                return;
            }

            if (onFirstQuestion && startResult.first_question) {
                onFirstQuestion(startResult.first_question);
            }
            setAgentState(startResult.agent_status || "starting");
            if (startResult.fallback_mode === "legacy" || !startResult.room_url || !startResult.livekit_client_token) {
                setState("fallback");
                return;
            }

            setRoomName(startResult.room_name || "");
            setState("connecting");

            const room = new Room({
                adaptiveStream: true,
                dynacast: true,
            });
            roomRef.current = room;

            room
                .on(RoomEvent.TrackSubscribed, (track, _publication, participant) => {
                    handleRemoteTrack(participant, track);
                })
                .on(RoomEvent.DataReceived, (payload) => {
                    try {
                        const text = new TextDecoder().decode(payload);
                        const parsed = JSON.parse(text) as Record<string, unknown>;
                        const eventType = String(parsed.type || "");
                        if (eventType === "agent_state") {
                            setAgentState(String(parsed.state || "unknown"));
                        }
                    } catch {
                        // Ignore malformed data events.
                    }
                })
                .on(RoomEvent.Disconnected, () => {
                    setState((prev) => (prev === "idle" ? prev : "fallback"));
                });

            try {
                await room.connect(startResult.room_url, startResult.livekit_client_token);
            } catch (err) {
                setState("fallback");
                setError(extractApiErrorMessage(err));
                try {
                    await api.stopRealtimeSession({
                        session_id: sessionId,
                        reason: "connect_failed",
                    });
                } catch {
                    // Ignore cleanup errors.
                }
                return;
            }

            try {
                await room.localParticipant.setCameraEnabled(true);
                await room.localParticipant.setMicrophoneEnabled(true);
            } catch (err) {
                setState("fallback");
                setError(extractApiErrorMessage(err));
                try {
                    await api.stopRealtimeSession({
                        session_id: sessionId,
                        reason: "media_permission_failed",
                    });
                } catch {
                    // Ignore cleanup errors.
                }
                return;
            }

            const stream = new MediaStream();
            room.localParticipant.videoTrackPublications.forEach((pub) => {
                if (pub.track?.mediaStreamTrack) {
                    stream.addTrack(pub.track.mediaStreamTrack);
                }
            });
            setLocalStream(stream);
            setState("ready");
        };

        const inFlight = runStart().finally(() => {
            if (startInFlightRef.current === inFlight) {
                startInFlightRef.current = null;
            }
        });
        startInFlightRef.current = inFlight;
        await inFlight;
    }, [enabled, handleRemoteTrack, onFirstQuestion, sessionId]);

    return useMemo(
        () => ({
            state,
            error,
            agentState,
            roomName,
            remoteAiStream,
            localStream,
            start,
            stop,
        }),
        [state, error, agentState, roomName, remoteAiStream, localStream, start, stop]
    );
}
