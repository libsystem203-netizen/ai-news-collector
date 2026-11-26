"use client";

import { useState } from "react";
import { api, jsonInit, readJson } from "../api";
import { UNCLASSIFIED, type Article, type Category } from "../types";
import Modal from "./Modal";

type ReclassifyResult = {
  checked: number;
  changed: number;
  limited: boolean;
  errors: string[];
  detail?: string;
};

type Request = (path: string, method: string, body?: unknown) => Promise<unknown>;

function CategoryRow({ c, request, count }: { c: Category; request: Request; count: number }) {
  const [name, setName] = useState(c.name);
  const [desc, setDesc] = useState(c.description);
  return (
    <div className="row">
      <input className="n" value={name} maxLength={20} onChange={(e) => setName(e.target.value)} />
      <input
        className="d"
        value={desc}
        maxLength={100}
        placeholder="설명"
        onChange={(e) => setDesc(e.target.value)}
      />
      <button
        type="button"
        onClick={() => request(`/api/categories/${c.id}`, "PUT", { name, description: desc })}
      >
        저장
      </button>
      <button
        type="button"
        onClick={() => {
          if (
            confirm(
              `'${c.name}' 카테고리를 삭제할까요?` +
                (count ? `\n해당 기사 ${count}건은 '${UNCLASSIFIED}'로 이동합니다.` : ""),
            )
          )
            request(`/api/categories/${c.id}`, "DELETE");
        }}
      >
        삭제
      </button>
    </div>
  );
}

export default function CategoryDialog({
  open,
  onClose,
  categories,
  articles,
  reload,
}: {
  open: boolean;
  onClose: () => void;
  categories: Category[];
  articles: Article[];
  reload: () => Promise<void>;
}) {
  const [err, setErr] = useState("");
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [reMsg, setReMsg] = useState("");
  const [busy, setBusy] = useState(false);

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
    if (await request("/api/categories", "POST", { name: newName, description: newDesc })) {
      setNewName("");
      setNewDesc("");
    }
  }

  async function reclassify(scope: "unclassified" | "all") {
    setReMsg("분류 중…");
    setBusy(true);
    try {
      const res = await api("/api/reclassify", jsonInit("POST", { scope }));
      const r = await readJson<ReclassifyResult>(res);
      if (!res.ok) {
        setReMsg("⚠ " + (r.detail || res.status));
        return;
      }
      let msg = `${r.checked}건 확인, ${r.changed}건 카테고리가 바뀌었습니다.`;
      if (r.limited) msg += " 최대 건수에 도달했습니다. 남은 기사가 있으면 한 번 더 실행하세요.";
      if (r.errors.length) msg += `\n⚠ 실패 ${r.errors.length}건: ` + r.errors[0];
      setReMsg(msg);
      await reload();
    } catch (e) {
      setReMsg("⚠ " + (e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose}>
      <h3>카테고리 관리</h3>
      <p className="hint">
        설명은 AI가 새 기사를 분류할 때 기준으로 쓰입니다. 새로 만든 카테고리는 앞으로 가져오는 기사부터
        적용됩니다.
      </p>
      <div>
        {categories.map((c) => (
          <CategoryRow
            key={`${c.id}:${c.name}:${c.description}`}
            c={c}
            request={request}
            count={articles.filter((a) => a.category === c.name).length}
          />
        ))}
      </div>
      <form className="addrow" onSubmit={add}>
        <input
          className="n"
          placeholder="새 카테고리 이름"
          maxLength={20}
          required
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
        />
        <input
          className="d"
          placeholder="설명 (분류 기준)"
          maxLength={100}
          value={newDesc}
          onChange={(e) => setNewDesc(e.target.value)}
        />
        <button className="primary" type="submit">
          추가
        </button>
      </form>
      <div className="err">{err}</div>
      <div className="reclass">
        <strong>다시 분류</strong>
        <span className="hint">
          카테고리를 바꾼 뒤, 이미 요약된 기사를 현재 카테고리 기준으로 다시 분류합니다. (한 번에 최대
          100건, API 호출 비용 발생)
        </span>
        <div>
          <button type="button" disabled={busy} onClick={() => reclassify("unclassified")}>
            미분류 기사만
          </button>{" "}
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              if (confirm("모든 요약된 기사를 다시 분류할까요? (최대 100건, API 비용 발생)"))
                reclassify("all");
            }}
          >
            전체 기사
          </button>
        </div>
        <div className="hint">{reMsg}</div>
      </div>
      <div className="dlgfoot">
        <button type="button" onClick={onClose}>
          닫기
        </button>
      </div>
    </Modal>
  );
}
