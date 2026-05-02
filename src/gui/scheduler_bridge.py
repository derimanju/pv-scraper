import asyncio
import copy
import logging
import queue
import threading
from datetime import datetime

from src.scheduler.scheduler import build_adapter, build_scheduler, load_accounts, load_config


class QueueLogHandler(logging.Handler):
    def __init__(self, log_queue: queue.Queue):
        super().__init__()
        self._log_queue = log_queue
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
            self._log_queue.put_nowait({
                "level": record.levelname,
                "msg": msg,
                "time": datetime.fromtimestamp(record.created),
            })
        except Exception:
            pass


class SchedulerBridge:
    def __init__(self):
        self.cmd_queue: queue.Queue = queue.Queue()
        self.log_queue: queue.Queue = queue.Queue(maxsize=500)
        self.result_queue: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._scheduler = None
        self._status: dict = {"running": False, "mode": None, "last_result": None}
        self._lock = threading.Lock()

    def start_bridge(self) -> None:
        # Idempotent: do nothing if thread is already alive
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop_bridge(self) -> None:
        self._stop_event.set()

    def get_status(self) -> dict:
        with self._lock:
            return dict(self._status)

    def _run_loop(self) -> None:
        asyncio.run(self._async_main())

    async def _async_main(self) -> None:
        handler = QueueLogHandler(self.log_queue)
        src_logger = logging.getLogger("src")
        prev_level = src_logger.level
        if src_logger.level == logging.NOTSET or src_logger.level > logging.INFO:
            src_logger.setLevel(logging.INFO)
        src_logger.addHandler(handler)
        try:
            while not self._stop_event.is_set():
                await asyncio.sleep(0.2)
                try:
                    cmd = self.cmd_queue.get_nowait()
                    await self._handle_cmd(cmd)
                except queue.Empty:
                    pass
                if self._scheduler is not None:
                    with self._lock:
                        self._status["running"] = self._scheduler.running
                # Drain result_queue and update last_result
                while True:
                    try:
                        result = self.result_queue.get_nowait()
                        ts = result["at"].strftime("%m-%d %H:%M")
                        result_str = (
                            f"마지막: {result['succeeded']}/{result['total']} 성공 | {ts}"
                        )
                        with self._lock:
                            self._status["last_result"] = result_str
                    except queue.Empty:
                        break
        finally:
            if self._scheduler and self._scheduler.running:
                self._scheduler.shutdown(wait=False)
            src_logger.removeHandler(handler)
            if src_logger.level != prev_level:
                src_logger.setLevel(prev_level)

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
            # Avoid mutating the loaded config dict in place; shallow-copy the nested dict
            scheduler_cfg = copy.copy(cfg["scheduler"])
            scheduler_cfg["run_mode"] = mode
            cfg = dict(cfg)
            cfg["scheduler"] = scheduler_cfg

            accounts = load_accounts()
            adapter = build_adapter(cfg)
            result_queue = self.result_queue

            self._scheduler = build_scheduler(cfg, accounts, adapter)

            # Wrap the scheduler's existing job to post structured results
            # We do this by replacing jobs with wrapped versions after building.
            original_jobs = self._scheduler.get_jobs()
            for job in original_jobs:
                original_func = job.func

                async def wrapped_job(
                    _orig=original_func,
                    _accounts=accounts,
                    _rq=result_queue,
                ):
                    result = await _orig()
                    succeeded, total = result if result else (len(_accounts), len(_accounts))
                    # Post result after job completes
                    _rq.put_nowait({
                        "succeeded": succeeded,
                        "total": total,
                        "at": datetime.now(),
                    })

                job.modify(func=wrapped_job)

            self._scheduler.start()
            with self._lock:
                self._status["running"] = True
                self._status["mode"] = mode
        except Exception as e:
            logging.getLogger("src.bridge").error(f"스케줄러 시작 실패: {e}")

    async def _stop_scheduler(self) -> None:
        if self._scheduler and self._scheduler.running:
            self._scheduler.shutdown(wait=False)
        self._scheduler = None
        with self._lock:
            self._status["running"] = False
