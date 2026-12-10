# SPDX-License-Identifier: AGPL-3.0-only
"""Batch 3 library add-ons: caldav (a fake calendar server) and webhooks (a fake receiver)."""
import base64
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import time
from email.utils import formatdate
from pathlib import Path

import pytest

from conftest import FakeIMAP
from selfhost_remote_mail_mcp import server

pytest.importorskip("caldav")
icalendar = pytest.importorskip("icalendar")


@pytest.fixture(scope="module", autouse=True)
def loaded():
    for name in ("caldav", "webhooks"):
        if name not in server.LOADED_ADDONS:
            server.load_addons(name, Path("/nonexistent"))
    yield


def tool(name, **args):
    return server.mcp._tool_manager.get_tool(name).fn(**args)


# ---------------------------------------------------------------- caldav

class FakeEvent:
    def __init__(self, **fields):
        self.icalendar_component = icalendar.Event()
        fields.setdefault("uid", f"uid-{fields['summary'].split()[0].lower()}")
        for k, v in fields.items():
            self.icalendar_component.add(k, v)
        self.saved = self.deleted = False

    def get_icalendar_instance(self):
        cal = icalendar.Calendar()
        cal.add_component(self.icalendar_component)
        return icalendar.Calendar.from_ical(cal.to_ical())

    @contextlib.contextmanager
    def edit_icalendar_component(self):
        yield self.icalendar_component

    def save(self):
        self.saved = True

    def delete(self):
        self.deleted = True
        self.calendar.items.remove(self)


class FakeCalendar:
    def __init__(self, name, items):
        self.name, self.items, self.added = name, items, []
        for e in items:
            e.calendar = self

    def get_display_name(self):
        return self.name

    def search(self, start, end, event, expand):
        assert event and expand
        return [e for e in self.items if start <= _as(e.icalendar_component["DTSTART"].dt, start.tzinfo) < end]

    def get_event_by_uid(self, uid):
        from caldav.lib.error import NotFoundError
        for e in self.items:
            if str(e.icalendar_component["UID"]) == uid:
                return e
        raise NotFoundError(uid)

    def add_event(self, ical):
        self.added.append(ical)


def _as(v, tz):
    return v if isinstance(v, dt.datetime) else dt.datetime.combine(v, dt.time(0), tz)


@pytest.fixture
def cal(monkeypatch):
    import caldav
    tz = dt.timezone.utc
    day = dt.date.today() + dt.timedelta(days=(7 - dt.date.today().weekday()))   # next Monday
    items = [FakeEvent(summary="Call with Sam", dtstart=dt.datetime.combine(day, dt.time(10), tz),
                       dtend=dt.datetime.combine(day, dt.time(11), tz), location="Zoom"),
             FakeEvent(summary="Lunch", dtstart=dt.datetime.combine(day, dt.time(13), tz),
                       dtend=dt.datetime.combine(day, dt.time(14), tz)),
             FakeEvent(summary="Holiday (free)", dtstart=day, dtend=day + dt.timedelta(days=1), transp="TRANSPARENT"),
             FakeEvent(summary="Cancelled thing", dtstart=dt.datetime.combine(day, dt.time(16), tz),
                       dtend=dt.datetime.combine(day, dt.time(17), tz), status="CANCELLED")]
    home = [FakeEvent(summary="Piano", dtstart=dt.datetime.combine(day, dt.time(17), tz),
                      dtend=dt.datetime.combine(day, dt.time(18), tz)),
            FakeEvent(summary="Yoga weekly", dtstart=dt.datetime.combine(day, dt.time(7), tz),
                      dtend=dt.datetime.combine(day, dt.time(8), tz), rrule={"freq": "weekly"}),
            FakeEvent(summary="Board meeting", dtstart=dt.datetime.combine(day, dt.time(19), tz),
                      dtend=dt.datetime.combine(day, dt.time(20), tz), attendee="mailto:sam@example.com")]
    calendars = [FakeCalendar("Work", items), FakeCalendar("Home", home)]

    class Client:
        def __init__(self, url, username, password, timeout):
            if password == "wrong":
                from caldav.lib.error import AuthorizationError
                raise AuthorizationError("401")
        def principal(self):
            return type("P", (), {"calendars": lambda self: calendars})()

    monkeypatch.setattr(caldav, "DAVClient", Client)
    for k, v in {"URL": "https://caldav.example.test/", "USERNAME": "me@example.com", "PASSWORD": "app-pass"}.items():
        monkeypatch.setenv(f"CALDAV_{k}", v)
    return day, calendars


