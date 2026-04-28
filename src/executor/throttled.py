import asyncio
import random
from collections.abc import Callable, Awaitable


class ThrottledExecutor:
    def __init__(self, max_concurrent: int = 2,
                 delay_between: float = 30.0,
                 jitter: float = 10.0):
        self.max_concurrent = max_concurrent
        self.delay_between = delay_between
        self.jitter = jitter

    async def run(
        self,
        accounts: list[str],
        worker_fn: Callable[[str], Awaitable[None]],
    ) -> dict[str, str]:
        semaphore = asyncio.Semaphore(self.max_concurrent)
        errors: dict[str, str] = {}

        async def _run_one(account_id: str):
            async with semaphore:
                try:
                    await worker_fn(account_id)
                except Exception as e:
                    errors[account_id] = str(e)

        tasks = []
        for i, account_id in enumerate(accounts):
            if i > 0:
                delay = self.delay_between + random.uniform(-self.jitter, self.jitter)
                await asyncio.sleep(max(0, delay))
            tasks.append(asyncio.create_task(_run_one(account_id)))

        await asyncio.gather(*tasks)
        return errors
