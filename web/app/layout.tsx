import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI News Collector",
  description: "해외 AI 뉴스를 한국어로 요약해 보여주는 개인용 뉴스 수집기",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
