"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import axios from "axios";

import AIInterviewerPane from "@/components/AIInterviewerPane";
import { AiAvatarState, useAiAvatar } from "@/hooks/useAiAvatar";
import { useLivekitInterviewSession } from "@/hooks/useLivekitInterviewSession";
import { api } from "@/lib/api";
import { uploadAudioForTranscription } from "@/lib/audioUpload";
import {
    createSpeechRecognitionController,
    SpeechRecognitionController,
} from "@/lib/speechRecognition";

type DebugState = {
    stage?: string;
    question_type?: string;
    topic_id?: string;
    depth_score?: number;
    evidence_tags?: string[];
    depth_tags?: string[];
};

function normalizeVisualMode(raw: string | undefined): "phase1_local" | "phase2_liveavatar" {
    return raw === "phase2_liveavatar" ? "phase2_liveavatar" : "phase1_local";
}

function normalizeTransport(raw: string | undefined): "livekit_full" | "legacy" {
    return raw === "livekit_full" ? "livekit_full" : "legacy";
}

function mapLivekitStateToAvatarState(state: string): AiAvatarState {
    if (state === "ready") {
        return "ready";
    }
    if (state === "starting" || state === "connecting") {
        return "connecting";
    }
    if (state === "fallback") {
        return "fallback";
    }
    if (state === "error") {
        return "error";
    }
    return "idle";
}

