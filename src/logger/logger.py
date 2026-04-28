import logging
import os
from datetime import datetime

os.makedirs("logs", exist_ok=True)

_fmt = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
logging.basicConfig(
    level=logging.INFO,
    format=_fmt,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(f"logs/{datetime.now().strftime('%Y-%m-%d')}.log",
                            encoding="utf-8"),
    ],
)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def log_account_result(account_id: str, success: bool, detail: str = "") -> None:
    logger = get_logger("account")
    level = logging.INFO if success else logging.ERROR
    msg = f"account={account_id} success={success}"
    if detail:
        msg += f" detail={detail}"
    logger.log(level, msg)


def log_critical_failure(total: int, failed: int) -> None:
    if total > 0 and (failed / total) >= 0.5:
        get_logger("critical").critical(
            f"CRITICAL: {failed}/{total} accounts failed (≥50%)"
        )
