import React, { useEffect, useRef } from 'react';

export default function AudioPlayer({ audioUrl }: { audioUrl: string | null }) {
    const audioRef = useRef<HTMLAudioElement>(null);

    useEffect(() => {
        if (audioUrl && audioRef.current) {
            audioRef.current.play().catch(e => console.error("Error playing audio", e));
        }
    }, [audioUrl]);

    if (!audioUrl) return null;

    return (
        <div className="mt-4 flex items-center p-3 border rounded bg-gray-50">
            <audio ref={audioRef} src={audioUrl} controls className="w-full" />
        </div>
    );
}
