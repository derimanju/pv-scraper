import logging
import queue
import time


def _poll_queue(q: queue.Queue, predicate, timeout: float = 2.0):
    """Poll *q* until *predicate(entry)* is True or *timeout* seconds elapse."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            entry = q.get_nowait()
            if predicate(entry):
                return entry
        except queue.Empty:
            time.sleep(0.05)
    return None


def _wait_until(condition_fn, timeout: float = 2.0, interval: float = 0.05):
    """Return True as soon as *condition_fn()* is truthy, False on timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition_fn():
            return True
        time.sleep(interval)
    return False


def test_initial_status():
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    status = bridge.get_status()
    assert status["running"] is False
    assert status["mode"] is None
    assert status["last_result"] is None


def test_bridge_starts_and_log_queue_receives():
    from src.gui.scheduler_bridge import SchedulerBridge, QueueLogHandler
    bridge = SchedulerBridge()
    bridge.start_bridge()

    # Wait for thread to start AND for the async loop to have attached its handler
    src_logger = logging.getLogger("src")
    assert _wait_until(
        lambda: any(isinstance(h, QueueLogHandler) for h in src_logger.handlers),
        timeout=2.0,
    ), "Bridge handler was not attached to 'src' logger in time"

    # Emit a log on the "src" hierarchy (which the bridge handler is attached to)
    logging.getLogger("src.test_bridge").info("hello from test")

    entry = _poll_queue(bridge.log_queue, lambda e: "hello from test" in e["msg"])

    bridge.stop_bridge()
    assert entry is not None
    # Verify spec: entry must have "level", "msg", and "time" keys
    assert "level" in entry
    assert "msg" in entry
    assert "time" in entry


def test_log_entry_has_time_key():
    """QueueLogHandler.emit must include a 'time' key per the design spec."""
    from src.gui.scheduler_bridge import QueueLogHandler
    q = queue.Queue(maxsize=500)
    handler = QueueLogHandler(q)
    record = logging.LogRecord(
        name="src.test", level=logging.INFO, pathname="", lineno=0,
        msg="test message", args=(), exc_info=None,
    )
    handler.emit(record)
    entry = q.get_nowait()
    assert "time" in entry
    assert "level" in entry
    assert "msg" in entry


def test_stop_command_sets_running_false():
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    bridge.start_bridge()
    assert _wait_until(lambda: bridge._thread is not None and bridge._thread.is_alive())

    bridge.cmd_queue.put({"action": "stop"})
    assert _wait_until(lambda: bridge.get_status()["running"] is False)

    bridge.stop_bridge()
    assert bridge.get_status()["running"] is False


def test_start_bridge_idempotent():
    """Calling start_bridge() twice must not spawn a second thread."""
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    bridge.start_bridge()
    assert _wait_until(lambda: bridge._thread is not None and bridge._thread.is_alive())

    first_thread = bridge._thread
    bridge.start_bridge()  # second call — should be a no-op
    assert bridge._thread is first_thread, "start_bridge() must not replace a live thread"

    bridge.stop_bridge()


def test_stop_bridge_uses_event():
    """stop_bridge() must set the threading.Event, not a plain bool."""
    from src.gui.scheduler_bridge import SchedulerBridge
    bridge = SchedulerBridge()
    bridge.start_bridge()
    assert _wait_until(lambda: bridge._thread is not None and bridge._thread.is_alive())

    assert not bridge._stop_event.is_set()
    bridge.stop_bridge()
    assert bridge._stop_event.is_set()


def test_root_logger_not_mutated():
    """The bridge must NOT attach its handler to the root logger."""
    import logging
    from src.gui.scheduler_bridge import SchedulerBridge, QueueLogHandler

    root = logging.getLogger()
    handlers_before = list(root.handlers)

    bridge = SchedulerBridge()
    bridge.start_bridge()
    assert _wait_until(lambda: bridge._thread is not None and bridge._thread.is_alive())
    time.sleep(0.1)  # Give the async loop a moment to attach its handler

    bridge_handlers_on_root = [
        h for h in root.handlers
        if isinstance(h, QueueLogHandler) and h not in handlers_before
    ]
    bridge.stop_bridge()

    assert bridge_handlers_on_root == [], (
        "QueueLogHandler must not be attached to the root logger"
    )
