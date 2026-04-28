import asyncio
from src.scheduler.scheduler import load_config, load_accounts, build_adapter, build_scheduler


def main():
    cfg = load_config()
    accounts = load_accounts()
    adapter = build_adapter(cfg)
    scheduler = build_scheduler(cfg, accounts, adapter)

    scheduler.start()
    print(f"[PV Scraper] Started. mode={cfg['scheduler']['run_mode']}, "
          f"accounts={len(accounts)}")

    try:
        asyncio.get_event_loop().run_forever()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        print("[PV Scraper] Stopped.")


if __name__ == "__main__":
    main()
