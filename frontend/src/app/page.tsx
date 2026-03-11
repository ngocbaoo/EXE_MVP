import Link from 'next/link';

export default function Home() {
    return (
        <main className="flex min-h-screen flex-col items-center justify-center p-24 bg-white">
            <div className="z-10 max-w-5xl w-full items-center justify-between font-mono text-sm flex flex-col gap-6 text-center">
                <h1 className="text-4xl font-bold tracking-tight text-blue-600">Phỏng Vấn AI MVP</h1>
                <p className="text-lg text-gray-600">
                    Luyện phỏng vấn thực chiến cho intern, fresher và junior với trợ lý AI tiếng Việt.
                </p>
                <Link
                    href="/setup"
                    className="rounded-full bg-blue-600 px-8 py-3 text-white font-medium hover:bg-blue-700 transition-colors"
                >
                    Bắt Đầu Phỏng Vấn
                </Link>
            </div>
        </main>
    )
}