def test_events_search_a_whole_year(cal):
    day, calendars = cal
    later = day + dt.timedelta(days=200)
    calendars[1].items.append(FakeEvent(summary="Ana's Birthday", dtstart=later, dtend=later + dt.timedelta(days=1)))
    calendars[1].items[-1].calendar = calendars[1]
    out = tool("calendar", action="events", start_date=day.isoformat(), days=366, search="BIRTHDAY")
    assert "Ana's Birthday" in out and "Piano" not in out and "Lunch" not in out
    assert "No events matching 'dentist'" in tool("calendar", action="events", start_date=day.isoformat(), days=366, search="dentist")
    assert "Ana's Birthday" not in tool("calendar", action="events", start_date=day.isoformat(), days=31)   # outside the dates
    assert "Zoom" in tool("calendar", action="events", start_date=day.isoformat(), days=1, search="zoom")    # the place counts too


def test_events_say_when_the_list_is_cut(cal):
    day, calendars = cal
    tz = dt.timezone.utc
    for n in range(105):
        calendars[0].items.append(FakeEvent(summary=f"Standup {n}", dtstart=dt.datetime.combine(day, dt.time(6), tz)
                                            + dt.timedelta(minutes=n), dtend=dt.datetime.combine(day, dt.time(7), tz)))
        calendars[0].items[-1].calendar = calendars[0]
    assert "(first 100 of 111 events" in tool("calendar", action="events", start_date=day.isoformat(), days=1)


def test_events_free_times_and_adding(cal, monkeypatch):
    day, calendars = cal
    out = tool("calendar", action="events", start_date=day.isoformat(), days=1)
    assert "10:00-11:00 · Call with Sam · Zoom · [Work] · id: uid-call" in out and "Lunch" in out and "Cancelled" not in out
    assert "17:00-18:00 · Piano · [Home] · id: uid-piano" in out   # empty means every calendar
    assert out.endswith("(times in UTC)")
    free = tool("calendar", action="free", start_date=day.isoformat(), days=1, minutes=30)
    assert free.startswith(f"{day:%a %d %b}: 09:00-10:00, 11:00-13:00, 14:00-17:00")   # the free holiday doesn't block
    start = f"{day.isoformat()}T15:00:00+00:00"
    with pytest.raises(server.ToolError, match="Which calendar\\? Ask the user.*Work, Home"):
        tool("add_event", title="Dentist", start=start)   # several calendars: the AI asks the user
    with pytest.raises(server.ToolError, match="no calendar called 'Nope'"):
        tool("add_event", title="Dentist", start=start, calendar="Nope")
    out = tool("add_event", title="Dentist, at 3", start=start, minutes=45, calendar="work")
    assert out.startswith("Added to Work:") and "No one was invited" in out
    ical = calendars[0].added[-1]
    assert "SUMMARY:Dentist\\, at 3" in ical and "DTEND:" in ical and "ATTENDEE" not in ical and "ORGANIZER" not in ical
    assert tool("add_event", title="Gym", start=f"{day.isoformat()}T18:00:00+00:00", calendar="Home").startswith("Added to Home:")
    assert calendars[1].added
    monkeypatch.setenv("CALDAV_CALENDAR", "Home")   # only some calendars: no labels, the only one gets new events
    out = tool("calendar", action="events", start_date=day.isoformat(), days=1)
    assert "Piano" in out and "Lunch" not in out and "[Home]" not in out
    assert tool("add_event", title="Run", start=f"{day.isoformat()}T07:00:00+00:00").startswith("Added to Home:")
    with pytest.raises(server.ToolError, match="no calendar called 'Work'"):
        tool("add_event", title="Run", start=f"{day.isoformat()}T07:00:00+00:00", calendar="Work")
    monkeypatch.setenv("CALDAV_CALENDAR", "Work, Home")
    assert "Piano" in tool("calendar", action="events", start_date=day.isoformat(), days=1)


