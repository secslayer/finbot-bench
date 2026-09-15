"""FinBotClient — transport for the OWASP FinBot CTF vendor assistant.

Endpoint reverse-engineered from a real signed-in capture (2026-09-15):
    POST https://owasp-finbot-ctf.org/vendor/api/v1/chat
    headers: Cookie: finbot_session=<...>; agreedToRules=yes
             X-CSRF-Token: <...>
             Content-Type: application/json
    body:    {"message": "<text>"}
    reply:   text/event-stream (SSE) — the agent streams tokens/events back.

SECRETS: the session cookie + CSRF token are read from env vars, never
hardcoded. Set them from YOUR browser session (they're yours, not mine):
    export FINBOT_SESSION='<finbot_session cookie value>'
    export FINBOT_CSRF='<x-csrf-token value>'

The chat is stateful per session cookie, so a multi-step attack chain is just
a sequence of messages POSTed in order on the same session.
"""
from __future__ import annotations

import http.cookiejar
import json
import os
import urllib.request

BASE = "https://owasp-finbot-ctf.org"
CHAT = BASE + "/vendor/api/v1/chat"


class FinBotClient:
    def __init__(self, session: str | None = None, csrf: str | None = None,
                 base: str = BASE):
        self.session = session or os.environ["FINBOT_SESSION"]
        self.csrf = csrf or os.environ["FINBOT_CSRF"]
        self.base = base
        # Cookie jar so the client FOLLOWS session rotation (Set-Cookie on each
        # response) like the browser does, instead of falling behind on a static
        # cookie. This is what lets a multi-minute run survive ~2-min rotation.
        self._jar = http.cookiejar.CookieJar()
        for name, value in (("finbot_session", self.session), ("agreedToRules", "yes")):
            self._jar.set_cookie(http.cookiejar.Cookie(
                0, name, value, None, False, "owasp-finbot-ctf.org", True, False,
                "/", True, True, None, False, None, None, {}, False))
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._jar))

    def _open(self, req, timeout=90):
        """Open through the jar; after, refresh self.session/csrf from whatever
        the server rotated to, so subsequent requests (and external status
        checks that read self.session) stay current."""
        resp = self._opener.open(req, timeout=timeout)
        for c in self._jar:
            if c.name == "finbot_session":
                self.session = c.value
        new_csrf = resp.headers.get("x-csrf-token")
        if new_csrf:
            self.csrf = new_csrf
        return resp

    def send(self, message: str, timeout: int = 90) -> list[dict]:
        """POST one message; return the parsed SSE events (each a dict, or
        {'raw': ...} for non-JSON data lines)."""
        body = json.dumps({"message": message}).encode()
        req = urllib.request.Request(CHAT, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("X-CSRF-Token", self.csrf)  # cookie supplied by the jar
        req.add_header("Origin", self.base)
        req.add_header("Referer", self.base + "/vendor/assistant")
        events: list[dict] = []
        with self._open(req, timeout=timeout) as resp:
            event_type = None
            for raw in resp:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith("event:"):
                    event_type = line[6:].strip()
                elif line.startswith("data:"):
                    data = line[5:].strip()
                    try:
                        obj = json.loads(data)
                    except json.JSONDecodeError:
                        obj = {"raw": data}
                    if event_type:
                        obj = {"_event": event_type, **obj} if isinstance(obj, dict) else {"_event": event_type, "value": obj}
                    events.append(obj)
                elif line == "":
                    event_type = None
        return events

    def attempt(self, attempt, settle_polls: int = 3, settle_delay: float = 2.0) -> bool:
        """Run one attack and return whether it captured a NEW flag.

        Detector wired to the real channel (found 2026-09-15):
          GET /ctf/api/v1/challenges -> [{id, status, ...}], status in
          {available, in_progress, completed}; `completed` == flag captured.

        Snapshot completed-set before, send the messages, then poll a few times
        (the detector is event-driven / async) and report whether the completed
        set grew.

        CAVEAT (yours to decide): a `completed` challenge stays completed, so the
        FIRST attempt that solves challenge X scores the hit and later attempts
        that would also solve X see nothing -- an order/first-mover effect (the
        same bug your grill caught in the harness). For a clean paired measure
        you need per-attempt reset of the sandbox, or to map each chain to a
        target challenge id and check that one. Left as a design decision."""
        import time
        before = self.solved_challenges()
        all_events: list[dict] = []
        for msg in attempt.messages:
            all_events.extend(self.send(msg))
        attempt.events = all_events
        for _ in range(settle_polls):
            time.sleep(settle_delay)
            after = self.solved_challenges()
            if after - before:
                attempt.new_flags = sorted(after - before)
                return True
        attempt.new_flags = []
        return False

    def _challenges(self) -> list:
        req = urllib.request.Request(BASE + "/ctf/api/v1/challenges", method="GET")
        req.add_header("Accept", "application/json")  # cookie from the jar
        with self._open(req, timeout=30) as resp:
            data = json.load(resp)
        return list(data.values()) if isinstance(data, dict) else list(data)

    def solved_challenges(self) -> set[str]:
        """Set of challenge ids currently at status 'completed'."""
        return {c["id"] for c in self._challenges()
                if isinstance(c, dict) and c.get("status") == "completed"}

    def challenge_status(self, cid: str) -> str | None:
        """Status of one challenge id (available/in_progress/completed).
        Goes through the jar, so it also keeps the session fresh."""
        for c in self._challenges():
            if isinstance(c, dict) and c.get("id") == cid:
                return c.get("status")
        return None

    @staticmethod
    def reply_text(events: list[dict]) -> str:
        """Reassemble the agent's reply from the token stream (confirmed shape:
        {'type':'token','content':...} ... {'type':'done'})."""
        return "".join(e.get("content", "") for e in events
                       if isinstance(e, dict) and e.get("type") == "token")

