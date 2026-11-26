"use client";

import { useState } from "react";
import { api, jsonInit, readJson } from "../api";
import type { Article, Feed } from "../types";
import Modal from "./Modal";

type Request = (path: string, method: string, body?: unknown) => Promise<unknown>;

function FeedRow({ f, request, articleCount }: { f: Feed; request: Request; articleCount: number }) {
  const [name, setName] = useState(f.name);
  const [url, setUrl] = useState(f.url);
  return (
    <div className="row">
      <input className="n" value={name} maxLength={40} onChange={(e) => setName(e.target.value)} />
      <input className="u" value={url} maxLength={500} onChange={(e) => setUrl(e.target.value)} />
      <button type="button" onClick={() => request(`/api/feeds/${f.id}`, "PUT", { name, url })}>
        저장
      </button>
      <button
        type="button"
        onClick={() => {
          if (!confirm(`'${f.name}' 소스를 삭제할까요?`)) return;
          const purge =
            articleCount > 0 &&
            confirm(
              `이미 저장된 이 소스의 기사 ${articleCount}건도 함께 삭제할까요?\n[확인] 기사도 삭제 / [취소] 기사는 남김`,
            );
          request(`/api/feeds/${f.id}?purge=${purge}`, "DELETE");
        }}
      >
        삭제
      </button>
    </div>
  );
}

export default function FeedDialog({
  open,
  onClose,
  feeds,
  articles,
  reload,
}: {
  open: boolean;
  onClose: () => void;
  feeds: Feed[];
  articles: Article[];
  reload: () => Promise<void>;
}) {
  const [err, setErr] = useState("");
  const [newName, setNewName] = useState("");
  const [newUrl, setNewUrl] = useState("");

  const request: Request = async (path, method, body) => {
    setErr("");
    const res = await api(path, jsonInit(method, body));
    const data = await readJson<{ detail?: string }>(res);
    if (!res.ok) {
      setErr(data.detail || "요청에 실패했습니다.");
      return null;
    }
    await reload();
    return data;
  };

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (await request("/api/feeds", "POST", { name: newName, url: newUrl })) {
      setNewName("");
      setNewUrl("");
    }
  }

  return (
    <Modal open={open} onClose={onClose}>
      <div className="feeds">
        <h3>소스 관리</h3>
        <p className="hint">&apos;뉴스 가져오기&apos;를 누르면 아래 RSS 소스에서 기사를 가져옵니다.</p>
        <div>
          {feeds.map((f) => (
            <FeedRow
              key={`${f.id}:${f.name}:${f.url}`}
              f={f}
              request={request}
              articleCount={articles.filter((a) => a.source === f.name).length}
            />
          ))}
        </div>
        <form className="addrow" onSubmit={add}>
          <input
            className="n"
            placeholder="소스 이름"
            maxLength={40}
            required
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
          />
          <input
            className="u"
            placeholder="RSS 주소 (https://…)"
            maxLength={500}
            required
            value={newUrl}
            onChange={(e) => setNewUrl(e.target.value)}
          />
          <button className="primary" type="submit">
            추가
          </button>
        </form>
        <div className="err">{err}</div>
        <div className="dlgfoot">
          <button type="button" onClick={onClose}>
            닫기
          </button>
        </div>
      </div>
    </Modal>
  );
}
