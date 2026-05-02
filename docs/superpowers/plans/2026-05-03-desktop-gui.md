# Desktop GUI 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `python gui.py` 한 번으로 수집 제어·데이터 조회·계정 관리를 하는 tkinter 데스크탑 앱을 실행한다.

**Architecture:** tkinter 메인 스레드 + APScheduler/asyncio 백그라운드 스레드. 두 스레드는 `queue.Queue`(thread-safe)로 통신. 기존 수집 코드(`src/scheduler/`, `src/pipeline/`, `src/output/`)는 수정 없이 재사용.

**Tech Stack:** Python 내장 tkinter, threading, queue, asyncio, APScheduler (기존)

---

## 파일 구조

| 파일 | 역할 |
|------|------|
| `gui.py` | 진입점 (`python gui.py`) |
| `src/gui/__init__.py` | 패키지 마커 |
| `src/gui/account_manager.py` | accounts.yaml + .env 읽기/쓰기 |
| `src/gui/scheduler_bridge.py` | 백그라운드 스레드, asyncio 루프, 큐, 로그 핸들러 |
| `src/gui/tab_control.py` | 수집 제어 탭 위젯 |
| `src/gui/tab_data.py` | 데이터 조회 탭 위젯 (Canvas 차트 + Treeview) |
| `src/gui/tab_accounts.py` | 계정 관리 탭 위젯 |
| `src/gui/app.py` | Tk 메인 윈도우, Notebook 탭 조립 |
| `tests/test_account_manager.py` | account_manager 단위 테스트 |
| `tests/test_scheduler_bridge.py` | SchedulerBridge 단위 테스트 |

---

## Task 1: account_manager.py

**Files:**
- Create: `src/gui/__init__.py`
- Create: `src/gui/account_manager.py`
- Create: `tests/test_account_manager.py`

- [ ] **Step 1: 테스트 파일 작성**

```python
# tests/test_account_manager.py
import os
import pytest
import yaml


@pytest.fixture
def tmp_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("ACC1_PASSWORD=pass1\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def tmp_accounts(tmp_path, monkeypatch):
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    accounts_file = cfg_dir / "accounts.yaml"
    accounts_file.write_text(
        "accounts:\n  - id: acc1\n    username: user1\n"
    )
    env_file = tmp_path / ".env"
    env_file.write_text("ACC1_PASSWORD=pass1\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_load_accounts(tmp_accounts):
    from src.gui.account_manager import load_accounts
    accounts = load_accounts()
    assert len(accounts) == 1
    assert accounts[0]["id"] == "acc1"
    assert accounts[0]["username"] == "user1"
    assert "password" not in accounts[0]


def test_add_account(tmp_accounts):
    from src.gui.account_manager import add_account, load_accounts
    add_account("acc2", "user2", "secret")
    accounts = load_accounts()
    assert len(accounts) == 2
    assert accounts[1]["id"] == "acc2"
    # password in .env
    env = (tmp_accounts / ".env").read_text()
    assert "ACC2_PASSWORD=secret" in env


def test_add_duplicate_raises(tmp_accounts):
    from src.gui.account_manager import add_account
    with pytest.raises(ValueError, match="already exists"):
        add_account("acc1", "user1", "pass")


def test_delete_account(tmp_accounts):
    from src.gui.account_manager import delete_account, load_accounts
    delete_account("acc1")
    accounts = load_accounts()
    assert len(accounts) == 0
    env = (tmp_accounts / ".env").read_text()
    assert "ACC1_PASSWORD" not in env
```

- [ ] **Step 2: 테스트 실패 확인**

```bash
pytest tests/test_account_manager.py -v
```
Expected: FAIL with "No module named 'src.gui.account_manager'"

- [ ] **Step 3: `src/gui/__init__.py` 생성**

```python
# src/gui/__init__.py
```
(빈 파일)

- [ ] **Step 4: `src/gui/account_manager.py` 구현**

