import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
    title: 'Phỏng Vấn AI MVP',
    description: 'Nền tảng phỏng vấn mô phỏng bằng AI cho ứng viên Việt Nam',
}

export default function RootLayout({
    children,
}: {
    children: React.ReactNode
}) {
    return (
        <html lang="vi">
            <body className="min-h-screen bg-gray-50 text-gray-900 font-sans antialiased">
                {children}
            </body>
        </html>
    )
}
