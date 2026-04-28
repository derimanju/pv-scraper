import asyncio
import pytest
from unittest.mock import AsyncMock
from src.executor.throttled import ThrottledExecutor

@pytest.mark.asyncio
async def test_all_tasks_complete():
    results = []

    async def worker(account_id: str):
        results.append(account_id)

    executor = ThrottledExecutor(max_concurrent=2, delay_between=0, jitter=0)
    accounts = ["acc1", "acc2", "acc3"]
    await executor.run(accounts, worker)

    assert sorted(results) == ["acc1", "acc2", "acc3"]

@pytest.mark.asyncio
async def test_failed_worker_does_not_stop_others():
    results = []

    async def worker(account_id: str):
        if account_id == "acc2":
            raise RuntimeError("acc2 failed")
        results.append(account_id)

    executor = ThrottledExecutor(max_concurrent=2, delay_between=0, jitter=0)
    accounts = ["acc1", "acc2", "acc3"]
    errors = await executor.run(accounts, worker)

    assert sorted(results) == ["acc1", "acc3"]
    assert "acc2" in errors

@pytest.mark.asyncio
async def test_max_concurrent_respected():
    active = []
    peak = []

    async def worker(account_id: str):
        active.append(account_id)
        peak.append(len(active))
        await asyncio.sleep(0.05)
        active.remove(account_id)

    executor = ThrottledExecutor(max_concurrent=2, delay_between=0, jitter=0)
    await executor.run(["a", "b", "c", "d"], worker)
    assert max(peak) <= 2
