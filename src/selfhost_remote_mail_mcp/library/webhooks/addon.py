# SPDX-License-Identifier: AGPL-3.0-only
"""Webhooks: tells a web address of yours when mail arrives or is sent, for automations. By default only the sender,
subject, date and what kind of email it is; the email itself only when the user turns that on."""

import base64
import binascii
import datetime as dt
import hashlib
import hmac
import json
import re
import time
from email.utils import getaddresses, parseaddr

from selfhost_remote_mail_mcp.i18n import N_

SETTINGS = [
    {"key": "URL", "label": N_("Web address to send to"), "required": True, "secret": True,
     "help": N_("Where your server sends a message for each new email, for example an n8n, Zapier or Make webhook address. Use https, or http for an app on your own server.")},
    {"key": "SECRET", "label": N_("Signing secret"), "required": True, "secret": True,
     "help": N_("A long random password that you also give your receiver. It proves each message came from your server. At least 24 characters, or a secret that starts with whsec_.")},
    {"key": "SUBJECT", "half": True, "group": N_("What each message holds"), "label": N_("Include the subject"),
     "help": N_("on or off. Subjects can hold codes and private details. Empty means on.")},
    {"key": "DETAILS", "half": True, "group": N_("What each message holds"), "label": N_("Include the email itself"),
     "help": N_("on or off. on adds the email text, who else got it, attachment names and bounce details. Only for a receiver you trust. Empty means off.")},
    {"key": "SENT", "half": True, "group": N_("What each message holds"), "label": N_("Also for sent mail"),
     "help": N_("on or off. on also sends a message for each email you send. Empty means off.")},
    {"key": "MAILBOXES", "half": True, "group": N_("First address: filters and login"), "label": N_("Only for these mailboxes"),
     "help": N_("Addresses separated by commas. Empty means all.")},
    {"key": "ONLY", "half": True, "group": N_("First address: filters and login"), "label": N_("Only these kinds"),
     "help": N_("Any of message, reply, automatic, bounce, sent, separated by commas. Empty means all.")},
    {"key": "AUTH_HEADER", "group": N_("First address: filters and login"), "label": N_("Authorization header"), "secret": True,
     "help": N_("Only if your receiver asks for one, like a header login in n8n. Sent as the Authorization header.")},
    {"key": "ACTIONS", "group": N_("First address: filters and login"), "label": N_("Let it act on the email"),
     "help": N_("on or off. on lets this receiver answer with what to do with a received email: trash, read or unread. Empty means off.")},
    {"key": "SECOND_URL", "group": N_("Second address"), "label": N_("Second web address"), "secret": True,
     "help": N_("Sends the same messages to a second app, with its own filters below.")},
    {"key": "SECOND_SECRET", "group": N_("Second address"), "label": N_("Second signing secret"), "secret": True,
     "help": N_("Empty means the same secret as the first one.")},
    {"key": "SECOND_MAILBOXES", "half": True, "group": N_("Second address"), "label": N_("Second: only for these mailboxes"),
     "help": N_("Addresses separated by commas. Empty means all.")},
    {"key": "SECOND_ONLY", "half": True, "group": N_("Second address"), "label": N_("Second: only these kinds"),
     "help": N_("Any of message, reply, automatic, bounce, sent, separated by commas. Empty means all.")},
    {"key": "SECOND_ACTIONS", "group": N_("Second address"), "label": N_("Second: let it act on the email"),
     "help": N_("on or off. on lets the second receiver answer with what to do with a received email: trash, read or unread. Empty means off.")},
]
KINDS = ("message", "reply", "automatic", "bounce", "sent")
HEADERS = ("Auto-Submitted", "X-Autoreply", "X-Autorespond", "Precedence", "List-Id", "Content-Type")
PER_RUN = 50
RUN_BUDGET = 60          # seconds per run at most, so a slow receiver never holds up other add-ons
DROP = {404, 410, 413, 422}   # the receiver will never take this one: skip it; anything else is tried again
MAX_WAITING = 500
KEEP_TRYING = 3 * 86400
ACTS = ("read", "unread", "trash")   # what a receiver may ask for, done in this order
ANSWER_BYTES = 4096
TEXT_LIMIT = 20_000      # characters of email text in one message, at most
ROBOT_SENDERS = re.compile(r"^(mailer-daemon|postmaster)@", re.I)
QUOTE_START = re.compile(r"^(on .{1,200} wrote:|-{2,}\s*original message\s*-{2,}|_{10,})\s*$", re.I)


def on(value: str, default: bool) -> bool:
    value = (value or "").strip().lower()
    return default if not value else value not in ("off", "no", "false", "0")


def addresses(value: str) -> list[str]:
    return [a.lower() for _, a in getaddresses([value or ""]) if a][:50]


