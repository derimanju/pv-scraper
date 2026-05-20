import asyncio
import os
from datetime import datetime, timedelta

import yaml
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv

from src.executor.throttled import ThrottledExecutor
from src.logger.logger import get_logger, log_account_result, log_critical_failure
from src.output.base import OutputAdapter
from src.output.sqlite import SQLiteAdapter
from src.pipeline.aggregator import aggregate_daily, aggregate_monthly, aggregate_yearly
from src.pipeline.normalizer import normalize
from src.pipeline.parser import parse_table
from src.pipeline.validator import validate
from src.scraper.collector import Collector, DataType
from src.scraper.login import login

load_dotenv()
logger = get_logger("scheduler")


def load_config(path: str = "config/config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def load_accounts(path: str = "config/accounts.yaml") -> list[dict]:
    with open(path) as f:
        data = yaml.safe_load(f)
    accounts = data["accounts"]
    for acc in accounts:
        env_key = f"{acc['id'].upper()}_PASSWORD"
        acc["password"] = os.environ.get(env_key, "")
    return accounts


def build_adapter(cfg: dict) -> OutputAdapter:
    output_type = cfg.get("output", {}).get("type", "sqlite")
    if output_type == "firebase":
        from src.output.firebase import FirebaseAdapter
        service_account_path = cfg["output"].get("service_account_path", "config/firebase_credentials.json")
        collection_name = cfg["output"].get("collection_name", "pv_data")
        adapter = FirebaseAdapter(service_account_path, collection_name)
    else:
        path = cfg["output"]["path"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        adapter = SQLiteAdapter(path)
        
    adapter.setup()
    return adapter


def _extract_period(row: dict, dtype_str: str) -> str | None:
    """페이지별 기간 컬럼을 정규화된 기간 문자열로 변환. Sum 행이면 None 반환."""
    name = row.get("발전소명", row.get("현장명", ""))
    if name == "Sum":
        return None

    now = datetime.now()
    if dtype_str == "hourly":
        val = row.get("시간", "")
        return val if val else None
    elif dtype_str == "daily":
        day = row.get("날짜", "")
        if not day.isdigit():
            return None
        return f"{now.strftime('%Y-%m')}-{day.zfill(2)}"
    elif dtype_str == "monthly":
        month = row.get("월", "")
        if not month.isdigit():
            return None
        return f"{now.strftime('%Y')}-{month.zfill(2)}"
    elif dtype_str == "yearly":
        year = row.get("연도", "")
        return year if year else None
    return None


async def run_historical(account: dict, adapter: OutputAdapter, cfg: dict) -> None:
    headless = cfg["scraper"].get("headless", True)
    playwright, context = await login(account["username"], account["password"], headless)
    try:
        collector = Collector(context, account["id"], account["username"],
                              account["password"], headless)
        html_map = await collector.collect_all_historical()
        for dtype_str, html in html_map.items():
            rows = parse_table(html)
            for row in rows:
                period = _extract_period(row, dtype_str)
                if period is None:
                    continue
                record = normalize([row], account_id=account["id"],
                                   data_type=dtype_str, period=period)
                record = validate(record)
                adapter.save(record)
        log_account_result(account["id"], True, "historical complete")
    finally:
        await context.close()
        await playwright.stop()


async def run_incremental(account: dict, adapter: OutputAdapter, cfg: dict) -> None:
    headless = cfg["scraper"].get("headless", True)
    playwright, context = await login(account["username"], account["password"], headless)
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        collector = Collector(context, account["id"], account["username"],
                              account["password"], headless)
        html = await collector.collect_incremental()
        rows = parse_table(html)

        for row in rows:
            name = row.get("발전소명", row.get("현장명", ""))
            if name == "Sum":
                continue
            # 사이트의 시간 컬럼값: "2026-04-28 00:00" 형태 (날짜 포함)
            period = row.get("시간", f"{today} unknown")
            record = normalize([row], account_id=account["id"],
                               data_type="hourly", period=period)
            record = validate(record)
            adapter.save(record)

        # 오늘의 모든 시간별 레코드를 DB에서 조회하여 집계
        all_hourly = adapter.query(account["id"], "hourly")
        today_hourly = [r for r in all_hourly if r.period.startswith(today)]

        daily = aggregate_daily(today_hourly, account["id"], today)
        adapter.replace(daily)

        month = datetime.now().strftime("%Y-%m")
        all_daily = adapter.query(account["id"], "daily")
        monthly = aggregate_monthly(
            [r for r in all_daily if r.period.startswith(month)],
            account["id"], month,
        )
        adapter.replace(monthly)

        year = datetime.now().strftime("%Y")
        all_monthly = adapter.query(account["id"], "monthly")
        yearly = aggregate_yearly(
            [r for r in all_monthly if r.period.startswith(year)],
            account["id"], year,
        )
        adapter.replace(yearly)

        log_account_result(account["id"], True, "incremental complete")
    finally:
        await context.close()
        await playwright.stop()


def build_scheduler(cfg: dict, accounts: list[dict], adapter: OutputAdapter) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    executor_cfg = cfg["executor"]
    executor = ThrottledExecutor(
        max_concurrent=executor_cfg["max_concurrent"],
        delay_between=executor_cfg["delay_between_seconds"],
        jitter=executor_cfg["jitter_seconds"],
    )
    run_mode = cfg["scheduler"]["run_mode"]

    async def job():
        logger.info(f"Job started: mode={run_mode}")
        account_ids = [a["id"] for a in accounts]
        account_map = {a["id"]: a for a in accounts}

        async def worker(account_id: str):
            acc = account_map[account_id]
            if run_mode == "historical":
                await run_historical(acc, adapter, cfg)
            else:
                await run_incremental(acc, adapter, cfg)

        errors = await executor.run(account_ids, worker)
        log_critical_failure(len(account_ids), len(errors))
        succeeded = len(account_ids) - len(errors)
        logger.info(f"Job done: {succeeded}/{len(account_ids)} succeeded")
        return (succeeded, len(account_ids))

    if run_mode == "historical":
        scheduler.add_job(job, "date", run_date=datetime.now() + timedelta(seconds=2))
    else:
        runs = cfg["scheduler"].get("incremental_runs_per_day", 5)
        interval_minutes = int(24 * 60 / runs)
        scheduler.add_job(job, "interval", minutes=interval_minutes)

    return scheduler
