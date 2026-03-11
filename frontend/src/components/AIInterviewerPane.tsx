"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { AiAvatarState, AiAvatarVisualMode } from "@/hooks/useAiAvatar";

type AIInterviewerPaneProps = {
    avatarId: string;
    visualMode: AiAvatarVisualMode;
    avatarState: AiAvatarState;
    latestAssistantText: string;
    statusText: string;
    remoteVideoUrl?: string | null;
    remoteVideoStream?: MediaStream | null;
};

function statusBadgeColor(state: AiAvatarState): string {
    if (state === "speaking") {
        return "bg-emerald-500/20 text-emerald-200";
    }
    if (state === "connecting") {
        return "bg-amber-500/20 text-amber-200";
    }
    if (state === "fallback") {
        return "bg-orange-500/20 text-orange-200";
    }
    if (state === "error") {
        return "bg-rose-500/20 text-rose-200";
    }
    return "bg-blue-500/20 text-blue-200";
}

export default function AIInterviewerPane(props: AIInterviewerPaneProps) {
    const { avatarId, visualMode, avatarState, latestAssistantText, remoteVideoUrl, remoteVideoStream, statusText } = props;
    const [videoAssetError, setVideoAssetError] = useState(false);
    const remoteVideoRef = useRef<HTMLVideoElement | null>(null);

    const localVideoSrc = useMemo(() => {
        const file = avatarState === "speaking" ? "talking.mp4" : "idle.mp4";
        return `/avatars/${avatarId}/${file}`;
    }, [avatarId, avatarState]);

    const canRenderRemote = !!remoteVideoUrl || !!remoteVideoStream;

    useEffect(() => {
        if (!remoteVideoRef.current) {
            return;
        }
        if (!remoteVideoStream) {
            remoteVideoRef.current.srcObject = null;
            return;
        }
        remoteVideoRef.current.srcObject = remoteVideoStream;
        remoteVideoRef.current.play().catch(() => undefined);
    }, [remoteVideoStream]);

    return (
        <section className="relative overflow-hidden rounded-2xl border border-slate-700 bg-gradient-to-br from-slate-900 to-slate-800 p-4">
            <div className={`absolute right-3 top-3 rounded-full px-3 py-1 text-xs ${statusBadgeColor(avatarState)}`}>
                AI Interviewer ({avatarState})
            </div>

            <div className="flex h-full flex-col justify-between gap-4">
                <div className="relative flex flex-1 items-center justify-center overflow-hidden rounded-xl border border-slate-700 bg-slate-900/60">
                    {canRenderRemote ? (
                        <video
                            key={remoteVideoUrl || "stream"}
                            ref={remoteVideoRef}
                            src={remoteVideoStream ? undefined : remoteVideoUrl || undefined}
                            autoPlay
                            playsInline
                            muted
                            className="h-full w-full object-cover"
                            onError={() => setVideoAssetError(true)}
                        />
                    ) : !videoAssetError ? (
                        <video
                            key={localVideoSrc}
                            src={localVideoSrc}
                            autoPlay
                            loop
                            playsInline
                            muted
                            className="h-full w-full object-cover"
                            onError={() => setVideoAssetError(true)}
                        />
                    ) : (
                        <div className="flex h-full w-full items-center justify-center">
                            <div className="text-center">
                                <div className="text-3xl">AI</div>
                                <div className="mt-2 text-sm text-slate-300">
                                    AI interviewer visual fallback
                                </div>
                            </div>
                        </div>
                    )}

                    {avatarState === "speaking" && (
                        <div className="absolute bottom-3 right-3 rounded-full bg-emerald-600/80 px-3 py-1 text-xs">
                            Dang noi
                        </div>
                    )}
                </div>

                <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-3">
                    <div className="mb-1 text-xs uppercase tracking-wide text-slate-400">Cau hoi hien tai</div>
                    <p className="text-sm leading-relaxed text-slate-100">
                        {latestAssistantText || "He thong dang khoi tao buoi phong van..."}
                    </p>
                    <div className="mt-2 text-xs text-slate-400">Trang thai he thong: {statusText}</div>
                </div>
            </div>
        </section>
    );
}