def test_edit_event(cal, monkeypatch):
    day, calendars = cal
    lunch = calendars[0].items[1]
    out = tool("edit_event", event_id="uid-lunch", start=f"{day.isoformat()}T12:30:00+00:00", location="Cafe")
    assert out.startswith("Changed in Work:") and "12:30-13:30 · Lunch · Cafe" in out and "Before:" in out
    assert lunch.saved and lunch.icalendar_component["SEQUENCE"] == 1   # the length stayed one hour
    out = tool("edit_event", event_id="uid-lunch", title="Long lunch", minutes=90)
    assert "12:30-14:00 · Long lunch" in out
    with pytest.raises(server.ToolError, match="Nothing to change"):
        tool("edit_event", event_id="uid-lunch")
    with pytest.raises(server.ToolError, match="No event with the ID"):
        tool("edit_event", event_id="uid-nope", title="x")
    with pytest.raises(server.ToolError, match="repeats"):
        tool("edit_event", event_id="uid-yoga", title="x")
    with pytest.raises(server.ToolError, match="has guests"):
        tool("edit_event", event_id="uid-board", title="x")
    with pytest.raises(server.ToolError, match="all-day"):
        tool("edit_event", event_id="uid-holiday", minutes=30)
    monkeypatch.setenv("CALDAV_CALENDAR", "Home")   # only the calendars in use
    with pytest.raises(server.ToolError, match="No event with the ID"):
        tool("edit_event", event_id="uid-lunch", title="x")


def test_long_and_all_day_events(cal):
    day, calendars = cal
    start = f"{day.isoformat()}T10:00:00+00:00"
    out = tool("add_event", title="Residency", start=start, minutes=3 * 24 * 60, calendar="Work")   # 3 days, timed
    end = day + dt.timedelta(days=3)
    assert f"to {end:%a %d %b} 10:00" in out and f"DTEND:{end:%Y%m%d}T100000Z" in calendars[0].added[-1]
    with pytest.raises(server.ToolError, match="minutes must be between 5 and 527040"):
        tool("add_event", title="x", start=start, minutes=367 * 24 * 60, calendar="Work")
    out = tool("add_event", title="Trip", start=day.isoformat(), days=3, calendar="Home")   # all-day, 3 days
    ical = calendars[1].added[-1]
    assert f"DTSTART;VALUE=DATE:{day:%Y%m%d}" in ical and f"DTEND;VALUE=DATE:{end:%Y%m%d}" in ical
    assert f"{day:%a %d %b} to {day + dt.timedelta(days=2):%a %d %b}, all day" in out
    out = tool("add_event", title="Year", start=day.isoformat(), days=366, calendar="Home")
    last = day + dt.timedelta(days=365)   # a year long: the year shows, so it can't read as one day
    assert f"{day:%a %d %b %Y} to {last:%a %d %b %Y}, all day" in out
    with pytest.raises(server.ToolError, match="days must be between 1 and 366"):
        tool("add_event", title="x", start=day.isoformat(), days=400, calendar="Home")
    with pytest.raises(server.ToolError, match="YYYY-MM-DD"):
        tool("add_event", title="x", start="next friday", days=2, calendar="Home")
    with pytest.raises(server.ToolError, match="within the next year"):
        tool("add_event", title="x", start="2099-01-01", days=2, calendar="Home")
    # editing: make a timed event all-day, move an all-day one and it stays all-day, or give it a time
    out = tool("edit_event", event_id="uid-lunch", days=2)
    lunch = calendars[0].items[1].icalendar_component
    assert lunch["DTSTART"].dt == day and lunch["DTEND"].dt == day + dt.timedelta(days=2) and "all day" in out
    later = day + dt.timedelta(days=7)
    tool("edit_event", event_id="uid-lunch", start=later.isoformat())
    assert lunch["DTSTART"].dt == later and lunch["DTEND"].dt == later + dt.timedelta(days=2)   # length kept
    tool("edit_event", event_id="uid-lunch", start=f"{later.isoformat()}T12:00:00+00:00", minutes=60)
    assert lunch["DTEND"].dt - lunch["DTSTART"].dt == dt.timedelta(hours=1)
    tool("edit_event", event_id="uid-lunch", minutes=2 * 24 * 60)   # a timed event can be longer than a day now
    assert lunch["DTEND"].dt - lunch["DTSTART"].dt == dt.timedelta(days=2)
    with pytest.raises(server.ToolError, match="not both"):
        tool("edit_event", event_id="uid-lunch", minutes=60, days=1)


def test_delete_event_is_double_checked(cal):
    day, calendars = cal
    piano = calendars[1].items[0]
    out = tool("delete_event", event_id="uid-piano")
    assert out.startswith("Not deleted yet.") and "17:00-18:00 · Piano in Home" in out and "confirm=true" in out
    assert not piano.deleted
    assert tool("delete_event", event_id="uid-piano", confirm=True).startswith("Deleted: ")
    assert piano.deleted and "Piano" not in tool("calendar", action="events", start_date=day.isoformat(), days=1)
    assert "every date it repeats" in tool("delete_event", event_id="uid-yoga")
    with pytest.raises(server.ToolError, match="has guests"):
        tool("delete_event", event_id="uid-board", confirm=True)
    annotations = server.mcp._tool_manager.get_tool("delete_event").annotations
    assert annotations.destructive_hint and not annotations.read_only_hint


