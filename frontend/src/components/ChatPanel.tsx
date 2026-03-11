import React from 'react';

type Message = { id: string; role: 'user' | 'assistant'; text: string };

export default function ChatPanel({ messages }: { messages: Message[] }) {
    return (
        <div className="flex flex-col space-y-4 p-4 h-96 overflow-y-auto border rounded shadow-sm bg-gray-50">
            {messages.map((msg) => (
                <div
                    key={msg.id}
                    className={`p-3 rounded-lg max-w-[80%] ${msg.role === 'user' ? 'bg-blue-100 self-end text-right' : 'bg-white border self-start'}`}
                >
                    <span className="font-semibold block text-xs text-gray-500 mb-1">{msg.role === 'user' ? 'Bạn' : 'AI Phỏng Vấn'}</span>
                    <p>{msg.text}</p>
                </div>
            ))}
            {messages.length === 0 && (
                <div className="text-center text-gray-400 mt-20">Chưa có tin nhắn nào.</div>
            )}
        </div>
    );
}
