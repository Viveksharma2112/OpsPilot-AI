import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            "incident_id": getattr(record, "incident_id", None),
            "agent": getattr(record, "agent", None),
            "agent_status": getattr(record, "agent_status", None),
            "attempt": getattr(record, "attempt", None),
            "plan_version": getattr(record, "plan_version", None),
        })


def configure_logging():
    logger = logging.getLogger("opspilot")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
