#!/usr/bin/env python3
# Seeds historical cost snapshots so the anomaly baseline has enough data.
# Run once before starting the bot: python backfill.py

import yaml
from cost_engine import CostEngine
from snapshot_manager import SnapshotManager

DAYS = 30


def backfill(account_name: str, profile: str, days: int = DAYS):
    engine  = CostEngine(profile)
    snapmgr = SnapshotManager(account_name)
    print(f"Backfilling {days} days for [{account_name}] (profile: {profile})")

    for i in range(days, 0, -1):
        data, date = engine.fetch_by_service(days_ago=i)
        snapmgr.save(date, data)
        print(f"  {date}  ${sum(data.values()):.2f}")

    print(f"Done — {days} snapshots saved to data/{account_name}/history/\n")


if __name__ == "__main__":
    with open("config.yaml") as f:
        config = yaml.safe_load(f)

    for account in config["accounts"]:
        backfill(account["name"], account["profile"])
