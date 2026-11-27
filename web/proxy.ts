import { clerkMiddleware } from "@clerk/nextjs/server";

// 화면 접근 제어는 클라이언트(로그인 모달)에서, API 보호는 FastAPI가 Clerk 토큰을 검증해서 한다.
// 여기서는 Clerk 세션 쿠키를 갱신하고 인증 상태를 Next.js에 전달하는 역할만 맡는다.
export default clerkMiddleware();

export const config = {
  matcher: [
    // Next.js 내부 파일과 정적 파일은 건너뛴다
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
  ],
};
