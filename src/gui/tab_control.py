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
        self._result_label = tk.Label(top, text="마지막: -", fg="gray")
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
        entries = []
        while True:
            try:
                entries.append(self.bridge.log_queue.get_nowait())
            except queue.Empty:
                break

        if entries:
            self._log.config(state="normal")
            for entry in entries:
                tag = entry["level"] if entry["level"] in ("WARNING", "ERROR", "CRITICAL") else ""
                self._log.insert("end", entry["msg"] + "\n", tag)
            lines = int(self._log.index("end-1c").split(".")[0])
            if lines > MAX_LOG_LINES:
                self._log.delete("1.0", f"{lines - MAX_LOG_LINES}.0")
            self._log.config(state="disabled")
            self._log.see("end")

        self.frame.after(200, self._poll)
