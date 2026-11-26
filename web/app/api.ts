export class UnauthorizedError extends Error {
  constructor() {
    super("로그인이 필요합니다.");
  }
}

/** fetch 래퍼. 401이면 UnauthorizedError를 던진다(로그인 요청 제외). */
export async function api(path: string, opts?: RequestInit): Promise<Response> {
  const res = await fetch(path, opts);
  if (res.status === 401 && !path.startsWith("/api/login")) throw new UnauthorizedError();
  return res;
}

export function jsonInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}

export async function readJson<T = Record<string, unknown>>(res: Response): Promise<T> {
  return (await res.json().catch(() => ({}))) as T;
}
