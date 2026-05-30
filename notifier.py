import logging
import boto3

log = logging.getLogger(__name__)


class Notifier:
    def __init__(self, config: dict, account_cfg: dict = None):
        tg = config.get("telegram", {})
        em = config.get("email", {})

        self._tg_enabled = tg.get("enabled", False)
        self._email_on   = em.get("enabled", False)
        self._sender     = em.get("sender", "")
        self._recipients = em.get("recipients", [])

        if self._email_on:
            self._ses = boto3.client("ses", region_name=em.get("ses_region", "us-east-1"))

    def send(self, message: str, subject: str = "AWS Cost Report"):
        if self._email_on:
            self._ses_send(subject, message)

    def send_error(self, account: str, job: str, error: str):
        self.send(
            message=f"ERROR [{account}] {job} failed:\n\n{error}",
            subject=f"ERROR [{account}] {job} failed",
        )

    def _ses_send(self, subject: str, body: str):
        if not self._sender or not self._recipients:
            log.warning("Email sender or recipients not configured — skipping")
            return
        try:
            self._ses.send_email(
                Source=self._sender,
                Destination={"ToAddresses": self._recipients},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body":    {"Text": {"Data": body, "Charset": "UTF-8"}},
                },
            )
            log.info(f"Email sent via SES → {self._recipients}")
        except Exception as e:
            log.error(f"SES send failed: {e}")