```python
# src/gui/account_manager.py
import os
import yaml


def load_accounts() -> list[dict]:
    """accounts.yaml에서 계정 목록 반환. 비밀번호 미포함."""
    with open("config/accounts.yaml") as f:
        data = yaml.safe_load(f) or {}
    return [
        {"id": a["id"], "username": a["username"]}
        for a in data.get("accounts", [])
    ]


def add_account(account_id: str, username: str, password: str) -> None:
    """accounts.yaml에 계정 추가, .env에 비밀번호 저장."""
    with open("config/accounts.yaml") as f:
        data = yaml.safe_load(f) or {"accounts": []}

    for a in data["accounts"]:
        if a["id"] == account_id:
            raise ValueError(f"Account '{account_id}' already exists")

    data["accounts"].append({"id": account_id, "username": username})
    with open("config/accounts.yaml", "w") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    _write_env_key(f"{account_id.upper()}_PASSWORD", password)


def delete_account(account_id: str) -> None:
    """accounts.yaml과 .env에서 계정 제거."""
    with open("config/accounts.yaml") as f:
        data = yaml.safe_load(f) or {"accounts": []}

    data["accounts"] = [a for a in data["accounts"] if a["id"] != account_id]
    with open("config/accounts.yaml", "w") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    _write_env_key(f"{account_id.upper()}_PASSWORD", None)


def _write_env_key(key: str, value: str | None) -> None:
    """key=value 를 .env에 추가/수정/삭제. value=None이면 삭제."""
    env_path = ".env"
    lines: list[str] = []
    if os.path.exists(env_path):
        with open(env_path) as f:
            lines = f.readlines()

    prefix = f"{key}="
    new_lines = [l for l in lines if not l.startswith(prefix)]
    if value is not None:
        new_lines.append(f"{key}={value}\n")

    with open(env_path, "w") as f:
        f.writelines(new_lines)
```

- [ ] **Step 5: 테스트 통과 확인**

```bash
pytest tests/test_account_manager.py -v
```
Expected: 4 passed

- [ ] **Step 6: 커밋**

```bash
git add src/gui/__init__.py src/gui/account_manager.py tests/test_account_manager.py
git commit -m "feat: add account_manager for yaml/.env read-write"
```

---

## Task 2: scheduler_bridge.py

**Files:**
- Create: `src/gui/scheduler_bridge.py`
- Create: `tests/test_scheduler_bridge.py`

- [ ] **Step 1: 테스트 작성**

```python
# tests/test_scheduler_bridge.py
import logging
import time
import queue


def test_initial_status():
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    status = bridge.get_status()
    assert status["running"] is False
    assert status["mode"] is None
    assert status["last_result"] is None


def test_bridge_starts_and_log_queue_receives():
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    bridge.start_bridge()
    time.sleep(0.1)

    # emit a log via Python logging
    logging.getLogger("test_bridge").info("hello from test")
    time.sleep(0.3)

    found = False
    while True:
        try:
            entry = bridge.log_queue.get_nowait()
            if "hello from test" in entry["msg"]:
                found = True
                break
        except queue.Empty:
            break

    bridge.stop_bridge()
    assert found


def test_stop_command_sets_running_false():
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    bridge.start_bridge()
    time.sleep(0.1)
    bridge.cmd_queue.put({"action": "stop"})
    time.sleep(0.5)
    assert bridge.get_status()["running"] is False
    bridge.stop_bridge()
```

- [ ] **Step 2: 테스트 실패 확인**

```bash
pytest tests/test_scheduler_bridge.py -v
```
Expected: FAIL

- [ ] **Step 3: `src/gui/scheduler_bridge.py` 구현**

