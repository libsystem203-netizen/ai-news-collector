# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

개인용 AI 뉴스 수집기. RSS로 해외 AI 뉴스를 모아 Claude가 한국어로 번역·요약·분류하고, 선택한 기사를 Notion에 저장한다. 요구사항의 기준 문서는 `PRD.md`다. 테스트 스위트와 git 저장소는 없다.

## 구성

두 개의 프로세스로 동작한다.

- **백엔드** (루트, Python/FastAPI, PostgreSQL(Neon), 접속 문자열은 루트 `.env`의 `DATABASE_URL`): 모든 API가 `/api/*` 아래에 있다.
- **프론트** (`web/`, Next.js App Router + TypeScript): `web/next.config.ts`의 rewrite가 `/api/:path*`를 `http://127.0.0.1:8000`으로 넘긴다. Clerk 세션 쿠키(`__session`)가 같은 출처로 백엔드에 전달되므로 CORS 설정은 없다.
- `static/index.html`은 Next.js 이전의 단일 HTML 화면이다. FastAPI의 `/`가 아직 이 파일을 서빙하지만, 자체 로그인 API를 Clerk로 교체하면서 이 화면의 로그인은 더 이상 동작하지 않는다. 화면을 고칠 때는 `web/app/`을 수정한다.

## 명령어

```
pip install -r requirements.txt
copy .env.example .env                  # ANTHROPIC_API_KEY, NOTION_TOKEN, NOTION_DATABASE_ID, CLERK_PUBLISHABLE_KEY, DATABASE_URL
# 프론트: web/.env.local 에 NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY, CLERK_SECRET_KEY

python -m uvicorn main:app --port 8000   # 백엔드 (run.bat도 같은 명령 + 브라우저 열기)

cd web
npm run dev                              # 프론트, http://localhost:3000
npm run build
npm run lint
npx tsc --noEmit
```

### Node 버전 주의

시스템 Node가 `27.0.0-alpha`라서 Next.js가 요청 처리 중 `rawHeaders.hasOwnProperty is not a function`으로 500을 낸다. 포터블 Node LTS를 `%LOCALAPPDATA%\node-lts\node-v26.13.1-win-x64`에 설치해 두었으니, `web`에서 개발 서버를 띄우기 전에 PATH 앞에 지정한다.

```powershell
$env:Path="$env:LOCALAPPDATA\node-lts\node-v26.13.1-win-x64;$env:Path"
```

## 백엔드 구조

- `main.py`: 모든 라우트. 뉴스·카테고리·소스·Notion 라우트는 `Depends(auth.current_user)`로 보호되고 401을 반환한다. 로그인·회원가입 라우트는 없다(Clerk가 처리). `/api/refresh`가 수집→요약 파이프라인을 조율한다(한 번에 최대 `MAX_SUMMARIES_PER_REFRESH = 30`건 요약).
- `collector.py`: feedparser로 RSS를 병렬 수집한다. 소스 하나가 실패해도 나머지는 계속하고 실패 사유를 응답에 담는다. 429/503은 3초 뒤 한 번 재시도한다.
- `summarizer.py`: 한 번의 Claude 호출로 `title_ko`, `summary_ko`, `category` JSON을 받는다. `classify()`는 '다시 분류'용으로 분류만 호출한다. 모델 기본값은 `claude-haiku-5-5`이고 `NEWS_MODEL`로 바꾼다. API 키가 없으면 요약을 건너뛰고 원문을 보여준다.
- `db.py`: psycopg로 `DATABASE_URL`에 접속하며 행은 dict로 돌려준다. 스키마 생성과 카테고리·소스 시드는 프로세스의 첫 `connect()`에서만 수행한다. `migrate_to_neon.py`는 예전 SQLite `news.db`를 옮기는 일회성 스크립트다. 소스는 DB가 기준이고 `feeds.json`은 최초 실행 시 시드와 `per_feed_limit`/`max_age_days` 설정에만 쓰인다.
- `auth.py`: Clerk 세션 토큰(JWT) 검증. `__session` 쿠키 또는 `Authorization: Bearer`를 받아 PyJWT로 RS256 서명·만료·발급자를 확인한다. 공개키(JWKS)는 `CLERK_PUBLISHABLE_KEY`에서 Frontend API 도메인을 꺼내 조회한다. 사용자 정보는 DB에 저장하지 않는다.
- `notion.py`: 선택한 기사를 Notion DB 페이지로 만들고 `notion_saves`에 기록해 중복 저장을 막는다.

데이터 규칙: 기사는 URL이 PK이며 이미 있으면 다시 저장하거나 요약하지 않는다(비용 제어). 카테고리가 목록에 없으면 `미분류`로 둔다(예약어). 카테고리 이름 변경·삭제는 기사에 반영된다. 소스 이름 변경은 기사의 `source`에 반영되고, 삭제는 기사를 남길지 함께 지울지 선택한다.

## 프론트 구조 (`web/app/`)

- `layout.tsx`: `ClerkProvider`(한국어 `koKR`)를 `Suspense` 안에 둔다(cacheComponents 때문). `proxy.ts`는 `clerkMiddleware()`만 실행한다.
- `components/SignInGate.tsx`: 로그아웃 상태 화면. 진입 시 Clerk 로그인 모달을 자동으로 연다.
- `components/NewsApp.tsx`: 최상위 클라이언트 컴포넌트. `useAuth()`로 로그인 여부를 보고 헤더에 `UserButton`을 둔다.  `/api/news` 응답(`articles`/`categories`/`feeds`)을 하나의 상태로 들고 있고, 소스 필터·카테고리 칩은 이 데이터에서 클라이언트가 계산한다. 관리 창들은 변경 후 `reload`로 전체를 다시 불러온다.
- `api.ts`: fetch 래퍼. 401이면 `UnauthorizedError`를 던져 로그인 화면으로 돌린다.
- 스타일은 `globals.css`의 일반 CSS다. Tailwind는 설치돼 있지만 쓰지 않는다.
- `next.config.ts`에 `cacheComponents`, `partialPrefetching`이 켜져 있다.

### Next.js 버전

`web/AGENTS.md`에 있는 대로 이 Next.js(16.x)는 학습 데이터와 다른 변경점이 있다. Next.js 관련 코드를 쓰기 전에 `web/node_modules/next/dist/docs/`의 해당 가이드를 읽는다.
