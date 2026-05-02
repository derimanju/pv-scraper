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
