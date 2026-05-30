import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)
MAX_HISTORY = 90  # keep 90 days for a stronger baseline


class SnapshotManager:
    def __init__(self, account_name: str):
        self._dir = Path(f"data/{account_name}/history")
        self._dir.mkdir(parents=True, exist_ok=True)

    def save(self, date_str: str, cost_data: dict):
        path = self._dir / f"{date_str}.json"
        with open(path, "w") as f:
            json.dump({"date": date_str, "services": cost_data}, f, indent=2)
        log.debug(f"Saved snapshot {date_str}")
        self._cleanup()

    def load_history(self) -> list:
        history = []
        for f in sorted(self._dir.glob("*.json")):
            try:
                with open(f) as fh:
                    history.append(json.load(fh))
            except Exception as e:
                log.warning(f"Skipping corrupt snapshot {f.name}: {e}")
        return history

    def _cleanup(self):
        files = sorted(self._dir.glob("*.json"))
        for old in files[:-MAX_HISTORY]:
            old.unlink()
            log.debug(f"Removed old snapshot {old.name}")