```python
# src/gui/scheduler_bridge.py
import asyncio
import logging
import queue
import re
import threading
from datetime import datetime

from src.scheduler.scheduler import build_adapter, build_scheduler, load_accounts, load_config


class QueueLogHandler(logging.Handler):
    def __init__(self, log_queue: queue.Queue, on_job_done=None):
        super().__init__()
        self._log_queue = log_queue
        self._on_job_done = on_job_done
        self.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
            datefmt="%H:%M:%S",
        ))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            if self._log_queue.full():
                try:
                    self._log_queue.get_nowait()
                except queue.Empty:
                    pass
            self._log_queue.put_nowait({"level": record.levelname, "msg": msg})
            if self._on_job_done and "Job done:" in msg:
                self._on_job_done(msg)
        except Exception:
            pass


class SchedulerBridge:
    def __init__(self):
        self.cmd_queue: queue.Queue = queue.Queue()
        self.log_queue: queue.Queue = queue.Queue(maxsize=500)
        self._thread: threading.Thread | None = None
        self._running = False
        self._scheduler = None
        self._status: dict = {"running": False, "mode": None, "last_result": None}
        self._lock = threading.Lock()

    def start_bridge(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop_bridge(self) -> None:
        self._running = False

    def get_status(self) -> dict:
        with self._lock:
            return dict(self._status)

    def _run_loop(self) -> None:
        asyncio.run(self._async_main())

    async def _async_main(self) -> None:
        handler = QueueLogHandler(self.log_queue, on_job_done=self._on_job_done)
        logging.getLogger().addHandler(handler)
        try:
            while self._running:
                await asyncio.sleep(0.2)
                try:
                    cmd = self.cmd_queue.get_nowait()
                    await self._handle_cmd(cmd)
                except queue.Empty:
                    pass
                if self._scheduler is not None:
                    with self._lock:
                        self._status["running"] = self._scheduler.running
        finally:
            if self._scheduler and self._scheduler.running:
                self._scheduler.shutdown(wait=False)
            logging.getLogger().removeHandler(handler)

    async def _handle_cmd(self, cmd: dict) -> None:
        if cmd["action"] == "start":
            await self._start_scheduler(cmd["mode"])
        elif cmd["action"] == "stop":
            await self._stop_scheduler()

    async def _start_scheduler(self, mode: str) -> None:
        if self._scheduler and self._scheduler.running:
            return
        try:
            cfg = load_config()
            cfg["scheduler"]["run_mode"] = mode
            accounts = load_accounts()
            adapter = build_adapter(cfg)
            self._scheduler = build_scheduler(cfg, accounts, adapter)
            self._scheduler.start()
            with self._lock:
                self._status["running"] = True
                self._status["mode"] = mode
        except Exception as e:
            logging.getLogger("bridge").error(f"스케줄러 시작 실패: {e}")

    async def _stop_scheduler(self) -> None:
        if self._scheduler and self._scheduler.running:
            self._scheduler.shutdown(wait=False)
        self._scheduler = None
        with self._lock:
            self._status["running"] = False

    def _on_job_done(self, msg: str) -> None:
        m = re.search(r"Job done: (\d+)/(\d+)", msg)
        if m:
            ts = datetime.now().strftime("%m-%d %H:%M")
            result = f"마지막: {m.group(1)}/{m.group(2)} 성공 | {ts}"
            with self._lock:
                self._status["last_result"] = result
```

- [ ] **Step 4: 테스트 통과 확인**

```bash
pytest tests/test_scheduler_bridge.py -v
```
Expected: 3 passed

- [ ] **Step 5: 커밋**

```bash
git add src/gui/scheduler_bridge.py tests/test_scheduler_bridge.py
git commit -m "feat: add SchedulerBridge with background asyncio thread"
```

---

## Task 3: tab_control.py

**Files:**
- Create: `src/gui/tab_control.py`

(GUI 위젯은 자동화 테스트 없이 Task 6에서 수동 검증)

- [ ] **Step 1: `src/gui/tab_control.py` 작성**