export default function InterviewPage({ params }: { params: { id: string } }) {
    const router = useRouter();
    const showDebugPanel = process.env.NEXT_PUBLIC_INTERVIEW_DEBUG === "true";
    const visualMode = normalizeVisualMode(process.env.NEXT_PUBLIC_AI_VISUAL_MODE);
    const transportMode = normalizeTransport(process.env.NEXT_PUBLIC_INTERVIEW_TRANSPORT);
    const useLivekitMode = transportMode === "livekit_full";
    const avatarId = (process.env.NEXT_PUBLIC_AI_AVATAR_ID || "licensed-pro").trim() || "licensed-pro";

    const [messages, setMessages] = useState<{ role: "assistant" | "user"; text: string }[]>([]);
    const [turnIndex, setTurnIndex] = useState(0);
    const [loading, setLoading] = useState(true);
    const [isRecording, setIsRecording] = useState(false);
    const [isCameraOn, setIsCameraOn] = useState(false);
    const [cameraError, setCameraError] = useState("");
    const [statusText, setStatusText] = useState("San sang");
    const [interimTranscript, setInterimTranscript] = useState("");
    const [lastDebug, setLastDebug] = useState<DebugState | null>(null);

    const mediaRecorderRef = useRef<MediaRecorder | null>(null);
    const streamRef = useRef<MediaStream | null>(null);
    const cameraStreamRef = useRef<MediaStream | null>(null);
    const cameraVideoRef = useRef<HTMLVideoElement | null>(null);
    const chunksRef = useRef<Blob[]>([]);
    const browserInterimRef = useRef("");
    const speechRecognitionRef = useRef<SpeechRecognitionController | null>(null);

    const legacyAvatar = useAiAvatar({
        sessionId: params.id,
        visualMode,
        avatarId,
    });
    const legacyAvatarStart = legacyAvatar.start;
    const legacyAvatarStop = legacyAvatar.stop;
    const legacyAvatarBeginSpeaking = legacyAvatar.beginSpeaking;
    const legacyAvatarEndSpeaking = legacyAvatar.endSpeaking;

    const handleLivekitFirstQuestion = useCallback((question: string) => {
        if (!question) {
            return;
        }
        setMessages((prev) => {
            if (prev.length > 0) {
                return prev;
            }
            return [{ role: "assistant", text: question }];
        });
    }, []);

    const livekit = useLivekitInterviewSession({
        sessionId: params.id,
        enabled: useLivekitMode,
        onFirstQuestion: handleLivekitFirstQuestion,
    });
    const livekitStart = livekit.start;
    const livekitStop = livekit.stop;

    const playAudioFromUrl = useCallback(async (url: string): Promise<void> => {
        if (!url) {
            throw new Error("Duong dan am thanh trong");
        }
        await new Promise<void>((resolve, reject) => {
            const audio = new Audio(url);
            audio.onended = () => resolve();
            audio.onerror = () => reject(new Error("Phat am thanh that bai"));
            audio.play().catch(reject);
        });
    }, []);

    const speakWithBrowserTTS = useCallback((text: string) => {
        if (!("speechSynthesis" in window)) {
            return Promise.resolve();
        }
        return new Promise<void>((resolve) => {
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = "vi-VN";
            utterance.rate = 1.0;
            utterance.onend = () => resolve();
            utterance.onerror = () => resolve();
            window.speechSynthesis.speak(utterance);
        });
    }, []);

    const stopCamera = useCallback(() => {
        cameraStreamRef.current?.getTracks().forEach((track) => track.stop());
        cameraStreamRef.current = null;
        if (cameraVideoRef.current) {
            cameraVideoRef.current.srcObject = null;
        }
    }, []);

    const startCamera = useCallback(async () => {
        if (!navigator.mediaDevices?.getUserMedia) {
            alert("Trinh duyet hien tai khong ho tro camera.");
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: "user",
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                },
                audio: false,
            });
            cameraStreamRef.current = stream;
            if (cameraVideoRef.current) {
                cameraVideoRef.current.srcObject = stream;
                cameraVideoRef.current.play().catch(() => undefined);
            }
            setIsCameraOn(true);
            setCameraError("");
        } catch (error) {
            console.error(error);
            setIsCameraOn(false);
            setCameraError("Khong the bat camera. Vui long kiem tra quyen trinh duyet.");
        }
    }, []);

    const toggleCamera = useCallback(async () => {
        if (isCameraOn) {
            stopCamera();
            setIsCameraOn(false);
            setCameraError("");
            return;
        }
        await startCamera();
    }, [isCameraOn, startCamera, stopCamera]);

    const speakAssistant = useCallback(
        async (text: string) => {
            const outputType = visualMode === "phase2_liveavatar" ? "base64" : "url";
            let ttsResult: Awaited<ReturnType<typeof api.synthesizeTTS>> | null = null;

            try {
                ttsResult = await api.synthesizeTTS({ text, output_type: outputType });
            } catch (error) {
                console.warn("TTS API failed, falling back to browser speech", error);
            }

            await legacyAvatarBeginSpeaking({
                text,
                audioBase64: ttsResult?.audio_base64,
                mimeType: ttsResult?.mime_type,
                sampleRate: ttsResult?.sample_rate,
            });

            try {
                const playableUrl =
                    ttsResult?.audio_url ||
                    (ttsResult?.audio_base64
                        ? `data:${ttsResult.mime_type || "audio/wav"};base64,${ttsResult.audio_base64}`
                        : "");

                if (playableUrl) {
                    await playAudioFromUrl(playableUrl);
                } else {
                    await speakWithBrowserTTS(text);
                }
            } catch {
                await speakWithBrowserTTS(text);
            } finally {
                legacyAvatarEndSpeaking();
            }
        },
        [legacyAvatarBeginSpeaking, legacyAvatarEndSpeaking, playAudioFromUrl, speakWithBrowserTTS, visualMode]
    );

    useEffect(() => {
        const bootstrapLegacy = async () => {
            setStatusText("Dang khoi tao...");
            try {
                const interview = await api.startInterview({ session_id: params.id });
                setMessages([{ role: "assistant", text: interview.first_question }]);
                await legacyAvatarStart();
                await speakAssistant(interview.first_question);
                setStatusText("San sang");
            } catch (err) {
                console.error(err);
                setStatusText("Co loi khoi tao.");
            } finally {
                setLoading(false);
            }
        };

        const bootstrapLivekit = async () => {
            setStatusText("Dang khoi tao room realtime...");
            try {
                await livekitStart();
                setStatusText("Dang ket noi phong phong van...");
            } catch (err) {
                console.error(err);
                setStatusText("Loi realtime, dang fallback.");
            } finally {
                setLoading(false);
            }
        };

        if (useLivekitMode) {
            void bootstrapLivekit();
        } else {
            void bootstrapLegacy();
        }

        return () => {
            streamRef.current?.getTracks().forEach((track) => track.stop());
            mediaRecorderRef.current = null;
            stopCamera();
            speechRecognitionRef.current?.dispose();
            speechRecognitionRef.current = null;
            window.speechSynthesis?.cancel();
            if (useLivekitMode) {
                void livekitStop("leave_page");
            } else {
                void legacyAvatarStop();
            }
        };
    }, [
        legacyAvatarStart,
        legacyAvatarStop,
        livekitStart,
        livekitStop,
        params.id,
        speakAssistant,
        stopCamera,
        useLivekitMode,
    ]);

    useEffect(() => {
        if (useLivekitMode && livekit.localStream && cameraVideoRef.current) {
            cameraVideoRef.current.srcObject = livekit.localStream;
            cameraVideoRef.current.play().catch(() => undefined);
            return;
        }
        if (!isCameraOn || !cameraVideoRef.current || !cameraStreamRef.current) {
            return;
        }
        cameraVideoRef.current.srcObject = cameraStreamRef.current;
        cameraVideoRef.current.play().catch(() => undefined);
    }, [isCameraOn, livekit.localStream, useLivekitMode]);

    useEffect(() => {
        if (!useLivekitMode) {
            return;
        }
        if (livekit.state === "starting" || livekit.state === "connecting") {
            setStatusText("Dang ket noi phong phong van...");
            return;
        }
        if (livekit.state === "ready") {
            setStatusText(`Realtime ready (${livekit.agentState || "listening"})`);
            return;
        }
        if (livekit.state === "fallback") {
            if (livekit.error) {
                const compact = livekit.error.length > 96 ? `${livekit.error.slice(0, 96)}...` : livekit.error;
                setStatusText(`Loi realtime: ${compact}`);
            } else {
                setStatusText("Realtime fallback, ban co the tiep tuc o che do du phong.");
            }
            return;
        }
        if (livekit.state === "error") {
            setStatusText("Realtime gap loi.");
        }
    }, [livekit.agentState, livekit.error, livekit.state, useLivekitMode]);

    useEffect(() => {
        if (!useLivekitMode || livekit.state !== "fallback") {
            return;
        }
        void legacyAvatarStart();
        return () => {
            void legacyAvatarStop();
        };
    }, [legacyAvatarStart, legacyAvatarStop, livekit.state, useLivekitMode]);

    const processAudioTurn = async (audioBlob: Blob, browserInterimHint: string) => {
        setLoading(true);
        setStatusText("Dang xu ly...");

        try {
            const currentQuestion = [...messages].reverse().find((m) => m.role === "assistant")?.text ?? "";

            setStatusText("Dang nhan dien giong noi...");
            const transcript = await uploadAudioForTranscription({
                audioBlob,
                sessionId: params.id,
                browserInterim: browserInterimHint,
                language: "vi",
            });
            const userText = (transcript.normalized_text || transcript.text || "").trim() || "...";

            setMessages((prev) => [...prev, { role: "user", text: userText }]);
            setStatusText("AI dang phan tich...");

            const nextTurn = await api.nextTurn({
                session_id: params.id,
                turn_index: turnIndex,
                current_question: currentQuestion,
                transcript_text: userText,
                transcript_raw_text: transcript.raw_text || userText,
                stt_provider: transcript.provider || transcript.source,
                stt_corrections: transcript.corrections || [],
                stt_input_quality:
                    transcript.raw && typeof transcript.raw.is_noise === "boolean" && transcript.raw.is_noise
                        ? "low"
                        : "high",
                stt_confidence:
                    transcript.raw && typeof transcript.raw.confidence === "number"
                        ? transcript.raw.confidence
                        : undefined,
            });

            setLastDebug({
                stage: nextTurn.stage,
                question_type: nextTurn.question_type,
                topic_id: nextTurn.topic_id,
                depth_score: nextTurn.depth_score,
                evidence_tags: nextTurn.evidence_tags,
                depth_tags: nextTurn.depth_tags,
            });

            setMessages((prev) => [...prev, { role: "assistant", text: nextTurn.assistant_text }]);
            setTurnIndex((prev) => prev + 1);

            setStatusText("AI dang phan hoi...");
            await speakAssistant(nextTurn.assistant_text);

            if (nextTurn.is_completed) {
                setStatusText("Dang hoan tat phien...");
                await api.endSession({ session_id: params.id });
                await legacyAvatarStop();
                router.push(`/report/${params.id}`);
                return;
            }

            setStatusText("San sang");
        } catch (error) {
            console.error(error);
            setStatusText("Co loi, vui long thu lai.");
            let detail = "Xu ly giong noi that bai. Vui long thu lai.";
            if (axios.isAxiosError(error)) {
                const message = error.response?.data?.message || error.response?.data?.detail;
                if (typeof message === "string" && message.trim()) {
                    detail = message.trim();
                }
            }
            alert(detail);
        } finally {
            browserInterimRef.current = "";
            setInterimTranscript("");
            setLoading(false);
        }
    };

    const startRecording = async () => {
        if (!navigator.mediaDevices?.getUserMedia) {
            alert("Trinh duyet hien tai khong ho tro ghi am micro.");
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            streamRef.current = stream;
            const recorder = new MediaRecorder(stream);
            mediaRecorderRef.current = recorder;
            chunksRef.current = [];

            if (!speechRecognitionRef.current) {
                speechRecognitionRef.current = createSpeechRecognitionController({
                    language: "vi-VN",
                    onInterim: (text) => {
                        browserInterimRef.current = text;
                        setInterimTranscript(text);
                    },
                    onError: (message) => {
                        console.warn("Loi nhan dien giong noi:", message);
                    },
                });
            }

            recorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    chunksRef.current.push(event.data);
                }
            };

            recorder.onstop = async () => {
                const mimeType = recorder.mimeType || "audio/webm";
                const audioBlob = new Blob(chunksRef.current, { type: mimeType });

                streamRef.current?.getTracks().forEach((track) => track.stop());
                streamRef.current = null;
                mediaRecorderRef.current = null;

                await processAudioTurn(audioBlob, browserInterimRef.current);
            };

            recorder.start();
            speechRecognitionRef.current.start();

            setIsRecording(true);
            setInterimTranscript("");
            browserInterimRef.current = "";
            setStatusText("Dang lang nghe...");
        } catch (error) {
            console.error(error);
            alert("Khong the truy cap micro. Vui long kiem tra quyen trinh duyet.");
            setStatusText("San sang");
        }
    };

    const stopRecording = () => {
        const recorder = mediaRecorderRef.current;
        if (!recorder || recorder.state === "inactive") {
            return;
        }
        speechRecognitionRef.current?.stop();
        recorder.stop();
        setIsRecording(false);
        setStatusText("Dang xu ly...");
    };

    const handleRecordToggle = async () => {
        if (useLivekitMode && livekit.state !== "fallback") {
            return;
        }
        if (loading && !isRecording) {
            return;
        }
        if (isRecording) {
            stopRecording();
            return;
        }
        await startRecording();
    };

    const latestAssistantText = [...messages].reverse().find((m) => m.role === "assistant")?.text || "";
    const latestUserText = [...messages].reverse().find((m) => m.role === "user")?.text || "";

    if (loading && messages.length === 0) {
        return <div className="min-h-screen bg-slate-950 p-8 text-white">Dang tai phien phong van...</div>;
    }

    const canManualFallback = !useLivekitMode || livekit.state === "fallback";
    const aiAvatarState = canManualFallback ? legacyAvatar.state : mapLivekitStateToAvatarState(livekit.state);
    const aiRemoteVideoStream = canManualFallback ? null : livekit.remoteAiStream;
    const aiRemoteVideoUrl = canManualFallback ? legacyAvatar.remoteVideoUrl : null;
    const showLivekitCandidateVideo = useLivekitMode && livekit.state !== "fallback";

    return (
        <div className="min-h-screen bg-slate-950 text-white p-4 md:p-6">
            <div className="mx-auto flex h-[calc(100vh-2rem)] max-w-6xl flex-col gap-4">
                <header className="rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3 backdrop-blur">
                    <div className="flex items-center justify-between gap-4">
                        <div>
                            <div className="text-xs uppercase tracking-wide text-slate-300">AI Interview Session</div>
                            <div className="text-sm text-slate-100">
                                {useLivekitMode ? "Phong van realtime hand-free voi AI" : "Phong van truc tiep voi tro ly AI"}
                            </div>
                        </div>
                        <div className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-200">
                            Trang thai: {statusText}
                        </div>
                    </div>
                </header>

                <div className="grid flex-1 min-h-0 grid-cols-1 gap-4 lg:grid-cols-2">
                    <AIInterviewerPane
                        avatarId={avatarId}
                        visualMode={visualMode}
                        avatarState={aiAvatarState}
                        latestAssistantText={latestAssistantText}
                        remoteVideoUrl={aiRemoteVideoUrl}
                        remoteVideoStream={aiRemoteVideoStream}
                        statusText={statusText}
                    />

                    <section className="relative overflow-hidden rounded-2xl border border-slate-700 bg-slate-900">
                        {showLivekitCandidateVideo ? (
                            livekit.localStream ? (
                                <video
                                    ref={cameraVideoRef}
                                    autoPlay
                                    playsInline
                                    muted
                                    className="h-full w-full object-cover"
                                />
                            ) : (
                                <div className="flex h-full min-h-[300px] items-center justify-center bg-slate-800">
                                    <div className="text-center">
                                        <div className="mb-2 text-sm text-slate-300">Dang ket noi camera/microphone</div>
                                        <div className="text-xs text-slate-400">Cho phep quyen camera va microphone neu trinh duyet yeu cau</div>
                                    </div>
                                </div>
                            )
                        ) : isCameraOn ? (
                            <video
                                ref={cameraVideoRef}
                                autoPlay
                                playsInline
                                muted
                                className="h-full w-full object-cover"
                            />
                        ) : (
                            <div className="flex h-full min-h-[300px] items-center justify-center bg-slate-800">
                                <div className="text-center">
                                    <div className="mb-2 text-sm text-slate-300">Camera dang tat</div>
                                    <div className="text-xs text-slate-400">Bat camera de mo phong phong van truc tiep</div>
                                </div>
                            </div>
                        )}

                        <div className="absolute left-3 top-3 rounded-full bg-black/50 px-3 py-1 text-xs">Ung vien</div>
                        {isRecording && canManualFallback && (
                            <div className="absolute right-3 top-3 rounded-full bg-red-600/90 px-3 py-1 text-xs">Dang ghi am</div>
                        )}
                        {(interimTranscript || latestUserText) && canManualFallback && (
                            <div className="absolute bottom-3 left-3 right-3 rounded-xl bg-black/55 p-3">
                                <div className="mb-1 text-xs uppercase tracking-wide text-slate-300">Phu de ung vien</div>
                                <p className="text-sm text-white">
                                    {isRecording && interimTranscript ? interimTranscript : latestUserText}
                                </p>
                            </div>
                        )}
                    </section>
                </div>

                <div className="rounded-2xl border border-slate-700 bg-slate-900/80 p-4">
                    {canManualFallback ? (
                        <>
                            <div className="flex flex-col items-center gap-3 sm:flex-row sm:justify-center">
                                <button
                                    onClick={handleRecordToggle}
                                    disabled={loading && !isRecording}
                                    className={`rounded-full px-6 py-3 text-sm font-medium text-white transition-transform active:scale-95 ${
                                        isRecording ? "bg-orange-500 hover:bg-orange-600" : "bg-red-500 hover:bg-red-600"
                                    } disabled:bg-gray-500`}
                                    title={isRecording ? "Dung ghi am" : "Bat dau ghi am"}
                                >
                                    {isRecording ? "Dung tra loi" : "Bat dau tra loi"}
                                </button>

                                <button
                                    onClick={toggleCamera}
                                    disabled={loading}
                                    className={`rounded-full px-6 py-3 text-sm font-medium text-white transition-transform active:scale-95 ${
                                        isCameraOn ? "bg-emerald-600 hover:bg-emerald-700" : "bg-slate-700 hover:bg-slate-600"
                                    } disabled:bg-gray-500`}
                                    title={isCameraOn ? "Tat camera" : "Bat camera"}
                                >
                                    {isCameraOn ? "Tat camera" : "Bat camera"}
                                </button>
                            </div>

                            <div className="mt-2 text-center text-xs text-slate-300">
                                {isRecording ? "Nhan 'Dung tra loi' de gui cho AI" : "Nhan 'Bat dau tra loi' de tra loi cau hoi hien tai"}
                            </div>
                        </>
                    ) : (
                        <div className="text-center text-sm text-slate-200">
                            Realtime hands-free dang bat. AI va ung vien dang trao doi theo turn-taking.
                        </div>
                    )}

                    {cameraError && <div className="mt-2 text-center text-xs text-rose-300">{cameraError}</div>}
                    {(useLivekitMode ? livekit.error : legacyAvatar.error) && (
                        <div className="mt-2 text-center text-xs text-amber-300">
                            {useLivekitMode ? "Realtime" : "Avatar"}: {useLivekitMode ? livekit.error : legacyAvatar.error}
                        </div>
                    )}
                </div>

                {showDebugPanel && (
                    <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-xs text-slate-200">
                        {lastDebug && (
                            <>
                                <div><b>stage:</b> {lastDebug.stage || "-"}</div>
                                <div><b>question_type:</b> {lastDebug.question_type || "-"}</div>
                                <div><b>topic_id:</b> {lastDebug.topic_id || "-"}</div>
                                <div><b>depth_score:</b> {typeof lastDebug.depth_score === "number" ? lastDebug.depth_score.toFixed(2) : "-"}</div>
                                <div><b>evidence:</b> {(lastDebug.evidence_tags || []).join(", ") || "-"}</div>
                                <div><b>depth_tags:</b> {(lastDebug.depth_tags || []).join(", ") || "-"}</div>
                            </>
                        )}
                        <div><b>transport:</b> {transportMode}</div>
                        <div><b>livekit_state:</b> {livekit.state}</div>
                        <div><b>livekit_agent_state:</b> {livekit.agentState}</div>
                        <div><b>avatar_state:</b> {aiAvatarState}</div>
                        <div><b>avatar_mode:</b> {visualMode}</div>
                        <div><b>avatar_remote:</b> {aiRemoteVideoStream || aiRemoteVideoUrl ? "yes" : "no"}</div>
                    </div>
                )}
            </div>
        </div>
    );
}