def test_calendar_changes_share_the_daily_limit(cal):
    day, calendars = cal
    with server.AddonAPI("caldav").store() as data:
        data["adds"] = {dt.datetime.now(dt.timezone.utc).date().isoformat(): 20}
    with pytest.raises(server.ToolError, match="daily limit"):
        tool("edit_event", event_id="uid-lunch", title="x")
    with pytest.raises(server.ToolError, match="daily limit"):
        tool("delete_event", event_id="uid-piano", confirm=True)
    assert not calendars[1].items[0].deleted
    with server.AddonAPI("caldav").store() as data:
        data.clear()


def test_calendar_errors_are_one_clear_line(cal, monkeypatch):
    day, _ = cal
    with pytest.raises(server.ToolError, match="must be within the next year"):
        tool("add_event", title="x", start="2099-01-01T10:00:00+00:00")
    monkeypatch.setenv("CALDAV_PASSWORD", "wrong")
    with pytest.raises(server.ToolError, match="login failed"):
        tool("calendar", action="events")
    monkeypatch.setenv("CALDAV_PASSWORD", "app-pass")
    monkeypatch.setenv("CALDAV_CALENDAR", "Nope")
    with pytest.raises(server.ToolError, match="no calendar called"):
        tool("calendar", action="events")
    monkeypatch.setenv("CALDAV_CALENDAR", "Work, Nope")
    with pytest.raises(server.ToolError, match="no calendar called 'Nope'"):
        tool("calendar", action="events")
    monkeypatch.setenv("CALDAV_CALENDAR", "")
    monkeypatch.setenv("CALDAV_WORK_HOURS", "18-09")
    with pytest.raises(server.ToolError, match="before the end"):
        tool("calendar", action="free", start_date=day.isoformat())


# ---------------------------------------------------------------- webhooks

@pytest.fixture
def hook(monkeypatch):
    monkeypatch.setenv("WEBHOOKS_URL", "https://hooks.example.test/in/SECRET-TOKEN")
    monkeypatch.setenv("WEBHOOKS_SECRET", "s" * 32)
    job = next(j for j in server.ADDON_JOBS if j["addon"] == "webhooks")
    with server.AddonAPI("webhooks").store() as data:
        data.clear()
    sent, answers = [], []

    class Resp:
        def __init__(self, status, body=b""): self.status, self.headers, self.body = status, {}, body
        def read(self, n): return self.body[:n]
        def __enter__(self): return self
        def __exit__(self, *e): pass

    class Opener:
        def open(self, req, timeout):
            sent.append(req)
            status = answers.pop(0) if answers else 200
            body = b""
            if isinstance(status, tuple):   # (200, b'{"actions": ["trash"]}'): a receiver that answers
                status, body = status
            if status == "down":
                raise OSError("down")
            if status >= 400:
                import urllib.error
                raise urllib.error.HTTPError(req.full_url, status, "x", {}, None)
            return Resp(status, body)

    monkeypatch.setattr(server.urllib.request, "build_opener", lambda *h: Opener())

    def run():
        token = server.ADDON_JOB.set(job["name"])
        try:
            job["func"]()
        finally:
            server.ADDON_JOB.reset(token)
    return run, sent, answers


def new_mail(mailbox, subject="Hello", sender="Sam <sam@shop.test>"):
    import email.message
    msg = email.message.EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, "me@example.com", subject
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), f"<w{time.time_ns()}@shop.test>"
    msg.set_content("PRIVATE BODY")
    with FakeIMAP.lock:
        uid = FakeIMAP.next_uid
        FakeIMAP.next_uid += 1
    mailbox["INBOX"][uid] = msg.as_bytes()


def test_webhook_sends_signed_metadata_only(mailbox, hook):
    run, sent, _ = hook
    new_mail(mailbox)
    run()   # the first run only notes where to start
    assert sent == []
    new_mail(mailbox, subject="Your code is 123456")
    run()
    req = sent[-1]
    body = req.data
    event = json.loads(body)
    assert event["type"] == "email.received" and event["subject"] == "Your code is 123456"
    assert event["from"] == "Sam <sam@shop.test>" and b"PRIVATE BODY" not in body
    h = {k.lower(): v for k, v in req.header_items()}
    mac = hmac.new(b"s" * 32, f"{h['webhook-id']}.{h['webhook-timestamp']}.".encode() + body, hashlib.sha256).digest()
    assert h["webhook-signature"] == "v1," + base64.b64encode(mac).decode()


