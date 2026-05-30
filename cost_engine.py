import logging
from datetime import datetime, timedelta

import boto3
import pytz

log = logging.getLogger(__name__)
IST = pytz.timezone("Asia/Kolkata")


class CostEngine:
    def __init__(self, role_arn: str = None):
        if role_arn:
            sts   = boto3.client("sts")
            creds = sts.assume_role(RoleArn=role_arn, RoleSessionName="CostBotSession")["Credentials"]
            session = boto3.Session(
                aws_access_key_id=creds["AccessKeyId"],
                aws_secret_access_key=creds["SecretAccessKey"],
                aws_session_token=creds["SessionToken"],
            )
        else:
            session = boto3.Session()
        self._ce = session.client("ce", region_name="us-east-1")

    def _date(self, days_ago: int) -> str:
        return (datetime.now(IST).date() - timedelta(days=days_ago)).strftime("%Y-%m-%d")

    def _paginate(self, **kwargs) -> list:
        results = []
        token   = None
        while True:
            if token:
                kwargs["NextPageToken"] = token
            resp   = self._ce.get_cost_and_usage(**kwargs)
            results.extend(resp["ResultsByTime"])
            token = resp.get("NextPageToken")
            if not token:
                break
        return results

    def fetch_by_service(self, days_ago: int):
        start = self._date(days_ago)
        end   = self._date(days_ago - 1)

        rows = self._paginate(
            TimePeriod={"Start": start, "End": end},
            Granularity="DAILY",
            Metrics=["UnblendedCost"],
            GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
        )
        data = {
            g["Keys"][0]: round(float(g["Metrics"]["UnblendedCost"]["Amount"]), 4)
            for r in rows
            for g in r["Groups"]
            if float(g["Metrics"]["UnblendedCost"]["Amount"]) > 0
        }
        log.debug(f"Fetched {len(data)} services for {start}")
        return data, start

    def fetch_service_breakdown(self, service: str, days_ago: int) -> dict:
        start = self._date(days_ago)
        end   = self._date(days_ago - 1)

        rows = self._paginate(
            TimePeriod={"Start": start, "End": end},
            Granularity="DAILY",
            Metrics=["UnblendedCost"],
            Filter={"Dimensions": {"Key": "SERVICE", "Values": [service]}},
            GroupBy=[
                {"Type": "DIMENSION", "Key": "USAGE_TYPE"},
                {"Type": "DIMENSION", "Key": "REGION"},
            ],
        )
        return {
            (g["Keys"][0], g["Keys"][1]): round(float(g["Metrics"]["UnblendedCost"]["Amount"]), 4)
            for r in rows
            for g in r["Groups"]
            if float(g["Metrics"]["UnblendedCost"]["Amount"]) > 0
        }
