import json
import logging


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "timestamp": record.created,
                "level": record.levelname,
                "logger": record.name,
                "status": getattr(record, "status", None),
                "ms": getattr(record, "ms", None),
                "event": "response" if record.name == "http" else "log",
            }
        )