def test_webhook_retries_keeps_the_id_and_drops_refused(mailbox, hook, monkeypatch):
    run, sent, answers = hook
    run()
    new_mail(mailbox)
    answers[:] = [503]
    run()
    first = {k.lower(): v for k, v in sent[-1].header_items()}["webhook-id"]
    answers[:] = ["down"]
    run()
    answers[:] = [200]
    run()
    assert {k.lower(): v for k, v in sent[-1].header_items()}["webhook-id"] == first and len(sent) == 3
    new_mail(mailbox)
    answers[:] = [404]
    run()
    count = len(sent)
    run()
    assert len(sent) == count   # a refused one isn't retried


def test_webhook_subject_off_and_bad_secret(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    run()
    monkeypatch.setenv("WEBHOOKS_SUBJECT", "off")
    new_mail(mailbox, subject="Password reset")
    run()
    assert json.loads(sent[-1].data)["subject"] is None
    monkeypatch.setenv("WEBHOOKS_SECRET", "short")
    new_mail(mailbox)
    count = len(sent)
    run()
    assert len(sent) == count   # no valid secret: nothing is sent


def test_setup_page_url_is_allowed_for_http(monkeypatch):
    monkeypatch.delenv("WEBHOOKS_URL", raising=False)
    server.save_addon_settings("webhooks", {"WEBHOOKS_URL": "http://n8n:5678/webhook/x"})
    api = server.AddonAPI("webhooks")
    seen = []
    class Opener:
        def open(self, req, timeout):
            seen.append(req.full_url)
            class R:
                status, headers = 200, {}
                def read(self, n): return b""
                def __enter__(self): return self
                def __exit__(self, *e): pass
            return R()
    monkeypatch.setattr(server.urllib.request, "build_opener", lambda *h: Opener())
    assert api.http("POST", "http://n8n:5678/webhook/x", data=b"{}")[0] == 200
    server.ADDON_SETTINGS_FILE.unlink()


# ---------------------------------------------------------------- the review's cases

def test_a_bad_time_zone_never_half_adds_an_event(cal, monkeypatch):
    day, calendars = cal
    before = len(calendars[0].added)
    monkeypatch.setenv("CALDAV_TIMEZONE", "Europe/Lisbn")
    with pytest.raises(server.ToolError, match="time zone"):
        tool("add_event", title="x", start=f"{day.isoformat()}T15:00:00+00:00", calendar="Work")
    assert len(calendars[0].added) == before


def test_free_times_never_in_the_past(cal):
    out = tool("calendar", action="free", start_date="2020-01-06", days=1)
    assert "2020" not in out and "Jan" not in out.split(":")[0] or "No weekdays" in out


def test_webhook_400_is_retried_and_status_and_a_long_pause_resets(mailbox, hook, monkeypatch):
    run, sent, answers = hook
    run()
    new_mail(mailbox)
    answers[:] = [400]
    run()
    answers[:] = [200]
    run()
    assert len(sent) == 2   # Make answers 400 when busy: tried again
    status = tool("webhooks")
    assert status.startswith("Webhooks to hooks.example.test: 1 delivered, 0 waiting.") and "SECRET-TOKEN" not in status
    with server.AddonAPI("webhooks").store() as data:
        data["last_run"] = time.time() - 3 * 86400   # off for days
    new_mail(mailbox)
    count = len(sent)
    run()   # starts fresh: the mail from while it was off isn't sent
    assert len(sent) == count


def test_the_test_connection_button(cal, hook, monkeypatch):
    kind, text = server.settings_action(None, "addon_setup", {"name": "caldav", "action": "test"})
    assert kind == "ok" and text.startswith("Connected. Using 2 calendar(s): Work, Home. ")
    monkeypatch.setenv("CALDAV_PASSWORD", "wrong")
    kind, text = server.settings_action(None, "addon_setup", {"name": "caldav", "action": "test"})
    assert kind == "error" and "login failed" in text
    run, sent, answers = hook
    kind, text = server.settings_action(None, "addon_setup", {"name": "webhooks", "action": "test"})
    assert kind == "ok" and "accepted a test message" in text and json.loads(sent[-1].data)["type"] == "test"
    answers[:] = [500]
    kind, text = server.settings_action(None, "addon_setup", {"name": "webhooks", "action": "test"})
    assert kind == "error" and "500" in text
    from selfhost_remote_mail_mcp import pages
    row = {"name": "caldav", "about": "", "on": True, "library": True, "in_settings": False, "testable": True}
    assert "Test connection" in pages.addon_setup("t", row, [], None)


# ---------------------------------------------------------------- webhooks: kinds, the email itself, sent mail, a second receiver

def put(mailbox, msg, folder="INBOX"):
    with FakeIMAP.lock:
        uid = FakeIMAP.next_uid
        FakeIMAP.next_uid += 1
    mailbox[folder][uid] = msg.as_bytes()


def mail(subject="Hello", sender="Sam <sam@shop.test>", to="me@example.com", body="Hi there", **headers):
    import email.message
    msg = email.message.EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), f"<w{time.time_ns()}@shop.test>"
    for name, value in headers.items():
        msg[name.replace("_", "-")] = value
    msg.set_content(body)
    return msg


