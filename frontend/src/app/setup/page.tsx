"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api";
import { clearCvProfileForSession, saveCvProfileForSession } from "@/lib/cv-insights-storage";

const ROLE_OPTIONS = ["AI", "Data", "Frontend", "Backend", "SWE", "BA", "Marketing", "HR"] as const;
const LEVEL_OPTIONS = ["intern", "fresher", "junior"] as const;

type RoleOption = (typeof ROLE_OPTIONS)[number];
type LevelOption = (typeof LEVEL_OPTIONS)[number];

export default function SetupPage() {
    const router = useRouter();
    const [formData, setFormData] = useState<{
        user_name: string;
        role: RoleOption;
        level: LevelOption;
        language: "vi";
    }>({
        user_name: "",
        role: ROLE_OPTIONS[0],
        level: LEVEL_OPTIONS[0],
        language: "vi",
    });
    const [cvFile, setCvFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        try {
            const session = await api.createSession(formData);

            if (cvFile) {
                const cvUpload = await api.uploadCV(session.session_id, cvFile);
                saveCvProfileForSession(session.session_id, cvUpload.cv_profile);
            } else {
                clearCvProfileForSession(session.session_id);
            }

            router.push(`/interview/${session.session_id}`);
        } catch (error) {
            console.error(error);
            alert("Khong the tao phien phong van. Vui long thu lai.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen p-8 flex justify-center items-center bg-gray-50">
            <div className="max-w-md w-full bg-white rounded-xl shadow p-8">
                <h2 className="text-2xl font-bold mb-6 text-gray-800">Thiet Lap Phong Van Mo Phong</h2>
                <form onSubmit={handleSubmit} className="flex flex-col gap-4">
                    <div>
                        <label className="block text-sm font-medium mb-1">Ho Ten</label>
                        <input
                            required
                            className="w-full border rounded p-2"
                            placeholder="Vi du: Nguyen Van A"
                            value={formData.user_name}
                            onChange={(e) => setFormData({ ...formData, user_name: e.target.value })}
                        />
                    </div>
                    <div>
                        <label className="block text-sm font-medium mb-1">Vi Tri Ung Tuyen</label>
                        <select
                            className="w-full border rounded p-2"
                            value={formData.role}
                            onChange={(e) => setFormData({ ...formData, role: e.target.value as RoleOption })}
                        >
                            {ROLE_OPTIONS.map((role) => (
                                <option key={role} value={role}>
                                    {role}
                                </option>
                            ))}
                        </select>
                    </div>
                    <div>
                        <label className="block text-sm font-medium mb-1">Cap Do</label>
                        <select
                            className="w-full border rounded p-2"
                            value={formData.level}
                            onChange={(e) => setFormData({ ...formData, level: e.target.value as LevelOption })}
                        >
                            {LEVEL_OPTIONS.map((level) => (
                                <option key={level} value={level}>
                                    {level.toUpperCase()}
                                </option>
                            ))}
                        </select>
                    </div>
                    <div>
                        <label className="block text-sm font-medium mb-1">Tai CV (Tuy Chon)</label>
                        <input
                            type="file"
                            accept=".pdf,.docx"
                            className="w-full border rounded p-2"
                            onChange={(e) => setCvFile(e.target.files ? e.target.files[0] : null)}
                        />
                    </div>
                    <button
                        type="submit"
                        disabled={loading}
                        className="w-full rounded bg-blue-600 px-4 py-2 text-white font-medium hover:bg-blue-700 mt-4 disabled:opacity-50"
                    >
                        {loading ? "Dang Khoi Tao..." : "Bat Dau Phong Van"}
                    </button>
                </form>
            </div>
        </div>
    );
}
