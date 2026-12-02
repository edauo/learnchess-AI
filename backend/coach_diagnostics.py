import json
import logging
from contextvars import ContextVar


logger = logging.getLogger("uvicorn.error").getChild("coach")
request_id = ContextVar("coach_request_id", default=None)


def event(name, **fields):
    # Callers pass only diagnostic codes, counters and booleans. Never log prompts,
    # response text, URLs, exception messages, headers or configuration secrets.
    logger.info("%s", json.dumps({
        "event": name, "request_id": request_id.get(), **fields,
    }, ensure_ascii=False, separators=(",", ":")))