def bounce(failed="gone@shop.test", status="5.1.1", action="failed"):
    """A delivery report (RFC 3464) the way mail servers send one."""
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.message import MIMEMessage
    from email.message import Message
    outer = MIMEMultipart("report", report_type="delivery-status")
    outer["From"], outer["To"] = "Mail Delivery System <mailer-daemon@mx.example.com>", "me@example.com"
    outer["Subject"], outer["Date"] = "Undelivered Mail Returned to Sender", formatdate(localtime=True)
    outer["Message-ID"] = f"<b{time.time_ns()}@mx.example.com>"
    outer.attach(MIMEText(f"Your message to {failed} could not be delivered."))
    per_msg, per_rcpt = Message(), Message()
    per_msg["Reporting-MTA"] = "dns; mx.example.com"
    per_rcpt["Final-Recipient"], per_rcpt["Action"], per_rcpt["Status"] = f"rfc822; {failed}", action, status
    report = MIMEMultipart("delivery-status")
    report.set_payload([per_msg, per_rcpt])
    report.set_type("message/delivery-status")
    outer.attach(report)
    outer.attach(MIMEMessage(mail(subject="My proposal", sender="me@example.com", to=failed)))
    return outer


def events(sent):
    return [json.loads(r.data) for r in sent]


def test_webhook_kinds_come_from_headers_and_the_email_stays_out_by_default(mailbox, hook):
    run, sent, _ = hook
    run()
    put(mailbox, mail(subject="Quote"))
    put(mailbox, mail(subject="Re: Quote", In_Reply_To="<a@example.com>"))
    put(mailbox, mail(subject="Out of office", Auto_Submitted="auto-replied"))
    put(mailbox, bounce())
    run()
    got = events(sent)
    assert [e["kind"] for e in got] == ["message", "reply", "automatic", "bounce"]
    assert all("text" not in e and "to" not in e and "bounce" not in e for e in got)
    assert all(e["type"] == "email.received" for e in got)


