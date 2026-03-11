"use client";

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { FinalReport } from '@/types/report';

const DIMENSION_LABELS: Record<string, string> = {
    communication: 'Giao tiếp',
    clarity: 'Rõ ràng',
    confidence: 'Tự tin',
    relevance: 'Mức độ liên quan',
    problem_solving: 'Giải quyết vấn đề',
    role_fit: 'Phù hợp vị trí',
};

export default function ReportPage({ params }: { params: { id: string } }) {
    const [report, setReport] = useState<FinalReport | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.getReport(params.id)
            .then((res) => {
                setReport(res);
            })
            .catch((err) => {
                console.error(err);
            })
            .finally(() => {
                setLoading(false);
            });
    }, [params.id]);

    const strengths = Array.isArray(report?.full_report_json?.strengths) ? report?.full_report_json?.strengths : [];
    const weaknesses = Array.isArray(report?.full_report_json?.weaknesses) ? report?.full_report_json?.weaknesses : [];
    const dimensionScores = report?.full_report_json?.dimension_scores || {};
    const improvementPlan = Array.isArray(report?.full_report_json?.improvement_plan)
        ? report?.full_report_json?.improvement_plan
        : [];
    const sampleAnswers = Array.isArray(report?.full_report_json?.sample_better_answers)
        ? report?.full_report_json?.sample_better_answers
        : [];

    if (loading) return <div className="p-8">Đang tạo báo cáo...</div>;
    if (!report) return <div className="p-8 text-red-500">Không thể tải báo cáo.</div>;

    return (
        <div className="min-h-screen p-8 bg-gray-50 flex justify-center">
            <div className="max-w-3xl w-full bg-white rounded-xl shadow-lg p-8">
                <h1 className="text-3xl font-bold mb-6 text-gray-800 border-b pb-4">Báo Cáo Phỏng Vấn</h1>

                <div className="mb-8">
                    <div className="text-sm text-gray-500 uppercase font-bold tracking-wider mb-2">Điểm Tổng Quan</div>
                    <div className="text-5xl font-black text-blue-600">{report.overall_score}/100</div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-8 mb-8">
                    <div>
                        <h3 className="text-lg font-bold text-green-700 mb-3 flex items-center gap-2">
                            <span className="w-2 h-2 rounded-full bg-green-500"></span> Điểm Mạnh
                        </h3>
                        <ul className="list-disc pl-5 space-y-1 text-gray-700">
                            {strengths.map((s: string, i: number) => (
                                <li key={i}>{s}</li>
                            ))}
                        </ul>
                    </div>
                    <div>
                        <h3 className="text-lg font-bold text-red-700 mb-3 flex items-center gap-2">
                            <span className="w-2 h-2 rounded-full bg-red-500"></span> Điểm Cần Cải Thiện
                        </h3>
                        <ul className="list-disc pl-5 space-y-1 text-gray-700">
                            {weaknesses.map((w: string, i: number) => (
                                <li key={i}>{w}</li>
                            ))}
                        </ul>
                    </div>
                </div>

                {Object.keys(dimensionScores).length > 0 && (
                    <div className="mb-8">
                        <h3 className="font-bold text-gray-800 mb-3">Điểm Theo Từng Năng Lực</h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                            {Object.entries(dimensionScores).map(([key, value]) => (
                                <div key={key} className="rounded-lg border border-gray-200 p-3 bg-gray-50">
                                    <div className="text-xs text-gray-500 uppercase">{DIMENSION_LABELS[key] || key}</div>
                                    <div className="text-lg font-bold text-gray-800">{String(value)}/100</div>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {improvementPlan.length > 0 && (
                    <div className="mb-8">
                        <h3 className="font-bold text-gray-800 mb-3">Kế Hoạch Cải Thiện</h3>
                        <ul className="list-disc pl-5 space-y-1 text-gray-700">
                            {improvementPlan.map((item: string, index: number) => (
                                <li key={index}>{item}</li>
                            ))}
                        </ul>
                    </div>
                )}

                {sampleAnswers.length > 0 && (
                    <div className="mb-8">
                        <h3 className="font-bold text-gray-800 mb-3">Ví Dụ Câu Trả Lời Tốt Hơn</h3>
                        <ul className="list-disc pl-5 space-y-1 text-gray-700">
                            {sampleAnswers.map((item: string, index: number) => (
                                <li key={index}>{item}</li>
                            ))}
                        </ul>
                    </div>
                )}

                <div className="bg-blue-50 p-6 rounded-lg mt-8">
                    <h3 className="font-bold text-blue-900 mb-2">Nhận Xét Chi Tiết</h3>
                    <p className="text-blue-800 leading-relaxed">
                        {report.full_report_json.final_summary || report.full_report_json.feedback}
                    </p>
                </div>
            </div>
        </div>
    );
}
