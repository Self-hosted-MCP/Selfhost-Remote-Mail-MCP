# SPDX-License-Identifier: AGPL-3.0-only
"""The merged read tools: view, contacts(email=) and templates(ref=) answer exactly like the single tools they
replaced, against the fake mailbox in conftest.py."""
import asyncio
import base64
import re

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from selfhost_remote_mail_mcp import server


def draft_id(text: str) -> str:
    return re.search(r"Drafts#\d+", text)[0]


def test_view_answers_like_the_single_tools(mailbox):
    d = draft_id(server.draft(to=["sam@example.org"], subject="Deposit", body="About the deposit.",
                              attach_content=[{"name": "notes.txt", "text": "the notes"}]))
    assert server.view("accounts") == server.accounts()
    assert server.view("folders") == server.folders()
    assert server.view("folders", account="me@example.com", sizes=True) == server.folders("me@example.com", True)
    # the fake mailbox can't list emails that exist, so the two lists are compared on an empty folder
    assert server.view("emails", folder="Archive") == server.emails("Archive")
    assert (server.view("emails", folder="Archive", filter="subject:Deposit", page=2, page_size=10, order="ascending")
            == server.emails("Archive", "subject:Deposit", 2, 10, "ascending"))
    assert server.view("search", query="deposit", scope="Drafts") == server.search("deposit", None, "Drafts")
    assert "About the deposit." in server.view("search", query="deposit", scope="Drafts")
    assert (server.view("search", filter="subject:Deposit", scope="Archive", page_size=5)
            == server.search(None, "subject:Deposit", "Archive", 1, 5))
    assert server.view("thread", id=d) == server.thread(d) and "About the deposit." in server.view("thread", id=d)
    assert server.view("attachment", id=d + "#0") == server.attachment(d + "#0")
    assert "the notes" in server.view("attachment", id=d + "#0")
    assert server.view("scheduled") == server.scheduled() == "Nothing is scheduled."


def test_view_says_what_is_missing(mailbox):
    with pytest.raises(ToolError, match="thread needs id"):
        server.view("thread")
    with pytest.raises(ToolError, match="attachment needs id"):
        server.view("attachment")
    with pytest.raises(ToolError, match="action must be"):
        server.view("inbox")


def test_contacts_and_templates_show_one(mailbox):
    server.change_setting("template", name="thank-you", value="Subject: Thanks\n---\nHi {{recipient_first_name}}")
    assert server.templates("thank-you") == server.template("thank-you") and "Subject: Thanks" in server.templates("1")
    assert server.templates().startswith("1. thank-you")
    with pytest.raises(ToolError, match="No template"):
        server.templates("missing")
    with pytest.raises(ToolError, match="isn't in your recent Inbox or Sent mail"):
        server.contacts(email="nobody@example.org")


def test_only_the_merged_tools_are_listed():
    names = {t.name for t in asyncio.run(server.mcp.list_tools())}
    assert set(server.TOOL_NAMES) <= names
    assert not names & {"accounts", "folders", "emails", "search", "thread", "attachment", "scheduled", "contact",
                        "template"}


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def test_view_through_the_server(mailbox):
    """The same calls as an AI app makes them: by tool name, with the inputs as a dict."""
    d = draft_id(server.draft(to=["sam@example.org"], subject="Logo", body="The logo.",
                              attach_content=[{"name": "logo.png", "base64": base64.b64encode(PNG).decode()}]))
    call = lambda **args: asyncio.run(server.mcp.call_tool("view", args)).content
    text = call(action="thread", id=d)
    assert len(text) == 1 and text[0].type == "text" and text[0].text == server.thread(d)
    info, picture = call(action="attachment", id=d + "#0")
    assert info.type == "text" and "logo.png" in info.text and picture.type == "image" and picture.mime_type == "image/png"
    assert call(action="scheduled")[0].text == "Nothing is scheduled."
