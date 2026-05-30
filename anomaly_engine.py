import statistics
import logging

log = logging.getLogger(__name__)


class AnomalyEngine:
    def __init__(self, cfg: dict):
        self.window      = cfg.get("rolling_window_days", 14)
        self.z_threshold = cfg.get("z_score_threshold", 2.0)
        self.min_cost    = cfg.get("min_cost_threshold", 1.0)
        self.min_impact  = cfg.get("min_impact_percent", 5.0)
        self.dod_pct     = cfg.get("day_over_day_pct_threshold", 30.0)
        self.abs_spike   = cfg.get("absolute_spike_threshold", 10.0)

    def compute_baseline(self, history: list) -> dict:
        recent   = history[-self.window:]
        svc_vals = {}

        for day in recent:
            for svc, cost in day["services"].items():
                svc_vals.setdefault(svc, []).append(cost)

        baseline = {}
        for svc, vals in svc_vals.items():
            if len(vals) >= 5:
                mean = statistics.mean(vals)
                std  = statistics.stdev(vals) if len(vals) > 1 else 0
                baseline[svc] = {"mean": mean, "std": std, "samples": len(vals)}

        return baseline

    def detect(self, today: dict, prev: dict, baseline: dict) -> list:
        anomalies    = []
        total_today  = sum(today.values())
        total_prev   = sum(prev.values())
        total_delta  = total_today - total_prev

        for svc in set(today) | set(prev):
            cost_today = today.get(svc, 0)
            cost_prev  = prev.get(svc, 0)
            delta      = cost_today - cost_prev
            impact     = (abs(delta) / abs(total_delta) * 100) if total_delta != 0 else 0
            reasons    = []
            severity   = "WARNING"

            # 1. Z-score deviation from 14-day baseline
            if svc in baseline and cost_today >= self.min_cost:
                mean = baseline[svc]["mean"]
                std  = baseline[svc]["std"]
                if std > 0:
                    z = (cost_today - mean) / std
                    if abs(z) >= self.z_threshold and impact >= self.min_impact:
                        reasons.append(f"Z-score {z:+.1f} (14-day avg ${mean:.2f})")
                        if abs(z) >= 3:
                            severity = "CRITICAL"

            # 2. Day-over-day % spike (increases only; drops are caught by Z-score)
            if cost_prev > 0 and cost_today >= self.min_cost and impact >= self.min_impact:
                pct = (delta / cost_prev) * 100
                if pct >= self.dod_pct:
                    reasons.append(f"+{pct:.1f}% vs previous day")
                    if pct >= 100:
                        severity = "CRITICAL"

            # 3. Absolute dollar spike
            if delta >= self.abs_spike and cost_today >= self.min_cost and impact >= self.min_impact:
                reasons.append(f"+${delta:.2f} absolute increase")

            # 4. Brand-new service
            if cost_prev == 0 and cost_today >= self.min_cost:
                reasons.append("new charge — service not seen before")

            if reasons:
                anomalies.append({
                    "service":  svc,
                    "cost":     cost_today,
                    "prev":     cost_prev,
                    "delta":    delta,
                    "severity": severity,
                    "reasons":  reasons,
                    "mean":     baseline.get(svc, {}).get("mean", 0),
                })

        # CRITICAL first, then by absolute delta size
        anomalies.sort(key=lambda x: (x["severity"] == "WARNING", -abs(x["delta"])))
        return anomalies
