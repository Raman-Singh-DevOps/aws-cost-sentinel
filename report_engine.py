import statistics
from datetime import datetime

USAGE_LABELS = {
    "VolumeUsage":   "EBS volume usage",
    "SnapshotUsage": "EBS snapshot storage",
    "DataTransfer":  "Data transfer",
    "BoxUsage":      "EC2 instance hours",
    "LoadBalancer":  "Load balancer traffic",
    "NATGateway":    "NAT Gateway traffic",
    "Redshift":      "Redshift compute",
    "TimedStorage":  "S3 storage",
    "Requests":      "S3 API requests",
    "AWS-Out":       "Cross-region transfer",
}

W = 62  # total report width


def _label(usage_type: str) -> str:
    for key, label in USAGE_LABELS.items():
        if key in usage_type:
            return label
    return usage_type


def _bar(value: float, max_val: float, width: int = 20) -> str:
    if max_val == 0:
        return " " * width
    filled = int(round(value / max_val * width))
    return "█" * filled + "░" * (width - filled)


def _weekday(date_str: str) -> str:
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%a")


class ReportEngine:

    def daily(self, account, yesterday_data, prev_data, yesterday_date,
              prev_date, anomalies, breakdowns, display_name=None) -> str:

        label   = display_name or account
        total_y = sum(yesterday_data.values())
        total_p = sum(prev_data.values())
        net     = total_y - total_p
        net_pct = (net / total_p * 100) if total_p else 0
        arrow   = "▲" if net > 0 else "▼"
        day_p   = _weekday(prev_date)
        day_y   = _weekday(yesterday_date)

        lines = []
        lines.append("━" * W)
        lines.append(f"  📊 AWS DAILY COST REPORT — {label}")
        lines.append("━" * W)
        lines.append("")

        # ── Date comparison header ────────────────────────────────────────────
        lines.append(f"  {'':4}  {'Date':<14}  {'Total':>10}  {'vs Prev Day':>20}")
        lines.append(f"  {'─'*4}  {'─'*14}  {'─'*10}  {'─'*20}")
        lines.append(f"  {'':4}  {prev_date} {day_p:<3}  ${total_p:>9,.2f}")
        change_str = f"{arrow} {net:+,.2f}  ({net_pct:+.1f}%)"
        lines.append(f"  {'':4}  {yesterday_date} {day_y:<3}  ${total_y:>9,.2f}  {change_str}")
        lines.append("")

        # ── Anomalies ─────────────────────────────────────────────────────────
        if anomalies:
            lines.append("━" * W)
            lines.append(f"  🚨 {len(anomalies)} ANOMALY(S) DETECTED")
            lines.append("━" * W)
            lines.append("")

            for a in anomalies:
                icon  = "🔴 CRITICAL" if a["severity"] == "CRITICAL" else "🟡 WARNING"
                d_pct = ((a["cost"] - a["prev"]) / a["prev"] * 100) if a["prev"] else 0
                lines.append(f"  {icon} — {a['service']}")
                lines.append(f"  {'─' * (W - 2)}")
                lines.append(f"  {'':4}  {prev_date} {day_p:<3}  ${a['prev']:>9,.2f}")
                a_arrow = "▲" if a["delta"] > 0 else "▼"
                lines.append(f"  {'':4}  {yesterday_date} {day_y:<3}  ${a['cost']:>9,.2f}  {a_arrow} {a['delta']:+,.2f} ({d_pct:+.1f}%)")
                if a["mean"]:
                    lines.append(f"  {'':4}  14-day avg      ${a['mean']:>9,.2f}")
                lines.append("")
                lines.append(f"  Why flagged:")
                for r in a["reasons"]:
                    lines.append(f"    • {r}")

                bd = breakdowns.get(a["service"])
                if bd:
                    y_bd     = bd["yesterday"]
                    p_bd     = bd["prev"]
                    all_keys = set(y_bd) | set(p_bd)
                    drivers  = sorted(
                        [(k, y_bd.get(k, 0) - p_bd.get(k, 0)) for k in all_keys],
                        key=lambda x: -abs(x[1]),
                    )[:3]
                    non_zero = [(k, d) for k, d in drivers if abs(d) > 0.01]
                    if non_zero:
                        lines.append(f"  Root cause:")
                        for (utype, region), delta in non_zero:
                            lines.append(f"    → {_label(utype)} ({region}): {delta:+,.2f}")
                lines.append("")

        else:
            lines.append("━" * W)
            lines.append("  ✅ NO ANOMALIES — costs look normal")
            lines.append("━" * W)
            lines.append("")

        # ── Service breakdown table ───────────────────────────────────────────
        lines.append("━" * W)
        lines.append("  📋 SERVICE BREAKDOWN")
        lines.append("━" * W)
        lines.append("")

        col_svc  = 36
        col_prev = 10
        col_curr = 10
        col_chg  = 18

        hdr = (f"  {'Service':<{col_svc}}  {prev_date:>{col_prev}}"
               f"  {yesterday_date:>{col_curr}}  {'Change':>{col_chg}}")
        lines.append(hdr)
        lines.append(f"  {'─'*col_svc}  {'─'*col_prev}  {'─'*col_curr}  {'─'*col_chg}")

        all_svcs = sorted(
            set(yesterday_data) | set(prev_data),
            key=lambda s: yesterday_data.get(s, 0),
            reverse=True,
        )

        for svc in all_svcs:
            cost  = yesterday_data.get(svc, 0)
            prev  = prev_data.get(svc, 0)
            if cost < 1.0 and prev < 1.0:
                continue
            delta     = cost - prev
            svc_arrow = "▲" if delta > 0 else "▼"
            pct       = f"{(delta / prev * 100):+.1f}%" if prev else "NEW"
            chg       = f"{svc_arrow} {delta:+,.2f} ({pct})" if abs(delta) >= 0.01 else "—"
            name  = svc[:col_svc] if len(svc) > col_svc else svc
            lines.append(
                f"  {name:<{col_svc}}  ${prev:>{col_prev-1},.2f}  ${cost:>{col_curr-1},.2f}  {chg:>{col_chg}}"
            )

        lines.append("")
        lines.append("━" * W)
        lines.append(f"  Generated by DevOps  |  Account: {label}")
        lines.append("━" * W)

        return "\n".join(lines)

    def weekly(self, account: str, history: list, display_name=None) -> str:
        account = display_name or account
        recent = history[-7:]
        if not recent:
            return f"📊 Weekly Summary — {account}\n\nNo data yet."

        totals    = [sum(d["services"].values()) for d in recent]
        avg_daily = statistics.mean(totals)
        projected = avg_daily * 30
        week_total = sum(totals)

        lines = []
        lines.append("━" * W)
        lines.append(f"  📊 AWS WEEKLY COST SUMMARY — {account}")
        lines.append("━" * W)
        lines.append("")
        lines.append(f"  Period         : {recent[0]['date']} → {recent[-1]['date']}")
        lines.append(f"  7-day total    : ${week_total:>10,.2f}")
        lines.append(f"  Daily average  : ${avg_daily:>10,.2f}")
        lines.append(f"  30-day proj.   : ${projected:>10,.2f}")
        lines.append("")

        # ── Day-by-day bar chart ──────────────────────────────────────────────
        lines.append("━" * W)
        lines.append("  📅 DAY-BY-DAY")
        lines.append("━" * W)
        lines.append("")

        max_total = max(totals)
        lines.append(f"  {'Date':<14}  {'Day':<4}  {'Cost':>10}  {'':>22}")
        lines.append(f"  {'─'*14}  {'─'*4}  {'─'*10}  {'─'*22}")
        for d, total in zip(recent, totals):
            bar     = _bar(total, max_total, 20)
            weekday = _weekday(d["date"])
            lines.append(f"  {d['date']:<14}  {weekday:<4}  ${total:>9,.2f}  {bar}")
        lines.append("")

        # ── Trend ─────────────────────────────────────────────────────────────
        if len(totals) >= 4:
            mid      = len(totals) // 2
            first_h  = statistics.mean(totals[:mid])
            second_h = statistics.mean(totals[mid:])
            trend    = second_h - first_h
            t_arrow  = "▲" if trend > 0 else "▼"
            lines.append(f"  Week trend: {t_arrow} {trend:+,.2f}/day  "
                         f"(first half avg ${first_h:,.2f}  →  second half ${second_h:,.2f})")
            lines.append("")

        # ── Top services ──────────────────────────────────────────────────────
        lines.append("━" * W)
        lines.append("  🏆 TOP SERVICES  (7-day total)")
        lines.append("━" * W)
        lines.append("")

        svc_totals: dict = {}
        for d in recent:
            for svc, cost in d["services"].items():
                svc_totals[svc] = svc_totals.get(svc, 0) + cost

        max_svc = max(svc_totals.values()) if svc_totals else 1
        lines.append(f"  {'Service':<36}  {'7-day $':>10}  {'':>18}")
        lines.append(f"  {'─'*36}  {'─'*10}  {'─'*18}")
        for svc, total in sorted(svc_totals.items(), key=lambda x: -x[1])[:10]:
            if total < 1:
                continue
            bar  = _bar(total, max_svc, 16)
            name = svc[:36]
            lines.append(f"  {name:<36}  ${total:>9,.2f}  {bar}")
        lines.append("")

        # ── Weekday vs weekend ────────────────────────────────────────────────
        weekend = [totals[i] for i, d in enumerate(recent)
                   if datetime.strptime(d["date"], "%Y-%m-%d").weekday() >= 5]
        weekday = [totals[i] for i, d in enumerate(recent)
                   if datetime.strptime(d["date"], "%Y-%m-%d").weekday() < 5]

        if weekend and weekday:
            diff = statistics.mean(weekday) - statistics.mean(weekend)
            lines.append("━" * W)
            lines.append("  🗓 WEEKDAY vs WEEKEND")
            lines.append("━" * W)
            lines.append("")
            lines.append(f"  Avg weekday  : ${statistics.mean(weekday):>10,.2f}")
            lines.append(f"  Avg weekend  : ${statistics.mean(weekend):>10,.2f}")
            lines.append(f"  Difference   : ${diff:>+10,.2f}  per day")
            lines.append("")

        lines.append("━" * W)
        lines.append(f"  Generated by DevOps  |  Account: {account}")
        lines.append("━" * W)

        return "\n".join(lines)