def kind_of(row: dict) -> str:
    """What kind of incoming email this is, from its headers only (never its text)."""
    ctype = row.get("content-type", "").lower()
    if ("multipart/report" in ctype and "delivery-status" in ctype) or ROBOT_SENDERS.match(parseaddr(row["from"])[1]):
        return "bounce"
    auto = row.get("auto-submitted", "").strip().lower()
    if (auto and auto != "no") or row.get("x-autoreply") or row.get("x-autorespond") or row.get("list-id") \
            or row.get("precedence", "").strip().lower() in ("auto_reply", "bulk", "junk", "list"):
        return "automatic"
    if row.get("in-reply-to", "").strip() or row.get("references", "").strip():
        return "reply"
    return "message"


def new_part(text: str) -> str:
    """The text a reply adds: everything before the quoted earlier email."""
    out = []
    for line in text.splitlines():
        if QUOTE_START.match(line.strip()):
            break
        if not line.lstrip().startswith(">"):
            out.append(line)
    return "\n".join(out).strip()


def bounce_details(msg) -> list[dict]:
    """The recipients a delivery report names, with what happened to each (RFC 3464)."""
    found = []
    for part in msg.walk():
        if part.get_content_type() != "message/delivery-status":
            continue
        blocks = part.get_payload() if isinstance(part.get_payload(), list) else []
        for block in blocks:
            recipient = block.get("Final-Recipient") or block.get("Original-Recipient")
            if not recipient:
                continue
            address = str(recipient).split(";", 1)[-1].strip().strip("<>").lower()
            action = str(block.get("Action", "")).strip().lower()
            status = str(block.get("Status", "")).strip()
            found.append({"address": address[:300], "action": action[:20], "status": status[:20],
                          "hard": action == "failed" and status.startswith("5")})
    return found[:20]


def report_parts(msg) -> str:
    """For a bounce: the delivery report and the returned headers, which an email's readable text leaves out."""
    parts = []
    for part in msg.walk():
        if part.get_content_type() in ("message/delivery-status", "text/rfc822-headers"):
            try:
                parts.append(part.as_string())
            except Exception:
                continue
    return "\n".join(p.strip() for p in parts if p)


