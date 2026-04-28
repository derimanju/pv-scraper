import asyncio
import os
from datetime import datetime, timedelta

import yaml
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv

from src.executor.throttled import ThrottledExecutor
from src.logger.logger import get_logger, log_account_result, log_critical_failure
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


def build_adapter(cfg: dict) -> SQLiteAdapter:
    path = cfg["output"]["path"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    adapter = SQLiteAdapter(path)
    adapter.setup()
    return adapter


async def run_historical(account: dict, adapter: SQLiteAdapter, cfg: dict) -> None:
    headless = cfg["scraper"].get("headless", True)
    playwright, context = await login(account["username"], account["password"], headless)
    try:
        collector = Collector(context, account["id"], account["username"],
                              account["password"], headless)
        html_map = await collector.collect_all_historical()
        for dtype_str, html in html_map.items():
            rows = parse_table(html)
            # Historical: 각 행이 하나의 시간 단위
            for row in rows:
                period = row.get("시간", row.get("일자", row.get("월", row.get("연도", "unknown"))))
                record = normalize([row], account_id=account["id"],
                                   data_type=dtype_str, period=period)
                record = validate(record)
                adapter.save(record)
        log_account_result(account["id"], True, "historical complete")
    finally:
        await context.close()
        await playwright.stop()


async def run_incremental(account: dict, adapter: SQLiteAdapter, cfg: dict) -> None:
    headless = cfg["scraper"].get("headless", True)
    playwright, context = await login(account["username"], account["password"], headless)
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        collector = Collector(context, account["id"], account["username"],
                              account["password"], headless)
        html = await collector.collect_incremental()
        rows = parse_table(html)

        hourly_records = []
        for row in rows:
            period_val = row.get("시간", "unknown")
            period = f"{today} {period_val}"
            record = normalize([row], account_id=account["id"],
                               data_type="hourly", period=period)
            record = validate(record)
            adapter.save(record)
            hourly_records.append(record)

        # 집계 저장
        daily = aggregate_daily(hourly_records, account["id"], today)
        adapter.save(daily)

        month = datetime.now().strftime("%Y-%m")
        daily_records = adapter.query(account["id"], "daily")
        monthly = aggregate_monthly(
            [r for r in daily_records if r.period.startswith(month)],
            account["id"], month
        )
        adapter.save(monthly)

        year = datetime.now().strftime("%Y")
        monthly_records = adapter.query(account["id"], "monthly")
        yearly = aggregate_yearly(
            [r for r in monthly_records if r.period.startswith(year)],
            account["id"], year
        )
        adapter.save(yearly)

        log_account_result(account["id"], True, "incremental complete")
    finally:
        await context.close()
        await playwright.stop()


def build_scheduler(cfg: dict, accounts: list[dict], adapter: SQLiteAdapter) -> AsyncIOScheduler:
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
        logger.info(f"Job done: {len(account_ids)-len(errors)}/{len(account_ids)} succeeded")

    if run_mode == "historical":
        scheduler.add_job(job, "date", run_date=datetime.now() + timedelta(seconds=2))
    else:
        runs = cfg["scheduler"].get("incremental_runs_per_day", 5)
        interval_minutes = int(24 * 60 / runs)
        scheduler.add_job(job, "interval", minutes=interval_minutes)

    return scheduler
