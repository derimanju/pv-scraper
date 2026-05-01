# PV 스크래퍼 웹 대시보드 설계

**작성일:** 2026-05-01
**목적:** 수집 제어·데이터 조회·계정 관리를 브라우저에서 수행하는 로컬 웹 대시보드

---

## 1. 개요

기존 `main.py` CLI 방식을 대체하는 웹 대시보드. `python dashboard.py` 한 번으로 FastAPI + APScheduler를 단일 프로세스로 실행하고, 브라우저(`http://localhost:8080`)에서 모든 관리 작업을 수행한다.

**기술 스택:** FastAPI, Jinja2, Chart.js (CDN), WebSocket, Uvicorn

---

## 2. 아키텍처

```
python dashboard.py
        ↓
Uvicorn (FastAPI 앱)
   ├── GET  /                    → index.html (탭 3개 단일 페이지)
   ├── GET  /static/*            → CSS, JS
   ├── WebSocket /ws/logs        → 실시간 로그 스트리밍
   ├── GET  /api/status          → 스케줄러 상태 조회
   ├── POST /api/start           → 스케줄러 시작 {mode: historical|incremental}
   ├── POST /api/stop            → 스케줄러 정지
   ├── GET  /api/accounts        → 계정 목록 (비밀번호 마스킹)
   ├── POST /api/accounts        → 계정 추가
   ├── DELETE /api/accounts/{id} → 계정 삭제
   └── GET  /api/data            → 수집 데이터 조회 (계정·타입·기간 필터)
           │
           └── APScheduler (내장, 기존 scheduler.py 재사용)
```

기존 `src/scheduler/scheduler.py`, `src/output/sqlite.py`, `src/pipeline/` 코드는 수정 없이 재사용한다.

---

## 3. 파일 구조

```
dashboard.py                      ← 진입점 (python dashboard.py [--port N])
src/dashboard/
    app.py                        ← FastAPI 앱 정의, 라우터 통합
    scheduler_state.py            ← 스케줄러 상태 관리 (시작/정지/상태)
    ws_logger.py                  ← asyncio.Queue 기반 WebSocket 로그 핸들러
    account_manager.py            ← accounts.yaml + .env 읽기/쓰기
    templates/
        index.html                ← 단일 페이지 (탭 전환은 JS)
    static/
        style.css
        dashboard.js              ← 탭 전환, WebSocket, Chart.js, fetch API
```

---

## 4. 화면 구성

### 탭 1: 수집 제어

- **상태 표시:** `● 실행 중 (incremental)` / `○ 정지` — 2초마다 `/api/status` 폴링
- **버튼:**
  - `▶ Historical 시작` — 전체 이력 1회 수집
  - `▶ Incremental 시작` — 하루 N회 반복 수집
  - `■ 정지` — 실행 중일 때만 활성화
- **실시간 로그:** WebSocket `/ws/logs` 연결, 자동 스크롤, 최근 200줄 유지
- **마지막 실행 결과:** `마지막 수집: 2/2 성공 | 2026-05-01 08:00`

### 탭 2: 데이터 조회

- **필터:** 계정 드롭다운 + 데이터 타입 드롭다운(hourly/daily/monthly/yearly) + 조회 버튼
- **차트:** Chart.js 막대 그래프 (X축: 기간, Y축: kWh)
- **테이블:** 기간, kWh, 발전시간, 완전성 점수, 상태(passed/partial/failed 뱃지)
- **CSV 다운로드:** 현재 필터 기준으로 `/api/data?export=csv` 호출

### 탭 3: 계정 관리

- **계정 목록:** ID, 아이디, 비밀번호(●●●● 마스킹), 삭제 버튼
- **추가 폼:** ID / 아이디 / 비밀번호 입력 → `+ 추가` 버튼
- **저장 동작:** `accounts.yaml` + `.env` 파일 즉시 업데이트
- **제약:** 스케줄러 실행 중 계정 변경 시 경고 표시 (정지 후 변경 권장)

---

## 5. 핵심 구현 상세

### 5.1 실시간 로그 (ws_logger.py)

```python
# Python logging → asyncio.Queue → WebSocket → 브라우저
class WSLogHandler(logging.Handler):
    def __init__(self, queue: asyncio.Queue): ...
    def emit(self, record): queue.put_nowait(log_entry)

# WebSocket 엔드포인트
@app.websocket("/ws/logs")
async def ws_logs(ws: WebSocket):
    await ws.accept()
    while True:
        msg = await log_queue.get()
        await ws.send_text(msg)
```

큐 최대 크기: 500 항목. 큐가 가득 차면 가장 오래된 항목 제거 (FIFO).

### 5.2 스케줄러 제어 (scheduler_state.py)

```python
class SchedulerState:
    scheduler: AsyncIOScheduler | None
    mode: str | None          # "historical" | "incremental"
    last_result: dict         # {succeeded: int, total: int, at: datetime}

    async def start(mode: str, accounts, adapter, cfg): ...
    async def stop(): ...
    def status() -> dict: ...
```

수집 중 정지: `scheduler.shutdown(wait=False)` — 현재 실행 중인 Worker는 완료까지 대기하지 않고 즉시 스케줄러만 종료.

### 5.3 계정 관리 (account_manager.py)

```python
def load_accounts() -> list[dict]         # id, username, password(마스킹)
def add_account(id, username, password)   # yaml + .env 업데이트
def delete_account(id)                    # yaml + .env 에서 제거
```

비밀번호는 API 응답에서 `"password": "••••••••"` 고정 문자열로 반환. 실제 값은 서버 내부에서만 사용.

### 5.4 데이터 API

기존 `SQLiteAdapter.query()` 재사용.

```
GET /api/data?account_id=acc1&data_type=yearly
GET /api/data?account_id=acc1&data_type=monthly&export=csv
```

---

## 6. 진입점

```python
# dashboard.py
import argparse, uvicorn
from src.dashboard.app import create_dashboard_app

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    uvicorn.run(create_dashboard_app(), host="0.0.0.0", port=args.port)
```

실행: `python dashboard.py` → `http://localhost:8080`

---

## 7. 비기능 요구사항

| 항목 | 내용 |
|------|------|
| 브라우저 지원 | Chrome/Safari 최신 버전 |
| 동시 접속 | 단일 사용자 (로컬 도구) |
| 인증 | 없음 (로컬호스트 전용) |
| 반응형 | 불필요 (데스크탑 전용) |
| 외부 의존성 | Chart.js CDN만 추가 (jinja2 pip install 필요) |
