"use client";

import { useState } from "react";
import { jsonInit, readJson } from "../api";

export default function AuthForm({ onDone }: { onDone: (username: string) => void }) {
  const [signup, setSignup] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    const res = await fetch(
      signup ? "/api/signup" : "/api/login",
      jsonInit("POST", { username: username.trim(), password }),
    );
    const data = await readJson<{ username?: string; detail?: string }>(res);
    if (!res.ok) {
      setErr(data.detail || "요청에 실패했습니다.");
      return;
    }
    setPassword("");
    onDone(data.username ?? username.trim());
  }

  return (
    <form className="auth" onSubmit={submit}>
      <h1>AI News Collector</h1>
      <input
        placeholder="아이디"
        autoComplete="username"
        required
        value={username}
        onChange={(e) => setUsername(e.target.value)}
      />
      <input
        type="password"
        placeholder="비밀번호 (8자 이상)"
        autoComplete={signup ? "new-password" : "current-password"}
        required
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <div className="err">{err}</div>
      <button className="primary" type="submit">
        {signup ? "회원가입" : "로그인"}
      </button>
      <div className="switch">
        <span>{signup ? "이미 계정이 있나요?" : "계정이 없나요?"}</span>{" "}
        <a
          onClick={() => {
            setSignup(!signup);
            setErr("");
          }}
        >
          {signup ? "로그인" : "회원가입"}
        </a>
      </div>
    </form>
  );
}
