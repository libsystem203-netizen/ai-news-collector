"use client";

import { useEffect } from "react";
import { SignInButton, SignUpButton, useClerk } from "@clerk/nextjs";

/** 로그아웃 상태 화면. 들어오면 로그인 모달을 바로 띄우고, 닫아도 다시 열 수 있는 버튼을 둔다. */
export default function SignInGate() {
  const { openSignIn } = useClerk();

  useEffect(() => {
    openSignIn();
  }, [openSignIn]);

  return (
    <div className="auth">
      <h1>AI News Collector</h1>
      <div className="switch">뉴스를 보려면 로그인하세요.</div>
      <SignInButton mode="modal">
        <button className="primary" type="button">
          로그인
        </button>
      </SignInButton>
      <SignUpButton mode="modal">
        <button type="button">회원가입</button>
      </SignUpButton>
    </div>
  );
}
