# AWS Cost Sentinel

**Multi-account AWS cost monitoring with intelligent anomaly detection and automated daily/weekly reports.**

Deployed in production across multiple AWS accounts. Detects cost spikes using Z-score statistics and day-over-day analysis, then delivers structured reports via AWS SES email — before surprises hit your bill.

---

## Features

- **Multi-account support** — monitors multiple AWS accounts via cross-account IAM roles
- **Anomaly detection** — Z-score baseline (14-day rolling window), day-over-day % spike, absolute dollar spike, and new-service detection
- **Daily reports** — per-service cost breakdown with anomaly highlights and severity levels (WARNING / CRITICAL)
- **Weekly summaries** — week-over-week trend across all accounts
- **Email delivery** — via AWS SES (Telegram support pluggable)
- **Dockerized** — runs as a scheduled container via cron or ECS

---

## Architecture

```
main.py
  ├── CostEngine       → pulls data from AWS Cost Explorer
  ├── SnapshotManager  → stores daily cost history as JSON
  ├── AnomalyEngine    → detects spikes using Z-score + heuristics
  ├── ReportEngine     → formats daily/weekly reports
  └── Notifier         → delivers via SES email
```

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/Raman-Singh-DevOps/aws-cost-sentinel.git
cd aws-cost-sentinel
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# edit .env with your settings
```

Edit `config.yaml`:
- Add your AWS account names and cross-account role ARNs
- Set your SES sender/recipient emails
- Adjust anomaly thresholds as needed

### 3. Set up cross-account IAM roles

In each monitored account, create a role with this trust policy (trusting your main account):

```json
{
  "Effect": "Allow",
  "Principal": { "AWS": "arn:aws:iam::YOUR_MAIN_ACCOUNT_ID:root" },
  "Action": "sts:AssumeRole"
}
```

Attach the `AWSCostExplorerReadOnlyAccess` managed policy.

### 4. Run

```bash
# Daily report
python main.py daily

# Weekly summary
python main.py weekly
```

### 5. Docker

```bash
docker-compose up -d
```

---

## Anomaly Detection Logic

| Signal | Trigger |
|---|---|
| Z-score deviation | Cost is 2+ standard deviations from 14-day mean |
| Day-over-day spike | Service grew >30% vs previous day |
| Absolute spike | Service grew >$10 vs previous day |
| New service | Service not seen in billing history |

Anomalies are classified as **WARNING** or **CRITICAL** and sorted by impact.

---

## Configuration Reference

```yaml
anomaly:
  rolling_window_days: 14       # days of history for baseline
  z_score_threshold: 2.0        # standard deviations to flag
  min_cost_threshold: 1.0       # ignore services below $1/day
  min_impact_percent: 5.0       # must account for ≥5% of total change
  day_over_day_pct_threshold: 30.0
  absolute_spike_threshold: 10.0
```

---

## Requirements

- Python 3.8+
- AWS account with Cost Explorer enabled
- SES verified sender email
- IAM permissions: `ce:GetCostAndUsage`, `sts:AssumeRole`, `ses:SendEmail`

---

## Author

**Raman Singh** — AWS Cloud & DevOps Engineer  
[GitHub](https://github.com/Raman-Singh-DevOps)
