"use client";

import { useCallback, useEffect, useState } from "react";
import { UserButton, useAuth } from "@clerk/nextjs";
import { UnauthorizedError, api, readJson } from "../api";
import { UNCLASSIFIED, type NewsData } from "../types";
import ArticleCard from "./ArticleCard";
import CategoryDialog from "./CategoryDialog";
import FeedDialog from "./FeedDialog";
import SignInGate from "./SignInGate";

type RefreshResult = { new: number; summarized: number; errors: string[] };

const EMPTY: NewsData = { summarizer: false, notion: false, categories: [], feeds: [], articles: [] };

export default function NewsApp() {
  const { isLoaded, isSignedIn } = useAuth();
  const [data, setData] = useState<NewsData>(EMPTY);
  const [source, setSource] = useState("");
  const [cat, setCat] = useState("");
  const [status, setStatus] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [dialog, setDialog] = useState<"cat" | "feed" | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await api("/api/news");
      const d = (await res.json()) as NewsData;
      setData(d);
      if (!d.articles.length) setStatus("저장된 뉴스가 없습니다. '뉴스 가져오기'를 눌러 수집하세요.");
      setCat((c) => (c && c !== UNCLASSIFIED && !d.categories.some((x) => x.name === c) ? "" : c));
    } catch (e) {
      if (e instanceof UnauthorizedError) setStatus("로그인 세션이 확인되지 않습니다. 새로고침 후 다시 로그인하세요.");
      else throw e;
    }
  }, []);

  useEffect(() => {
    if (!isSignedIn) return;
    (async () => {
      await load();
    })();
  }, [isSignedIn, load]);

  async function refresh() {
    setRefreshing(true);
    setStatus("");
    try {
      const res = await api("/api/refresh", { method: "POST" });
      const r = await readJson<RefreshResult>(res);
      let msg = `새 기사 ${r.new}건, 요약 ${r.summarized}건`;
      if (r.errors?.length) msg += "\n⚠ " + r.errors.join("\n⚠ ");
      setStatus(msg);
    } catch (e) {
      if (!(e instanceof UnauthorizedError)) setStatus("뉴스 가져오기 실패: " + e);
    } finally {
      await load();
      window.scrollTo({ top: 0, behavior: "smooth" });
      setRefreshing(false);
    }
  }

  function markSaved(url: string, pageUrl: string) {
    setData((d) => ({
      ...d,
      articles: d.articles.map((a) =>
        a.url === url ? { ...a, notion_saved: true, notion_url: pageUrl } : a,
      ),
    }));
  }

  if (!isLoaded) return null;
  if (!isSignedIn) return <SignInGate />;

  const sources = [...new Set(data.articles.map((a) => a.source))];
  const pool = data.articles.filter((a) => !source || a.source === source);
  const count = (name: string) => pool.filter((a) => a.category === name).length;
  const chips: [string, string][] = [
    ["", `전체 (${pool.length})`],
    ...data.categories.map((c): [string, string] => [c.name, `${c.name} (${count(c.name)})`]),
  ];
  if (count(UNCLASSIFIED)) chips.push([UNCLASSIFIED, `${UNCLASSIFIED} (${count(UNCLASSIFIED)})`]);
  const shown = pool.filter((a) => !cat || a.category === cat);

  return (
    <>
      <header>
        <h1>AI News Collector</h1>
        <select value={source} onChange={(e) => setSource(e.target.value)}>
          <option value="">전체 소스</option>
          {sources.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <button onClick={() => setDialog("feed")}>소스 관리</button>
        <button onClick={() => setDialog("cat")}>카테고리 관리</button>
        <button className="primary" disabled={refreshing} onClick={refresh}>
          {refreshing ? "수집/요약 중…" : "뉴스 가져오기"}
        </button>
        <UserButton />
      </header>
      <div className="status">{status}</div>
      <nav className="chips">
        {chips.map(([value, label]) => (
          <button
            key={value || "all"}
            type="button"
            className={"chip" + (value === cat ? " active" : "")}
            onClick={() => setCat(value)}
          >
            {label}
          </button>
        ))}
      </nav>
      <main className="grid">
        {shown.map((a) => (
          <ArticleCard key={a.url} article={a} onSaved={markSaved} onError={setStatus} />
        ))}
      </main>
      <CategoryDialog
        open={dialog === "cat"}
        onClose={() => setDialog(null)}
        categories={data.categories}
        articles={data.articles}
        reload={load}
      />
      <FeedDialog
        open={dialog === "feed"}
        onClose={() => setDialog(null)}
        feeds={data.feeds}
        articles={data.articles}
        reload={load}
      />
    </>
  );
}