```python
# src/gui/tab_control.py
import queue
import tkinter as tk
from tkinter import scrolledtext

from src.gui.scheduler_bridge import SchedulerBridge

MAX_LOG_LINES = 500


class ControlTab:
    def __init__(self, parent: tk.Widget, bridge: SchedulerBridge):
        self.bridge = bridge
        self.frame = tk.Frame(parent)
        self._build()
        self._poll()

    def _build(self) -> None:
        # 상태 + 마지막 수집 결과
        top = tk.Frame(self.frame)
        top.pack(fill="x", padx=10, pady=(10, 5))
        self._status_label = tk.Label(top, text="○ 정지", font=("", 12, "bold"))
        self._status_label.pack(side="left")
        self._result_label = tk.Label(top, text="마지막 수집: -", fg="gray")
        self._result_label.pack(side="right")

        # 버튼
        btn = tk.Frame(self.frame)
        btn.pack(fill="x", padx=10, pady=5)
        self._btn_hist = tk.Button(btn, text="▶ Historical 시작",
                                    width=18, command=self._start_historical)
        self._btn_hist.pack(side="left", padx=(0, 5))
        self._btn_incr = tk.Button(btn, text="▶ Incremental 시작",
                                    width=18, command=self._start_incremental)
        self._btn_incr.pack(side="left", padx=(0, 5))
        self._btn_stop = tk.Button(btn, text="■ 정지", width=10,
                                    state="disabled", command=self._stop)
        self._btn_stop.pack(side="left")

        # 로그
        log_frame = tk.LabelFrame(self.frame, text="실시간 로그")
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)
        self._log = scrolledtext.ScrolledText(
            log_frame, state="disabled", font=("Courier", 10)
        )
        self._log.pack(fill="both", expand=True, padx=5, pady=5)
        self._log.tag_configure("WARNING", foreground="orange")
        self._log.tag_configure("ERROR", foreground="red")
        self._log.tag_configure("CRITICAL", foreground="red")

    def _start_historical(self) -> None:
        self.bridge.cmd_queue.put({"action": "start", "mode": "historical"})

    def _start_incremental(self) -> None:
        self.bridge.cmd_queue.put({"action": "start", "mode": "incremental"})

    def _stop(self) -> None:
        self.bridge.cmd_queue.put({"action": "stop"})

    def _poll(self) -> None:
        status = self.bridge.get_status()

        if status["running"]:
            self._status_label.config(text=f"● 실행 중 ({status['mode']})", fg="green")
            self._btn_hist.config(state="disabled")
            self._btn_incr.config(state="disabled")
            self._btn_stop.config(state="normal")
        else:
            self._status_label.config(text="○ 정지", fg="black")
            self._btn_hist.config(state="normal")
            self._btn_incr.config(state="normal")
            self._btn_stop.config(state="disabled")

        if status.get("last_result"):
            self._result_label.config(text=status["last_result"])

        # 로그 큐 소진
        while True:
            try:
                entry = self.bridge.log_queue.get_nowait()
                self._log.config(state="normal")
                tag = entry["level"] if entry["level"] in ("WARNING", "ERROR", "CRITICAL") else ""
                self._log.insert("end", entry["msg"] + "\n", tag)
                lines = int(self._log.index("end-1c").split(".")[0])
                if lines > MAX_LOG_LINES:
                    self._log.delete("1.0", f"{lines - MAX_LOG_LINES}.0")
                self._log.config(state="disabled")
                self._log.see("end")
            except queue.Empty:
                break

        self.frame.after(200, self._poll)
```

- [ ] **Step 2: 커밋**

```bash
git add src/gui/tab_control.py
git commit -m "feat: add ControlTab with real-time log polling"
```

---

## Task 4: tab_data.py

**Files:**
- Create: `src/gui/tab_data.py`

- [ ] **Step 1: `src/gui/tab_data.py` 작성**

