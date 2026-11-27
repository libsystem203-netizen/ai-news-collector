import type { Metadata } from "next";
import { Suspense } from "react";
import { ClerkProvider } from "@clerk/nextjs";
import { koKR } from "@clerk/localizations";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI News Collector",
  description: "해외 AI 뉴스를 한국어로 요약해 보여주는 개인용 뉴스 수집기",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko">
      <body>
        {/* cacheComponents: ClerkProvider는 요청 시점 데이터(헤더/쿠키)를 읽으므로 Suspense 안에 둔다 */}
        <Suspense fallback={null}>
          <ClerkProvider localization={koKR}>{children}</ClerkProvider>
        </Suspense>
      </body>
    </html>
  );
}
