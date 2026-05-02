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
        root_logger = logging.getLogger()
        prev_level = root_logger.level
        if root_logger.level == logging.NOTSET or root_logger.level > logging.INFO:
            root_logger.setLevel(logging.INFO)
        root_logger.addHandler(handler)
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
            root_logger.removeHandler(handler)
            if root_logger.level != prev_level:
                root_logger.setLevel(prev_level)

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
