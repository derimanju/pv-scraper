import os
import uvicorn
from fastapi import FastAPI, HTTPException
from src.scheduler.scheduler import load_config, load_accounts, build_adapter, run_incremental, run_historical
from src.executor.throttled import ThrottledExecutor
from src.logger.logger import get_logger, log_critical_failure

logger = get_logger("cloud_run")
app = FastAPI(title="Hyosung PV Scraper Cloud Run Trigger")

@app.post("/trigger")
async def trigger_scraper():
    """
    Cloud Scheduler calls this endpoint to trigger the scraper.
    By default it runs synchronously and returns the result, which works for Cloud Run's long timeout.
    """
    try:
        cfg = load_config()
        accounts = load_accounts()
        adapter = build_adapter(cfg)
        
        executor_cfg = cfg["executor"]
        executor = ThrottledExecutor(
            max_concurrent=executor_cfg["max_concurrent"],
            delay_between=executor_cfg["delay_between_seconds"],
            jitter=executor_cfg["jitter_seconds"],
        )
        run_mode = cfg["scheduler"]["run_mode"]

        logger.info(f"Triggering Scraper Job: mode={run_mode}, accounts={len(accounts)}")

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
        
        return {
            "status": "success",
            "run_mode": run_mode,
            "succeeded": succeeded,
            "failed": len(errors),
            "total": len(account_ids)
        }
    except Exception as e:
        logger.error(f"Error during trigger: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run("cloud_run:app", host="0.0.0.0", port=port)
