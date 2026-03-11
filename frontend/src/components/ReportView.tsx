import React from 'react';

type ReportProps = {
    score: number;
    strengths: string[];
    weaknesses: string[];
};

export default function ReportView({ score, strengths, weaknesses }: ReportProps) {
    return (
        <div className="p-6 border rounded-lg bg-white shadow-md">
            <h2 className="text-2xl font-bold mb-4">Báo Cáo Phỏng Vấn</h2>

            <div className="mb-6 flex items-center justify-between">
                <span className="text-lg font-semibold">Điểm Tổng Quan:</span>
                <span className="text-3xl font-bold text-blue-600">{score}/100</span>
            </div>

            <div className="mb-4">
                <h3 className="text-xl font-semibold mb-2 text-green-700">Điểm Mạnh</h3>
                <ul className="list-disc pl-5">
                    {strengths.map((s, i) => <li key={i}>{s}</li>)}
                    {strengths.length === 0 && <li className="text-gray-400">Chưa có dữ liệu.</li>}
                </ul>
            </div>

            <div className="mb-4">
                <h3 className="text-xl font-semibold mb-2 text-orange-600">Điểm Cần Cải Thiện</h3>
                <ul className="list-disc pl-5">
                    {weaknesses.map((w, i) => <li key={i}>{w}</li>)}
                    {weaknesses.length === 0 && <li className="text-gray-400">Chưa có dữ liệu.</li>}
                </ul>
            </div>
        </div>
    );
}
