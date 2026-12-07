# AI News Collector

해외 AI 뉴스를 RSS로 가져와 Claude가 한국어로 번역·요약·분류한 카드로 보여주고, 원하는 뉴스는 Notion에 저장하는 개인용 웹 앱입니다.

## 설치
```
pip install -r requirements.txt
copy .env.example .env
```
`.env`에 키를 입력합니다.

| 변수 | 용도 |
|---|---|
| `DATABASE_URL` | Neon(PostgreSQL) 접속 문자열 (필수) |
| `ANTHROPIC_API_KEY` | 번역·요약·분류 (없으면 원문 제목과 발췌만 표시) |
| `NEWS_MODEL` | 사용할 모델 (선택, 기본 `claude-haiku-5-5`) |
| `NOTION_TOKEN`, `NOTION_DATABASE_ID` | 'Notion 저장' 버튼 (선택) |

### Notion 연결
1. https://www.notion.so/profile/integrations 에서 내부 통합을 만들고 토큰을 복사합니다.
2. 저장할 데이터베이스에서 `…` → 연결 → 만든 통합을 추가합니다.
3. 데이터베이스 주소의 32자리 문자열을 `NOTION_DATABASE_ID`에 넣습니다.

## 실행
`run.bat`을 더블클릭하거나 아래를 실행한 뒤 http://127.0.0.1:8000 에 접속합니다.
```
python -m uvicorn main:app --port 8000
```
처음에는 회원가입으로 계정을 만든 뒤 로그인합니다.

## 사용법
- **뉴스 가져오기**: RSS에서 새 기사를 수집하고, 새 기사만 한국어로 번역·요약·분류한 뒤 목록을 보여줍니다.
- **카테고리 칩**: 눌러서 해당 카테고리만 골라 봅니다.
- **카테고리 관리**: 추가·수정·삭제. 설명은 AI가 분류할 때 기준으로 씁니다. 카테고리를 바꾼 뒤에는 '다시 분류'로 기존 기사에 적용합니다.
- **소스 관리**: RSS 소스를 추가·수정·삭제합니다.
- **Notion 저장**: 카드의 버튼으로 선택한 뉴스를 저장합니다. 한 번 저장한 기사는 다시 저장되지 않습니다.

## 파일
`main.py` API · `collector.py` RSS 수집 · `summarizer.py` Claude 호출 · `notion.py` Notion 저장 · `auth.py` 로그인 · `db.py` PostgreSQL(Neon) · `static/index.html` 화면
