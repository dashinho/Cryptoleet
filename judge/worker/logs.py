"""One JSON object per line, in the shape Logstash and the Kibana dashboard read
(infra/elk/logstash/pipeline/logstash.conf). The backend has the same in core/logs.py; the judge
shares no code with it."""
import json
import logging
import os
import socket
import sys
import traceback

LEVELS = {logging.DEBUG: 20, logging.INFO: 30, logging.WARNING: 40, logging.ERROR: 50, logging.CRITICAL: 60}


class JsonLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {"level": LEVELS.get(record.levelno, 30), "time": int(record.created * 1000), "pid": os.getpid(), "hostname": socket.gethostname()}
        line |= getattr(record, "fields", {})
        if record.exc_info and (err := record.exc_info[1]):
            line["err"] = {"type": type(err).__name__, "message": str(err), "stack": "".join(traceback.format_exception(err))}
        return json.dumps(line | {"msg": record.getMessage()}, separators=(",", ":"), default=str)


def start(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLines())
    logging.basicConfig(level=level, handlers=[handler])
