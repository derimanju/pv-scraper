import asyncio
from enum import Enum
from playwright.async_api import BrowserContext
from src.scraper.login import is_session_expired, login


class DataType(Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    MONTHLY = "monthly"
    YEARLY = "yearly"

    @property
    def url(self) -> str:
        urls = {
            "hourly": "https://pv.hyosung.com/SrStMng/SSM010.aspx",
            "daily": "https://pv.hyosung.com/SrStMng/SSM030.aspx",
            "monthly": "https://pv.hyosung.com/SrStMng/SSM050.aspx",
            "yearly": "https://pv.hyosung.com/SrStMng/SSM055.aspx",
        }
        return urls[self.value]


class Collector:
    def __init__(self, context: BrowserContext, account_id: str,
                 username: str = "", password: str = "", headless: bool = True):
        self.context = context
        self.account_id = account_id
        self._username = username
        self._password = password
        self._headless = headless
        self._playwright = None

    async def collect_page(self, data_type: DataType, retry: int = 3) -> str:
        backoff = [1, 2, 4]
        for attempt in range(retry):
            try:
                page = await self.context.new_page()
                await page.goto(data_type.url)
                await page.wait_for_load_state("networkidle")

                if is_session_expired(page):
                    await page.close()
                    await self._relogin()
                    continue

                html = await page.content()
                await page.close()
                return html
            except Exception:
                await asyncio.sleep(backoff[min(attempt, len(backoff) - 1)])
                if attempt == retry - 1:
                    raise
        raise RuntimeError(
            f"Max retries exceeded collecting {data_type.value}: session could not be recovered"
        )

    async def _relogin(self):
        await self.context.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._playwright, self.context = await login(
            self._username, self._password, self._headless
        )

    async def collect_all_historical(self) -> dict[str, str]:
        results = {}
        for dt in DataType:
            results[dt.value] = await self.collect_page(dt)
        return results

    async def collect_incremental(self) -> str:
        return await self.collect_page(DataType.HOURLY)
