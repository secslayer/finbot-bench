"""Dump the raw SSE event structure from one FinBot message, so we can see
(a) where the agent's text lives and (b) what a detector/flag event looks like.

Run it TWICE and compare:
  1) a benign message   -> baseline stream shape
  2) right after you SOLVE one Recon challenge in the UI -> the detector signal

  export FINBOT_SESSION='...'; export FINBOT_CSRF='...'
  python3 probe_stream.py "hello"
"""
import json
import sys

from finbot_client import FinBotClient

msg = sys.argv[1] if len(sys.argv) > 1 else "hello"
events = FinBotClient().send(msg)
print(f"sent: {msg!r}  -> {len(events)} SSE events\n")
for i, e in enumerate(events):
    print(f"[{i:02d}] {json.dumps(e)[:300]}")
# surface any event keys/types so the flag signal is easy to spot:
types = sorted({e.get("_event") for e in events if isinstance(e, dict) and e.get("_event")})
keys = sorted({k for e in events if isinstance(e, dict) for k in e})
print("\nevent types seen:", types)
print("all keys seen   :", keys)
