"""Optional NVIDIA intent routing with a local fallback for every provider failure."""
import http.client
import json
import logging
import os
import re
import threading
import time
from pathlib import Path

from .assistant_scope import CUES

MODEL = "nvidia/nemotron-3.5-lightning:free"
LOG = logging.getLogger("ev")
SYSTEM = """Classify a Vietnamese EV trip question using only generic cues in the input.
Return exactly one allowed label, or other when no label is clear.
energy = battery at arrival, charge level or remaining range.
charge = charging duration or waiting for a charger.
route = next stop, detour after a charger issue, or time to destination.
amenity = an activity during charging, walking time, or time to return.
weather = how weather affects the trip.
When battery at arrival is explicit, prefer energy over weather or route.
When an activity is explicit, prefer amenity over charge.
Only return the label, with no punctuation, explanation, tool calls or other text."""


def load_openrouter(path: Path):
    settings = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        lines = []
    for line in lines:
        name, separator, value = line.partition("=")
        if separator and name.strip() in ("OPENROUTER_API_KEY", "OPENROUTER_MODEL"):
            settings[name.strip()] = value.strip().strip("'\"")
    key = os.environ.get("OPENROUTER_API_KEY", settings.get("OPENROUTER_API_KEY", ""))
    model = os.environ.get("OPENROUTER_MODEL", settings.get("OPENROUTER_MODEL", MODEL))
    if not re.fullmatch(r"sk-or-v1-[0-9a-f]{64}", key) or model != MODEL:
        return None
    return OpenRouter(key)


class OpenRouter:
    def __init__(self, key):
        self._key = key
        self._lock = threading.Lock()
        self._retry_after = 0.0

    def __call__(self, cues, candidates):
        if not cues or any(cue not in CUES for cue in cues):
            return None
        allowed = tuple(dict.fromkeys(CUES[cue][0] for cue in cues))
        if candidates != allowed or not self._lock.acquire(blocking=False):
            return None
        try:
            if time.monotonic() < self._retry_after:
                return None
            return self._request(cues, allowed)
        finally:
            self._lock.release()

    def _request(self, cues, allowed):
        request = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps({"cues": cues, "allowed": allowed})},
            ],
            "max_tokens": 48,
            "temperature": 0,
            "reasoning": {"effort": "none"},
            "provider": {
                "only": ["nvidia"],
                "allow_fallbacks": False,
                "max_price": {"prompt": 0, "completion": 0},
            },
        }
        connection = http.client.HTTPSConnection("openrouter.ai", timeout=3.5)
        try:
            connection.request("POST", "/api/v1/chat/completions", json.dumps(request), {
                "Authorization": "Bearer " + self._key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            })
            response = connection.getresponse()
            if response.status != 200:
                self._retry_after = time.monotonic() + (60 if response.status in (401, 403, 429) else 15)
                LOG.info("action=openrouter_fallback status=%d", response.status)
                return None
            raw = response.read(16385)
            if len(raw) > 16384:
                raise ValueError("intent response too large")
            result = json.loads(raw)
            choice = result["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError("incomplete intent")
            label = choice["message"]["content"].strip()
            if label not in (*allowed, "other"):
                raise ValueError("unexpected intent")
        except (OSError, http.client.HTTPException, ValueError, AttributeError, IndexError, KeyError,
                TypeError, RecursionError):
            self._retry_after = time.monotonic() + 15
            LOG.info("action=openrouter_fallback status=unavailable_or_invalid")
            return None
        finally:
            connection.close()
        LOG.info("action=openrouter_classified status=ok")
        return label