```python
# src/gui/tab_data.py
import csv
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.gui.account_manager import load_accounts
from src.output.sqlite import SQLiteAdapter


class DataTab:
    def __init__(self, parent: tk.Widget, adapter: SQLiteAdapter):
        self.adapter = adapter
        self.frame = tk.Frame(parent)
        self._records: list = []
        self._build()
        self._refresh_accounts()

    def _build(self) -> None:
        # 필터 행
        flt = tk.Frame(self.frame)
        flt.pack(fill="x", padx=10, pady=10)

        tk.Label(flt, text="계정:").pack(side="left")
        self._account_var = tk.StringVar()
        self._account_cb = ttk.Combobox(flt, textvariable=self._account_var,
                                         width=12, state="readonly")
        self._account_cb.pack(side="left", padx=(5, 15))

        tk.Label(flt, text="타입:").pack(side="left")
        self._type_var = tk.StringVar(value="yearly")
        ttk.Combobox(flt, textvariable=self._type_var,
                     values=["hourly", "daily", "monthly", "yearly"],
                     width=10, state="readonly").pack(side="left", padx=(5, 15))

        tk.Button(flt, text="조회", command=self._load_data).pack(side="left")
        tk.Button(flt, text="CSV 내보내기", command=self._export_csv).pack(side="right")

        # Canvas 차트
        self._canvas = tk.Canvas(self.frame, height=220, bg="white",
                                  highlightthickness=1, highlightbackground="#ccc")
        self._canvas.pack(fill="x", padx=10, pady=(0, 5))
        self._canvas.bind("<Configure>", lambda e: self._draw_chart())

        # Treeview
        tree_frame = tk.Frame(self.frame)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=5)

        cols = ("period", "kwh", "hours", "score", "status")
        self._tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=10)
        for col, hdr, w in [
            ("period", "기간", 200), ("kwh", "kWh", 120),
            ("hours", "발전시간(h)", 100), ("score", "완전성(%)", 80),
            ("status", "상태", 70),
        ]:
            self._tree.heading(col, text=hdr)
            self._tree.column(col, width=w, anchor="center")

        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")

    def _refresh_accounts(self) -> None:
        values = [a["id"] for a in load_accounts()]
        self._account_cb["values"] = values
        if values:
            self._account_var.set(values[0])

    def _load_data(self) -> None:
        account_id = self._account_var.get()
        if not account_id:
            return
        self._records = self.adapter.query(account_id, self._type_var.get())
        self._draw_chart()
        self._populate_table()

    def _draw_chart(self) -> None:
        self._canvas.delete("all")
        records = [r for r in self._records if r.kwh is not None]
        if not records:
            return

        w = self._canvas.winfo_width() or 860
        h = 220
        pl, pr, pt, pb = 65, 20, 20, 40
        chart_w = w - pl - pr
        chart_h = h - pt - pb
        max_kwh = max(r.kwh for r in records) or 1
        n = len(records)
        slot = max(1, chart_w // n)
        bar_w = max(4, slot - 4)

        for i, r in enumerate(records):
            x = pl + i * slot
            bh = int((r.kwh / max_kwh) * chart_h)
            y0, y1 = h - pb - bh, h - pb
            self._canvas.create_rectangle(x, y0, x + bar_w, y1,
                                           fill="#4a90d9", outline="")
            if bh > 14:
                self._canvas.create_text(x + bar_w // 2, y0 - 4,
                                          text=f"{r.kwh:,.0f}", font=("", 7), anchor="s")
            lbl = r.period[-7:] if len(r.period) > 7 else r.period
            self._canvas.create_text(x + bar_w // 2, h - pb + 4,
                                      text=lbl, font=("", 7), anchor="n")

        # 축
        self._canvas.create_line(pl, pt, pl, h - pb, fill="#aaa")
        self._canvas.create_line(pl, h - pb, w - pr, h - pb, fill="#aaa")
        self._canvas.create_text(pl - 5, pt, text=f"{max_kwh:,.0f}",
                                  font=("", 7), anchor="e")
        self._canvas.create_text(pl - 5, h - pb, text="0",
                                  font=("", 7), anchor="e")

    def _populate_table(self) -> None:
        for row in self._tree.get_children():
            self._tree.delete(row)
        status_map = {"passed": "✓", "partial": "△", "failed": "✗"}
        for r in self._records:
            self._tree.insert("", "end", values=(
                r.period,
                f"{r.kwh:,.1f}" if r.kwh is not None else "-",
                f"{r.generation_hours:.1f}" if r.generation_hours is not None else "-",
                f"{r.completeness_score:.0f}%",
                status_map.get(r.validation_status, r.validation_status),
            ))

    def _export_csv(self) -> None:
        if not self._records:
            messagebox.showinfo("알림", "먼저 데이터를 조회하세요.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV 파일", "*.csv")],
            initialfile=f"{self._account_var.get()}_{self._type_var.get()}.csv",
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["기간", "kWh", "발전시간(h)", "완전성(%)", "상태"])
            for r in self._records:
                writer.writerow([
                    r.period,
                    r.kwh if r.kwh is not None else "",
                    r.generation_hours if r.generation_hours is not None else "",
                    r.completeness_score,
                    r.validation_status,
                ])
        messagebox.showinfo("완료", f"저장 완료:\n{path}")
```

