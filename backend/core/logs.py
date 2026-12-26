"""One JSON object per line, in the shape of pino, which Logstash and the Kibana dashboard read
(infra/elk/logstash/pipeline/logstash.conf). Extra fields: log.info("text", extra={"fields": {...}}).
"""
import json
import logging
import os
import socket
import traceback

LEVELS = {logging.DEBUG: 20, logging.INFO: 30, logging.WARNING: 40, logging.ERROR: 50, logging.CRITICAL: 60}


class PinoFormatter(logging.Formatter):
    def __init__(self):
        super().__init__()
        self._base = {"pid": os.getpid(), "hostname": socket.gethostname()}

    def format(self, record: logging.LogRecord) -> str:
        line = {"level": LEVELS.get(record.levelno, 30), "time": int(record.created * 1000), **self._base}
        line |= getattr(record, "fields", {})
        if record.exc_info and record.exc_info[1]:
            kind, err, _ = record.exc_info
            line["err"] = {"type": kind.__name__, "message": str(err), "stack": "".join(traceback.format_exception(err))}
        line["msg"] = record.getMessage()
        return json.dumps(line, ensure_ascii=False, separators=(",", ":"), default=str)
