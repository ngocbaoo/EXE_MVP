import React, { useState } from 'react';

export default function Recorder({ onRecordingComplete }: { onRecordingComplete: (audioBlob: Blob) => void }) {
    const [isRecording, setIsRecording] = useState(false);

    const toggleRecording = () => {
        // Basic placeholder for recording logic
        setIsRecording(!isRecording);
        if (isRecording) {
            // Simulate recording complete
            const emptyBlob = new Blob([], { type: 'audio/webm' });
            onRecordingComplete(emptyBlob);
        }
    };

    return (
        <div className="p-4 border rounded shadow-sm flex flex-col items-center">
            <button
                onClick={toggleRecording}
                className={`w-16 h-16 rounded-full flex items-center justify-center text-white ${isRecording ? 'bg-red-500 animate-pulse' : 'bg-red-400'}`}
            >
                {isRecording ? 'Dừng' : 'Ghi'}
            </button>
            <span className="mt-2 text-sm text-gray-500">{isRecording ? 'Đang ghi âm...' : 'Nhấn để ghi âm'}</span>
        </div>
    );
}
