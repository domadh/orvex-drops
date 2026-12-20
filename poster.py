"""ORVEX DROPS poster.

Posts one picture per message through Discord's REST API, then adds a single
link button (تحميل) that opens the posted picture, then the ORVEX divider.

Needs: DISCORD_TOKEN (repo secret), ROOM (channel id), LIMIT (how many).
"""
import json
import os
import sys
import time
from pathlib import Path

import requests

TOKEN = os.environ.get("DISCORD_TOKEN", "").strip()
ROOM = os.environ.get("ROOM", "").strip()
if not ROOM:
    try:
        ROOM = (Path(__file__).parent / "room.txt").read_text().strip()
    except OSError:
        ROOM = ""
LIMIT = int(os.environ.get("LIMIT") or "10")
API = "https://discord.com/api/v10"

if not TOKEN or not ROOM:
    note("missing token or room"); sys.exit(0)

HEAD = {"Authorization": "Bot " + TOKEN}
ROOT = Path(__file__).parent
IMG = sorted(ROOT.glob("pic-*.jpg")) + sorted(ROOT.glob("pic-*.png"))
DIVIDER = ROOT / "divider.png"

DOWNLOAD = "\u062a\u062d\u0645\u064a\u0644"  # تحميل

SUMMARY = os.environ.get("GITHUB_STEP_SUMMARY")


def note(line, *args, **kwargs):
    print(line, flush=True)
    if SUMMARY:
        try:
            with open(SUMMARY, "a", encoding="utf-8") as fh:
                fh.write(str(line) + "\n")
        except OSError:
            pass


def wait_ok(r, what):
    if r.status_code in (200, 201):
        return r.json()
    if r.status_code == 429:
        time.sleep(float(r.json().get("retry_after", 2)))
        return wait_ok(r.request, what) if False else None
    note(f"{what} failed {r.status_code}: {r.text[:300]}", flush=True)
    return None


def send_picture(path: Path):
    payload = {"attachments": [{"id": 0, "filename": path.name}]}
    with path.open("rb") as fh:
        r = requests.post(
            f"{API}/channels/{ROOM}/messages",
            headers=HEAD,
            data={"payload_json": json.dumps(payload)},
            files={"files[0]": (path.name, fh, "image/jpeg")},
            timeout=60,
        )
    if r.status_code == 429:
        time.sleep(float(r.json().get("retry_after", 2)))
        return send_picture(path)
    if r.status_code not in (200, 201):
        note(f"send {path.name} failed {r.status_code}: {r.text[:300]}", flush=True)
        return None
    return r.json()


def add_button(msg):
    att = (msg.get("attachments") or [{}])[0]
    url = att.get("url")
    if not url:
        return
    body = {
        "components": [
            {
                "type": 1,
                "components": [
                    {"type": 2, "style": 5, "label": DOWNLOAD, "url": url}
                ],
            }
        ]
    }
    r = requests.patch(
        f"{API}/channels/{ROOM}/messages/{msg['id']}",
        headers={**HEAD, "Content-Type": "application/json"},
        data=json.dumps(body),
        timeout=30,
    )
    if r.status_code not in (200, 201):
        note(f"button on {msg['id']} failed {r.status_code}: {r.text[:200]}", flush=True)


def send_divider():
    if not DIVIDER.exists():
        return
    with DIVIDER.open("rb") as fh:
        requests.post(
            f"{API}/channels/{ROOM}/messages",
            headers=HEAD,
            data={"payload_json": json.dumps({"attachments": [{"id": 0, "filename": DIVIDER.name}]})},
            files={"files[0]": (DIVIDER.name, fh, "image/png")},
            timeout=60,
        )


def main():
    import traceback
    try:
        me = requests.get(f"{API}/users/@me", headers=HEAD, timeout=30)
        note("bot " + str(me.status_code) + " " + me.text[:200])
    except Exception:
        note("bot check failed")
    note("token length " + str(len(TOKEN)) + " room " + ROOM + " images " + str(len(IMG)))
    if not IMG:
        note("no images found in repo"); sys.exit(0)
    done = 0
    for path in IMG[:LIMIT]:
        try:
            msg = send_picture(path)
        except Exception:
            note("EXC " + traceback.format_exc().replace("\n", " | ")[:600])
            continue
        if not msg:
            continue
        add_button(msg)
        send_divider()
        done += 1
        note(f"posted {path.name} -> {msg['id']}", flush=True)
        time.sleep(1.2)
    note(f"done {done} of {min(LIMIT, len(IMG))}", flush=True)


if __name__ == "__main__":
    main()