- [ ] **Step 2: 커밋**

```bash
git add src/gui/tab_data.py
git commit -m "feat: add DataTab with canvas bar chart and treeview"
```

---

## Task 5: tab_accounts.py

**Files:**
- Create: `src/gui/tab_accounts.py`

- [ ] **Step 1: `src/gui/tab_accounts.py` 작성**

```python
# src/gui/tab_accounts.py
import tkinter as tk
from tkinter import messagebox

from src.gui.account_manager import add_account, delete_account, load_accounts
from src.gui.scheduler_bridge import SchedulerBridge


class AccountsTab:
    def __init__(self, parent: tk.Widget, bridge: SchedulerBridge):
        self.bridge = bridge
        self.frame = tk.Frame(parent)
        self._build()
        self._refresh()

    def _build(self) -> None:
        # 계정 목록
        list_frame = tk.LabelFrame(self.frame, text="등록된 계정")
        list_frame.pack(fill="x", padx=10, pady=10)

        self._listbox = tk.Listbox(list_frame, height=6, font=("Courier", 11))
        self._listbox.pack(fill="x", padx=5, pady=(5, 0))

        tk.Button(list_frame, text="삭제",
                  command=self._delete_account).pack(side="right", padx=5, pady=5)

        # 추가 폼
        add_frame = tk.LabelFrame(self.frame, text="계정 추가")
        add_frame.pack(fill="x", padx=10, pady=(0, 10))

        self._id_var = tk.StringVar()
        self._username_var = tk.StringVar()
        self._pw_var = tk.StringVar()

        for row, (label, var, show) in enumerate([
            ("ID",     self._id_var,       ""),
            ("아이디", self._username_var, ""),
            ("비밀번호", self._pw_var,     "●"),
        ]):
            tk.Label(add_frame, text=label, width=8, anchor="e").grid(
                row=row, column=0, padx=(10, 5), pady=6)
            tk.Entry(add_frame, textvariable=var, width=26,
                     show=show).grid(row=row, column=1, padx=5, pady=6, sticky="w")

        tk.Button(add_frame, text="+ 추가",
                  command=self._add_account).grid(row=3, column=1,
                                                   sticky="e", padx=5, pady=5)

    def _refresh(self) -> None:
        self._listbox.delete(0, "end")
        for acc in load_accounts():
            self._listbox.insert("end", f"{acc['id']:<14}{acc['username']}")

    def _add_account(self) -> None:
        account_id = self._id_var.get().strip()
        username   = self._username_var.get().strip()
        password   = self._pw_var.get()

        if not account_id or not username or not password:
            messagebox.showerror("오류", "모든 필드를 입력하세요.")
            return

        if self.bridge.get_status()["running"]:
            messagebox.showwarning("경고",
                "수집이 실행 중입니다.\n정지 후 계정을 추가하세요.")
            return

        try:
            add_account(account_id, username, password)
            self._id_var.set("")
            self._username_var.set("")
            self._pw_var.set("")
            self._refresh()
            messagebox.showinfo("완료", f"계정 '{account_id}'이(가) 추가되었습니다.")
        except ValueError as e:
            messagebox.showerror("오류", str(e))

    def _delete_account(self) -> None:
        sel = self._listbox.curselection()
        if not sel:
            messagebox.showinfo("알림", "삭제할 계정을 선택하세요.")
            return

        if self.bridge.get_status()["running"]:
            messagebox.showwarning("경고",
                "수집이 실행 중입니다.\n정지 후 계정을 삭제하세요.")
            return

        account_id = self._listbox.get(sel[0]).split()[0]
        if not messagebox.askyesno("확인",
                f"계정 '{account_id}'을(를) 삭제하시겠습니까?"):
            return

        delete_account(account_id)
        self._refresh()
```

