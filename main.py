import logging
import yaml
from pathlib import Path
from dotenv import load_dotenv

from cost_engine import CostEngine
from snapshot_manager import SnapshotManager
from anomaly_engine import AnomalyEngine
from report_engine import ReportEngine
from notifier import Notifier

load_dotenv()

Path("logs").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler("logs/bot.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("main")


def load_config(path="config.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


def build_daily_report(account_cfg: dict, config: dict):
    name     = account_cfg["name"]
    role_arn = account_cfg.get("role_arn")
    log.info(f"[{name}] Building daily report")

    engine   = CostEngine(role_arn)
    snapmgr  = SnapshotManager(name)
    anom_eng = AnomalyEngine(config["anomaly"])
    reporter = ReportEngine()

    yesterday_data, yesterday_date = engine.fetch_by_service(days_ago=2)
    prev_data,      prev_date      = engine.fetch_by_service(days_ago=3)

    snapmgr.save(yesterday_date, yesterday_data)

    history   = snapmgr.load_history()
    baseline  = anom_eng.compute_baseline(history)
    anomalies = anom_eng.detect(yesterday_data, prev_data, baseline)

    breakdowns = {}
    for a in anomalies:
        svc = a["service"]
        breakdowns[svc] = {
            "yesterday": engine.fetch_service_breakdown(svc, days_ago=2),
            "prev":      engine.fetch_service_breakdown(svc, days_ago=3),
        }

    report = reporter.daily(
        account=name,
        yesterday_data=yesterday_data,
        prev_data=prev_data,
        yesterday_date=yesterday_date,
        prev_date=prev_date,
        anomalies=anomalies,
        breakdowns=breakdowns,
        display_name=account_cfg.get("display_name"),
    )

    log.info(f"[{name}] Report built ({len(anomalies)} anomaly(s))")
    return report, yesterday_date, len(anomalies)


def build_weekly_report(account_cfg: dict):
    name    = account_cfg["name"]
    history = SnapshotManager(name).load_history()
    report  = ReportEngine().weekly(
        account=name,
        history=history,
        display_name=account_cfg.get("display_name"),
    )
    log.info(f"[{name}] Weekly report built")
    return report


def run_daily(config: dict):
    reports      = []
    total_anomalies = 0
    report_date  = ""
    accounts     = config["accounts"]

    for account in accounts:
        try:
            report, date, anomaly_count = build_daily_report(account, config)
            reports.append(report)
            total_anomalies += anomaly_count
            report_date = date
        except Exception as e:
            log.error(f"[{account['name']}] Failed: {e}", exc_info=True)
            reports.append(f"[{account['name']}] ERROR: {e}")

    sep = "\n\n" + "▓" * 62 + "\n" + "▓" * 62 + "\n\n"
    combined = sep.join(reports)
    subject  = f"AWS Daily Cost Report — {report_date} ({total_anomalies} anomaly(s))"

    notifier = Notifier(config)
    notifier.send(combined, subject=subject)
    log.info(f"Combined daily report sent — {len(reports)} accounts, {total_anomalies} anomaly(s)")


def run_weekly(config: dict):
    reports = []

    for account in config["accounts"]:
        try:
            reports.append(build_weekly_report(account))
        except Exception as e:
            log.error(f"[{account['name']}] Failed: {e}", exc_info=True)
            reports.append(f"[{account['name']}] ERROR: {e}")

    sep = "\n\n" + "▓" * 62 + "\n" + "▓" * 62 + "\n\n"
    combined = sep.join(reports)
    notifier = Notifier(config)
    notifier.send(combined, subject="AWS Weekly Cost Summary — All Accounts")
    log.info("Combined weekly summary sent")


if __name__ == "__main__":
    import sys
    config = load_config()
    mode   = sys.argv[1] if len(sys.argv) > 1 else "daily"

    try:
        if mode == "weekly":
            run_weekly(config)
        else:
            run_daily(config)
    except Exception as e:
        log.error(f"Fatal error: {e}", exc_info=True)
        Notifier(config).send_error("all accounts", mode, str(e))
