"use client";

import { useState } from "react";
import { api, jsonInit, readJson } from "../api";
import type { Article } from "../types";

function fmtDate(ts: number) {
  return new Date(ts * 1000).toLocaleString("ko-KR", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ArticleCard({
  article: a,
  onSaved,
  onError,
}: {
  article: Article;
  onSaved: (url: string, pageUrl: string) => void;
  onError: (msg: string) => void;
}) {
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    try {
      const res = await api("/api/notion/save", jsonInit("POST", { url: a.url }));
      const data = await readJson<{ page_url?: string; detail?: string }>(res);
      if (!res.ok) throw new Error(data.detail || String(res.status));
      onSaved(a.url, data.page_url || "");
    } catch (e) {
      onError("⚠ Notion 저장 실패: " + (e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  let notion: React.ReactNode;
  if (a.notion_saved) {
    notion = a.notion_url ? (
      <a className="saved" href={a.notion_url} target="_blank" rel="noopener noreferrer">
        Notion 저장됨 ✓
      </a>
    ) : (
      <span>Notion 저장됨 ✓</span>
    );
  } else {
    notion = (
      <button type="button" disabled={saving} onClick={save}>
        {saving ? "저장 중…" : "Notion 저장"}
      </button>
    );
  }

  return (
    <article className={"card" + (a.summarized ? "" : " raw")}>
      <div className="meta">
        <span className="source">{a.source}</span>
        <span>{fmtDate(a.published)}</span>
      </div>
      <span className="badge">{a.category}</span>
      <h2>{a.title}</h2>
      <p>{a.summary}</p>
      {a.summarized && a.title_en !== a.title && <div className="en">{a.title_en}</div>}
      <div className="actions">
        <a className="link" href={a.url} target="_blank" rel="noopener noreferrer">
          원문 보기 →
        </a>
        {notion}
      </div>
    </article>
  );
}