- [ ] **Step 2: 커밋**

```bash
git add src/gui/tab_accounts.py
git commit -m "feat: add AccountsTab for account add/delete"
```

---

## Task 6: app.py + gui.py + 수동 검증

**Files:**
- Create: `src/gui/app.py`
- Create: `gui.py`

- [ ] **Step 1: `src/gui/app.py` 작성**

```python
# src/gui/app.py
import tkinter as tk
from tkinter import ttk

from src.gui.scheduler_bridge import SchedulerBridge
from src.gui.tab_accounts import AccountsTab
from src.gui.tab_control import ControlTab
from src.gui.tab_data import DataTab
from src.scheduler.scheduler import build_adapter, load_config


class PVScraperApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("PV 스크래퍼 관리")
        root.geometry("900x650")
        root.resizable(False, False)

        cfg = load_config()
        self.adapter = build_adapter(cfg)
        self.bridge = SchedulerBridge()

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.control_tab  = ControlTab(notebook, self.bridge)
        self.data_tab     = DataTab(notebook, self.adapter)
        self.accounts_tab = AccountsTab(notebook, self.bridge)

        notebook.add(self.control_tab.frame,  text="  수집 제어  ")
        notebook.add(self.data_tab.frame,     text="  데이터 조회  ")
        notebook.add(self.accounts_tab.frame, text="  계정 관리  ")

        self.bridge.start_bridge()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self) -> None:
        self.bridge.stop_bridge()
        self.root.destroy()
```

- [ ] **Step 2: `gui.py` 작성**

```python
# gui.py
import tkinter as tk
from src.gui.app import PVScraperApp

if __name__ == "__main__":
    root = tk.Tk()
    PVScraperApp(root)
    root.mainloop()
```

- [ ] **Step 3: 전체 테스트 실행**

```bash
pytest tests/ -v
```
Expected: 모든 기존 테스트 + 새 테스트 통과

- [ ] **Step 4: 앱 실행 및 수동 검증**

```bash
python gui.py
```

검증 체크리스트:
- [ ] 창이 900×650 크기로 열림
- [ ] 탭 3개 (수집 제어 / 데이터 조회 / 계정 관리) 전환 동작
- [ ] 수집 제어: `▶ Historical 시작` → 버튼 비활성화 + 상태 `● 실행 중` 변경 + 로그 출력
- [ ] 수집 제어: `■ 정지` → 상태 `○ 정지` 복귀
- [ ] 데이터 조회: 계정 선택 + `yearly` 선택 + `조회` → 차트 + 테이블 렌더링
- [ ] 데이터 조회: `CSV 내보내기` → 저장 다이얼로그 + 파일 저장
- [ ] 계정 관리: 새 계정 추가 → 목록에 표시
- [ ] 계정 관리: 계정 삭제 → 목록에서 제거

- [ ] **Step 5: 최종 커밋**

```bash
git add src/gui/app.py gui.py
git commit -m "feat: desktop GUI complete — python gui.py to launch"
```
