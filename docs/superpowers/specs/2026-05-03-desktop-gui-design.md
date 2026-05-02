# PV 스크래퍼 데스크탑 GUI 설계

**작성일:** 2026-05-03
**목적:** 수집 제어·데이터 조회·계정 관리를 로컬 데스크탑 앱(tkinter)에서 수행

---

## 1. 개요

`python gui.py` 한 번으로 tkinter 창이 열리고, 백그라운드 스레드에서 APScheduler+asyncio가 실행된다. 브라우저·웹서버 없이 완전히 로컬에서 동작한다. 기존 수집 코드(`src/scheduler/`, `src/pipeline/`, `src/output/`)는 수정 없이 재사용한다.

---

## 2. 스레드 구조

tkinter는 메인 스레드를 독점하므로 APScheduler+asyncio는 별도 스레드에서 실행한다. 두 스레드 간 통신은 `queue.Queue`(thread-safe)로 처리한다.

```
메인 스레드 (tkinter)
    │  cmd_queue.put({"action": "start", "mode": "incremental"})
    ▼
BackgroundThread
    └── asyncio.run(event_loop)
            └── APScheduler
                    └── 수집 Worker (기존 코드)
    │  log_queue.put({"level": "INFO", "msg": "..."})
    ▼
메인 스레드 → root.after(200, poll_log_queue) → UI 업데이트
```

**명령 흐름:** UI 버튼 클릭 → `cmd_queue`에 명령 삽입 → 백그라운드 스레드가 `asyncio.Queue`로 전달 → 스케줄러 시작/정지

**로그 흐름:** 백그라운드 스레드의 Python logger → 커스텀 핸들러 → `log_queue` → 메인 스레드 `after()` 폴링 → 텍스트 위젯 업데이트

---

## 3. 파일 구조

```
gui.py                          ← 진입점 (python gui.py)
src/gui/
    app.py                      ← Tk 메인 윈도우, Notebook 탭 구성
    tab_control.py              ← 수집 제어 탭 위젯
    tab_data.py                 ← 데이터 조회 탭 위젯 (Canvas 차트 + Treeview)
    tab_accounts.py             ← 계정 관리 탭 위젯
    scheduler_bridge.py         ← 백그라운드 스레드, asyncio 루프, 큐 관리
```

---

## 4. 탭별 UI 명세

### 4.1 수집 제어 탭 (tab_control.py)

**구성 요소:**
- 상태 레이블: `● 실행 중 (incremental)` / `○ 정지` — 200ms마다 `log_queue` 폴링 시 함께 갱신
- 마지막 수집 결과 레이블: `마지막: 2/2 성공 | 2026-05-01 08:00`
- 버튼 3개: `▶ Historical 시작` / `▶ Incremental 시작` / `■ 정지`
  - 실행 중: 시작 버튼 비활성화, 정지 버튼 활성화
  - 정지 중: 시작 버튼 활성화, 정지 버튼 비활성화
- 로그 텍스트 위젯: `ScrolledText`, 최근 500줄 유지, 자동 스크롤
  - INFO: 검정, WARNING: 주황, ERROR/CRITICAL: 빨강 (tag 색상)

**버튼 동작:**
- Historical 시작: `cmd_queue.put({"action": "start", "mode": "historical"})`
- Incremental 시작: `cmd_queue.put({"action": "start", "mode": "incremental"})`
- 정지: `cmd_queue.put({"action": "stop"})`

### 4.2 데이터 조회 탭 (tab_data.py)

**구성 요소:**
- 필터 행: 계정 Combobox + 타입 Combobox(hourly/daily/monthly/yearly) + `조회` 버튼
- Canvas 막대 그래프: 400px 높이, X축=기간, Y축=kWh, 막대 위에 수치 표시
- Treeview 테이블: 컬럼 = [기간, kWh, 발전시간(h), 완전성(%), 상태]
- `CSV 내보내기` 버튼: `filedialog.asksaveasfilename()`으로 저장 경로 선택 후 저장

**데이터 로드:** `조회` 버튼 클릭 시 `SQLiteAdapter.query(account_id, data_type)` 직접 호출 (별도 API 서버 불필요).

### 4.3 계정 관리 탭 (tab_accounts.py)

**구성 요소:**
- Listbox: 등록된 계정 목록 (`acc1  dongjae01` 형식, 비밀번호 미표시)
- `삭제` 버튼: 선택된 항목 삭제 (확인 다이얼로그 포함)
- 추가 폼: ID / 아이디 / 비밀번호(show="●") 입력 + `+ 추가` 버튼

**저장 동작:** 추가/삭제 시 `account_manager.py`를 통해 `accounts.yaml` + `.env` 즉시 업데이트. 스케줄러 실행 중 변경 시 경고 메시지박스 표시 (`messagebox.showwarning`).

---

## 5. 핵심 모듈 명세

### 5.1 scheduler_bridge.py

```python
class SchedulerBridge:
    cmd_queue: queue.Queue      # 메인→백그라운드 명령
    log_queue: queue.Queue      # 백그라운드→메인 로그
    _thread: threading.Thread
    _loop: asyncio.AbstractEventLoop
    _scheduler: AsyncIOScheduler | None
    _status: dict               # {running, mode, last_result}

    def start_bridge()          # 백그라운드 스레드 시작
    def stop_bridge()           # 앱 종료 시 정리
    def get_status() -> dict    # thread-safe 상태 조회
```

백그라운드 스레드 내부에서 `cmd_queue`를 200ms마다 폴링하여 start/stop 명령 처리.

### 5.2 account_manager.py (기존 재사용 + 쓰기 기능 추가)

```python
def load_accounts() -> list[dict]           # id, username (비밀번호 제외)
def add_account(id, username, password)     # accounts.yaml + .env 업데이트
def delete_account(account_id)              # accounts.yaml + .env 에서 제거
```

### 5.3 QueueLogHandler (scheduler_bridge.py 내부)

```python
class QueueLogHandler(logging.Handler):
    def emit(self, record):
        self.log_queue.put_nowait({
            "level": record.levelname,
            "msg": self.format(record),
            "time": datetime.now().strftime("%H:%M:%S"),
        })
```

앱 시작 시 루트 로거에 핸들러 등록. 큐 최대 크기 500, 초과 시 가장 오래된 항목 제거.

---

## 6. 진입점 (gui.py)

```python
from src.gui.app import PVScraperApp
import tkinter as tk

if __name__ == "__main__":
    root = tk.Tk()
    app = PVScraperApp(root)
    root.mainloop()
```

창 크기: 900×650 (고정). 제목: `PV 스크래퍼 관리`.

---

## 7. 의존성

추가 설치 필요 없음. tkinter는 Python 내장. 기존 `requirements.txt` 그대로 사용.