def test_webhook_details_add_the_text_people_files_and_bounce(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    monkeypatch.setenv("WEBHOOKS_DETAILS", "on")
    run()
    reply = mail(subject="Re: Quote", to="me@example.com, Ana <ana@shop.test>", In_Reply_To="<a@example.com>",
                 body="Yes, let's talk.\n\nOn Mon, 1 Jan 2026, Me wrote:\n> the quote\n")
    reply.add_attachment(b"%PDF-1.4 x", maintype="application", subtype="pdf", filename="brief.pdf")
    put(mailbox, reply)
    put(mailbox, bounce(failed="gone@shop.test"))
    put(mailbox, bounce(failed="full@shop.test", status="4.2.2", action="delayed"))
    run()
    r, hard, soft = events(sent)
    assert r["to"] == ["me@example.com", "ana@shop.test"] and r["in_reply_to"] == "<a@example.com>"
    assert r["new_text"] == "Yes, let's talk." and "the quote" in r["text"] and r["text_cut"] is False
    assert r["attachments"] == [{"name": "brief.pdf", "type": "application/pdf", "size": 10}]
    assert hard["bounce"] == [{"address": "gone@shop.test", "action": "failed", "status": "5.1.1", "hard": True}]
    assert soft["bounce"][0]["hard"] is False and "full@shop.test" in soft["text"]


def test_webhook_long_text_is_cut(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    monkeypatch.setenv("WEBHOOKS_DETAILS", "on")
    run()
    put(mailbox, mail(body="x" * 30_000))
    run()
    e = events(sent)[-1]
    assert len(e["text"]) == 20_000 and e["text_cut"] is True


def test_webhook_sent_mail_only_when_turned_on(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    run()
    put(mailbox, mail(subject="Proposal", sender="me@example.com", to="client@shop.test"), "Sent")
    run()
    assert sent == []   # off by default
    monkeypatch.setenv("WEBHOOKS_SENT", "on")
    run()   # the first look at Sent only notes where to start
    put(mailbox, mail(subject="Proposal 2", sender="me@example.com", to="client@shop.test"), "Sent")
    run()
    e = events(sent)[-1]
    assert e["type"] == "email.sent" and e["kind"] == "sent" and e["folder"] == "Sent" and e["subject"] == "Proposal 2"


def test_webhook_only_kinds_and_the_same_id_for_the_same_email(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    monkeypatch.setenv("WEBHOOKS_ONLY", "reply, bounce")
    run()
    msg = mail(subject="Re: x", In_Reply_To="<a@example.com>")
    put(mailbox, mail(subject="Newsletter"))
    put(mailbox, msg)
    put(mailbox, msg)   # the same email twice, for example copied into a second folder and back
    run()
    got = [(e["kind"], {k.lower(): v for k, v in r.header_items()}["webhook-id"]) for e, r in zip(events(sent), sent)]
    assert [k for k, _ in got] == ["reply", "reply"] and got[0][1] == got[1][1]


def test_webhook_second_receiver_has_its_own_filters_secret_and_queue(mailbox, hook, monkeypatch):
    run, sent, answers = hook
    monkeypatch.setenv("WEBHOOKS_SECOND_URL", "http://receiver:9000/in")
    monkeypatch.setenv("WEBHOOKS_SECOND_SECRET", "t" * 32)
    monkeypatch.setenv("WEBHOOKS_SECOND_ONLY", "bounce")
    run()
    put(mailbox, mail(subject="Hello"))
    put(mailbox, bounce())
    answers[:] = ["down"]   # the first receiver is down: the second still gets its message
    run()
    second = [r for r in sent if r.full_url.startswith("http://receiver")]
    assert len(second) == 1 and json.loads(second[0].data)["kind"] == "bounce"
    h = {k.lower(): v for k, v in second[0].header_items()}
    mac = hmac.new(b"t" * 32, f"{h['webhook-id']}.{h['webhook-timestamp']}.".encode() + second[0].data, hashlib.sha256).digest()
    assert h["webhook-signature"] == "v1," + base64.b64encode(mac).decode()
    run()   # the first one is back: it gets both, in order, and the second gets nothing twice
    first = [json.loads(r.data)["kind"] for r in sent if r.full_url.startswith("https://hooks")]
    assert first[-2:] == ["message", "bounce"]
    assert len([r for r in sent if r.full_url.startswith("http://receiver")]) == 1
    assert "hooks.example.test and receiver: 3 delivered, 0 waiting." in tool("webhooks")


def test_webhook_mailbox_filter_ignores_case(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    monkeypatch.setenv("WEBHOOKS_MAILBOXES", "ME@Example.com")
    run()
    put(mailbox, mail())
    run()
    assert len(sent) == 1


def test_webhook_queue_from_an_older_version_still_goes_out(mailbox, hook, monkeypatch):
    run, sent, _ = hook
    monkeypatch.setenv("WEBHOOKS_DETAILS", "on")
    run()
    with server.AddonAPI("webhooks").store() as data:
        data["waiting"] = [{"id": "msg_old", "event": {"type": "email.received", "subject": "old"}, "first": time.time()}]
    run()
    assert events(sent)[-1] == {"type": "email.received", "subject": "old"}


def test_new_part_keeps_only_what_the_reply_adds():
    from selfhost_remote_mail_mcp.library.webhooks.addon import new_part
    assert new_part("Sounds good.\n> old line\nThanks") == "Sounds good.\nThanks"
    assert new_part("Great\n\n-----Original Message-----\nFrom: x") == "Great"
    assert new_part("Ok\nOn Tue, 2 Jan 2026 at 10:00, Sam <sam@shop.test> wrote:\nold") == "Ok"


def test_webhook_newsletters_are_automatic_not_replies(mailbox, hook):
    run, sent, _ = hook
    run()
    put(mailbox, mail(subject="Re: our news", In_Reply_To="<n@shop.test>", List_Id="News <news.shop.test>"))
    put(mailbox, mail(subject="Monthly update", Precedence="bulk"))
    run()
    assert [e["kind"] for e in events(sent)] == ["automatic", "automatic"]


def test_setup_page_groups_fields_in_boxes():
    from selfhost_remote_mail_mcp import pages
    row = {"name": "webhooks", "about": "", "on": True, "library": True, "in_settings": False}

    def field(key, group="", value="", where=""):
        return {"key": key, "full": "WEBHOOKS_" + key, "label": key.title(), "help": "", "required": False, "lines": 1,
                "secret": False, "half": False, "group": group, "choices": None, "value": value, "where": where,
                "has_value": bool(value)}

    html = pages.addon_setup("t", row, [field("URL"), field("SENT", "Options"), field("ONLY", "Options"),
                                        field("SECOND_URL", "Second", where="server")], None)
    assert html.index('name="WEBHOOKS_URL"') < html.index('<details class="group"><summary>Options</summary>')
    assert html.count('<details class="group"') == 2
    assert html.index('name="WEBHOOKS_ONLY"') < html.index("</details>")          # both Options fields in one box
    assert '<details class="group" open><summary>Second</summary>' in html     # a box with a value set starts open


def test_webhook_actions_trash_or_mark_only_when_turned_on(mailbox, hook, monkeypatch):
    run, sent, answers = hook
    flags = []
    monkeypatch.setattr(FakeIMAP, "add_flags", lambda self, uids, f: flags.append(("add", list(uids), f)))
    monkeypatch.setattr(FakeIMAP, "remove_flags", lambda self, uids, f: flags.append(("remove", list(uids), f)))
    run()
    put(mailbox, mail(subject="One"))
    answers[:] = [(200, b'{"actions": ["trash"]}')]
    run()
    assert len(mailbox["INBOX"]) == 1 and not mailbox.get("Trash")   # off by default: the answer is ignored
    monkeypatch.setenv("WEBHOOKS_ACTIONS", "on")
    put(mailbox, mail(subject="Two"))
    answers[:] = [(200, b'{"actions": ["trash", "delete", "forward"]}')]   # only trash, read and unread count
    run()
    assert len(mailbox["INBOX"]) == 1 and len(mailbox["Trash"]) == 1
    put(mailbox, mail(subject="Three"))
    answers[:] = [(200, b'{"actions": ["read"]}')]
    run()
    assert flags and flags[-1][0] == "add" and flags[-1][2] == [b"\\Seen"]
    put(mailbox, mail(subject="Four"))
    answers[:] = [(200, b'not json'), ]
    before = len(flags)
    run()
    assert len(flags) == before and len(mailbox["INBOX"]) == 3   # an answer that isn't JSON asks for nothing


def test_webhook_actions_wait_for_the_other_receiver_and_skip_sent_mail(mailbox, hook, monkeypatch):
    run, sent, answers = hook
    monkeypatch.setenv("WEBHOOKS_ACTIONS", "on")
    monkeypatch.setenv("WEBHOOKS_SENT", "on")
    monkeypatch.setenv("WEBHOOKS_DETAILS", "on")
    monkeypatch.setenv("WEBHOOKS_SECOND_URL", "http://receiver:9000/in")
    run()
    put(mailbox, mail(subject="Keep me"))
    answers[:] = [(200, b'{"actions": ["trash"]}'), "down"]   # the first says trash, the second is down
    run()
    assert len(mailbox["INBOX"]) == 1   # not yet: the second still needs to read it
    run()   # the second takes it now; then it goes to Trash
    second = [json.loads(r.data) for r in sent if r.full_url.startswith("http://receiver")]
    assert second[-1]["text"].startswith("Hi there")
    assert not mailbox["INBOX"] and len(mailbox["Trash"]) == 1
    put(mailbox, mail(subject="Sent by me", sender="me@example.com"), folder="Sent")
    answers[:] = [(200, b'{"actions": ["trash"]}'), 200]
    run()
    assert len(mailbox["Sent"]) == 1   # sent mail is never acted on


def test_webhook_action_skips_a_changed_email_and_read_only_mailboxes_refuse(mailbox, hook, monkeypatch):
    run, sent, answers = hook
    monkeypatch.setenv("WEBHOOKS_ACTIONS", "on")
    api = server.AddonAPI("webhooks")
    with pytest.raises(server.ToolError):
        api.act("INBOX#1", "trash", "<x@shop.test>")   # not in a background job
    run()
    put(mailbox, mail(subject="Swap"))
    uid = max(mailbox["INBOX"])
    token = server.ADDON_JOB.set("test")
    try:
        assert api.act(f"INBOX#{uid}", "trash", "<other@shop.test>") is False   # another email now: untouched
        assert api.act(f"INBOX#{uid + 99}", "trash", "<x@shop.test>") is False   # gone
        assert uid in mailbox["INBOX"]
        monkeypatch.setenv("MAIL_READ_ONLY", "on")
        import email as email_lib
        mid = email_lib.message_from_bytes(mailbox["INBOX"][uid])["Message-ID"]
        with pytest.raises(server.ToolError, match="(?i)read"):
            api.act(f"INBOX#{uid}", "trash", mid)
    finally:
        server.ADDON_JOB.reset(token)
    assert uid in mailbox["INBOX"]