def setup(api):
    s = lambda key, default="": api.setting(f"WEBHOOKS_{key}", default)

    def key_bytes(secret: str) -> bytes | None:
        if secret.startswith("whsec_"):
            try:
                raw = base64.b64decode(secret[6:], validate=True)
            except (binascii.Error, ValueError):
                return None
            return raw if len(raw) >= 24 else None
        return secret.encode() if len(secret) >= 24 else None

    def receivers() -> list[dict]:
        """The places to send to: the first one, and the second when it's filled in. 'store' is its queue's name."""
        out = [{"store": "waiting", "url": s("URL").strip(), "key": key_bytes(s("SECRET")),
                "mailboxes": s("MAILBOXES"), "only": s("ONLY"), "auth": s("AUTH_HEADER"),
                "acts": on(s("ACTIONS"), False)}]
        if s("SECOND_URL").strip():
            out.append({"store": "waiting_2", "url": s("SECOND_URL").strip(),
                        "key": key_bytes(s("SECOND_SECRET") or s("SECRET")),
                        "mailboxes": s("SECOND_MAILBOXES"), "only": s("SECOND_ONLY"), "auth": "",
                        "acts": on(s("SECOND_ACTIONS"), False)})
        for r in out:
            r["mailboxes"] = {a.strip().lower() for a in r["mailboxes"].split(",") if a.strip()}
            r["only"] = {k.strip().lower() for k in r["only"].split(",") if k.strip()}
        return out

    def signed(event_id: str, body: bytes, key: bytes, auth: str) -> dict[str, str]:
        """Standard Webhooks headers: a fresh timestamp and signature on every try, the same id."""
        ts = str(int(time.time()))
        mac = hmac.new(key, f"{event_id}.{ts}.".encode() + body, hashlib.sha256).digest()
        headers = {"webhook-id": event_id, "webhook-timestamp": ts,
                   "webhook-signature": "v1," + base64.b64encode(mac).decode(), "Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = auth
        return headers

    def event_of(row: dict, sent: bool, with_subject: bool) -> dict:
        kind = "sent" if sent else kind_of(row)
        event = {"type": "email.sent" if sent else "email.received", "kind": kind, "mailbox": row["account"],
                 "folder": "Sent" if sent else "INBOX", "from": row["from"][:200],
                 "subject": row["subject"][:200] if with_subject else None,
                 "date": row["date"].isoformat() if row["date"] else None,
                 "message_id": row["message-id"][:300] or None}
        return event

    def event_id(event: dict, ref: str) -> str:
        """The same email gives the same id every time, so a receiver can skip repeats."""
        basis = f"{event['mailbox']}|{event['type']}|{event['message_id'] or ref}"
        return "msg_" + hashlib.sha256(basis.encode()).hexdigest()[:24]

    def details(ref: str, event: dict) -> dict:
        """The email itself, read when the message goes out (never kept in the queue). Text is cut at TEXT_LIMIT."""
        try:
            msg = api.message(ref)
        except Exception:
            return {"details": "unavailable"}
        text = api.text_of(msg)
        if event["kind"] == "bounce":
            text = (text + "\n" + report_parts(msg)).strip()
        out = {"to": addresses(str(msg.get("To", ""))), "cc": addresses(str(msg.get("Cc", ""))),
               "reply_to": addresses(str(msg.get("Reply-To", ""))),
               "in_reply_to": str(msg.get("In-Reply-To", "")).strip()[:300] or None,
               "text": text[:TEXT_LIMIT], "text_cut": len(text) > TEXT_LIMIT,
               "attachments": [{"name": str(p.get_filename())[:200], "type": p.get_content_type(),
                                "size": len(p.get_payload(decode=True) or b"")}
                               for p in api.files_of(msg)][:50]}
        if event["kind"] == "reply":
            out["new_text"] = new_part(text)[:TEXT_LIMIT]
        if event["kind"] == "bounce":
            out["bounce"] = bounce_details(msg)
        return out

    def run() -> None:
        now = time.time()
        with api.store() as data:
            if now - data.get("last_run", now) > 86400:   # off for over a day: start fresh, never send a backlog
                data.pop("_new_mail", None)
                data["waiting"], data["waiting_2"] = [], []
            data["last_run"] = now
        rows = [(r, False) for r in api.new_mail("INBOX", HEADERS)]   # always read, so turning it on never sends old mail
        if on(s("SENT"), False):
            rows += [(r, True) for r in api.new_mail("sent", HEADERS)]
        targets = [r for r in receivers() if r["url"] and r["key"] is not None]
        if not targets:
            if rows:
                api.log("not sending: the address or the signing secret (24+ characters, or a valid whsec_) is missing")
                with api.store() as data:
                    data["last_error"] = f"{dt.date.today()}: the address or signing secret isn't set up"
            return
        with_subject = on(s("SUBJECT"), True)
        with api.store() as data:
            for target in targets:
                queue = data.get(target["store"], [])
                waiting = [w for w in queue if now - w["first"] < KEEP_TRYING]
                if len(waiting) < len(queue):
                    api.log(f"{len(queue) - len(waiting)} webhook message(s) given up after 3 days")
                for row, sent in rows:
                    if target["mailboxes"] and row["account"].lower() not in target["mailboxes"]:
                        continue
                    event = event_of(row, sent, with_subject)
                    if target["only"] and event["kind"] not in target["only"]:
                        continue
                    waiting.append({"id": event_id(event, row["id"]), "event": event, "ref": row["id"], "first": now})
                if len(waiting) > MAX_WAITING:
                    api.log(f"{len(waiting) - MAX_WAITING} webhook message(s) dropped: more than {MAX_WAITING} waiting")
                data[target["store"]] = waiting[-MAX_WAITING:]
        started = time.monotonic()
        with_details = on(s("DETAILS"), False)
        cache: dict[str, dict] = {}
        for target in targets:   # one receiver being down never holds up the other
            deliver(target, started, with_details, cache)
        do_actions(now)

    def deliver(target: dict, started: float, with_details: bool, cache: dict) -> bool:
        """Sends this receiver's waiting messages, oldest first. False when it stopped early (down, busy, time up)."""
        for _ in range(PER_RUN):
            if time.monotonic() - started > RUN_BUDGET:
                return False
            with api.store() as data:
                if not data.get(target["store"]):
                    return True
                item = data[target["store"]][0]
            event = dict(item["event"])
            if with_details and item.get("ref"):
                if item["ref"] not in cache:
                    cache[item["ref"]] = details(item["ref"], event)
                event.update(cache[item["ref"]])
            body = json.dumps(event, ensure_ascii=False, separators=(",", ":")).encode()
            try:
                status, _h, _b = api.http("POST", target["url"], data=body,
                                          headers=signed(item["id"], body, target["key"], target["auth"]),
                                          timeout=15, max_bytes=ANSWER_BYTES)
            except api.ToolError:   # unreachable: try again next run, and don't hold up other add-ons' jobs
                note(f"couldn't reach {host(target['url'])}", "webhook not delivered: receiver unreachable")
                return False
            except Exception as exc:
                note(f"couldn't send ({type(exc).__name__})", f"webhook not delivered: {type(exc).__name__}")
                return False
            wanted = asked(_b) if target["acts"] and 200 <= status < 300 and item["event"]["type"] == "email.received" else []
            with api.store() as data:
                if wanted and item["event"].get("message_id") and item.get("ref"):
                    entry = data.setdefault("acts", {}).setdefault(
                        item["ref"], {"want": [], "message_id": item["event"]["message_id"], "first": time.time()})
                    entry["want"] = [a for a in ACTS if a in entry["want"] or a in wanted]
                queue = data.get(target["store"], [])
                if 200 <= status < 300 or status in DROP:
                    if queue and queue[0]["id"] == item["id"]:
                        queue.pop(0)
                        if 200 <= status < 300:
                            data["sent"] = data.get("sent", 0) + 1
                    if not 200 <= status < 300:
                        data["last_error"] = f"{dt.date.today()}: {host(target['url'])} refused with {status}, skipped"
                        api.log(f"webhook refused with {status}; skipped")
                else:
                    data["last_error"] = f"{dt.date.today()}: {host(target['url'])} answered {status}, will retry"
                    api.log(f"webhook answered {status}; will retry")
                    return False
        return True

    def asked(answer: bytes) -> list[str]:
        """What a receiver asked to be done with the email, from a JSON answer like {"actions": ["trash"]}.
        Anything else (no JSON, other words, a cut-off answer) asks for nothing."""
        try:
            wanted = json.loads(answer.decode("utf-8")).get("actions")
        except (ValueError, UnicodeDecodeError, AttributeError):
            return []
        return [a for a in ACTS if isinstance(wanted, list) and a in wanted]

    def do_actions(now: float) -> None:
        """Does what receivers asked, once no receiver is still waiting for that email (its text is read when
        it goes out), so trashing it never takes it away from the other one."""
        with api.store() as data:
            acts = data.get("acts", {})
            busy = {w.get("ref") for r in ("waiting", "waiting_2") for w in data.get(r, [])}
            ready = {ref: e for ref, e in acts.items() if ref not in busy}
            data["acts"] = {ref: e for ref, e in acts.items() if ref in busy and now - e["first"] < KEEP_TRYING}
        for ref, entry in ready.items():
            for what in entry["want"]:
                if what == "read" and "unread" in entry["want"]:
                    continue   # asked for both: unread wins, it keeps the email in sight
                try:
                    if not api.act(ref, what, entry["message_id"]):
                        break   # gone or moved since: nothing to do
                except Exception as exc:   # a read-only mailbox, a mailbox that can't be reached
                    note(f"couldn't {what} an email ({type(exc).__name__})", f"webhook action {what} not done: {type(exc).__name__}")
                    break

    def note(error: str, log: str) -> None:
        with api.store() as data:
            data["last_error"] = f"{dt.date.today()}: {error}"
        api.log(log)

    def host(url: str) -> str:
        from urllib.parse import urlparse
        try:
            return urlparse(url).hostname or "?"
        except ValueError:
            return "?"

    api.every(5, run)

    def test() -> str:
        found = receivers()
        if not found[0]["url"]:
            raise api.ToolError("Add the web address first.")
        answers = []
        for target in found:
            if target["key"] is None:
                raise api.ToolError("The signing secret must be 24+ characters, or a valid whsec_ secret.")
            body = json.dumps({"type": "test", "message": "A test from your mail server."}).encode()
            event_id = "msg_test_" + hashlib.sha256(str(time.time_ns()).encode()).hexdigest()[:12]
            status, _h, _b = api.http("POST", target["url"], data=body,
                                      headers=signed(event_id, body, target["key"], target["auth"]),
                                      timeout=15, max_bytes=1024)
            if not 200 <= status < 300:
                raise api.ToolError(f"{host(target['url'])} answered {status}, so it didn't accept the test message.")
            answers.append(f"{host(target['url'])} ({status})")
        return "Connected: " + ", ".join(answers) + " accepted a test message."

    api.on_test(test)

    @api.tool(api.READ)
    def webhooks() -> str:
        """Whether mail webhooks are on and working: where they go (the hosts only), how many were delivered,
        how many are waiting and the last problem. The user changes them on the setup page; you can't."""
        found = [r for r in receivers() if r["url"] and r["key"] is not None]
        with api.store() as data:
            sent, error = data.get("sent", 0), data.get("last_error", "")
            waiting = sum(len(data.get(r["store"], [])) for r in found)
        link = api.setup_link()
        if not found:
            return "Webhooks aren't set up yet." + (f" Set up: {link}" if link else "")
        hosts = " and ".join(host(r["url"]) for r in found)
        return (f"Webhooks to {hosts}: {sent} delivered, {waiting} waiting." + (f" Last problem: {error}." if error else "")
                + (f" Change it: {link}" if link else ""))
