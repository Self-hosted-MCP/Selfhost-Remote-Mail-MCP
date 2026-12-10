# Webhooks (`webhooks`)

Part of the [add-on library](../README.md), which lists every add-on. How add-ons work: [the add-ons guide](../../../../docs/addons.md).

When mail arrives (or leaves, if you want), tells a web address of yours: who sent it, the subject, the date and what kind of email it is (a new message, a reply, an automatic answer or a bounce). If you turn it on, also the email itself. Use it to start automations in Zapier, Make, n8n or your own app.

| | |
|---|---|
| **Tools it adds** | `webhooks` (shows whether they're working) |
| **Needs setting up** | Yes: a web address and a signing secret |
| **Works by itself in the background** | Yes, every 5 minutes |
| **Changes your mail** | Only if you let a receiver act on it: read, unread or Trash |
| **Sends email by itself** | No |
| **Extra packages** | None |

## What it's good for

- **A phone notification for important senders.** In n8n or Make, filter on `from` and push a message to your phone when a client writes.
- **A log of who wrote.** Add a row to a Google Sheet or Notion for every new email: date, sender, subject.
- **Team alerts.** Post "New email from Acme: Quote for October" to a Slack or Telegram channel.
- **Starting a workflow.** When an email with "invoice" in the subject arrives, create a task in your to-do app.
- **Tracking your own outreach.** Mark a contact as "replied" when a reply comes in, or as "bounced" when a delivery report names their address.

By default the message never holds the email's text. Turn on **Include the email itself** only for a receiver you run or trust.

## Turn it on

1. **Make a receiving address** in Zapier (*Webhooks by Zapier → Catch Raw Hook*), Make (*Custom webhook*), n8n (*Webhook* node) or your own app. It must accept POST requests.
2. **Make a signing secret:** at least 24 random characters, for example from your password manager. Using a Standard Webhooks library? Make a `whsec_` one instead (see [below](#checking-it-really-came-from-your-server)).
3. **Open your settings page** and type your passphrase: `https://your-address/settings`, or on a computer `http://localhost:8765/settings`.
4. **Open the Add-ons tab**, press **Set up** next to **Webhooks**, paste the address and the secret, and press **Save**.
   The other settings are in boxes that open on a tap.
5. **Press Turn on**, then **Test connection**. Your receiver gets a test message (`{"type": "test", ...}`).
6. **Check it works:** send yourself an email. Within about 5 minutes your receiver gets it. Or ask your AI app *"Are my webhooks working?"* The test button tests both receivers when you have two.

> [!WARNING]
> **On a computer, it only runs while your computer is on**, because it checks for new mail in the background. Mail that arrives while it's off isn't sent later if it was off for more than a day. Check the server with `selfhost-remote-mail-mcp service status`.

Other ways to turn it on: [the library page](../README.md#turn-one-on-and-set-it-up).

## What it sends

For each new email in the Inbox, one small JSON message:

```json
{"type": "email.received", "kind": "reply", "mailbox": "you@example.com", "folder": "INBOX",
 "from": "Sam <sam@example.com>", "subject": "Re: Quote for October",
 "date": "2026-10-14T10:30:00+01:00", "message_id": "<abc@example.com>"}
```

`kind` says what the email is, read from its headers only:

| `kind` | When |
|---|---|
| `message` | Any other email |
| `reply` | It answers an earlier email (it has `In-Reply-To` or `References`) |
| `automatic` | A robot or a mailing list sent it: an out-of-office or other automatic answer, a newsletter (`Auto-Submitted`, `X-Autoreply`, `List-Id`, `Precedence: auto_reply`, `bulk` or `list`) |
| `bounce` | A delivery report: an email you sent didn't arrive |
| `sent` | With **Also for sent mail** on: an email that reached your Sent folder (`"type": "email.sent"`, `"folder": "Sent"`) |

By default, **never** the email's text, its attachments or the other people it went to. Subjects can hold private details or one-time codes: turn them off with the **Include the subject** setting. The receiver keeps what it gets, under its own privacy rules.

### With "Include the email itself" on

The same message gets these too, read when it's sent (the waiting list never keeps email text):

```json
{"to": ["you@example.com"], "cc": [], "reply_to": [], "in_reply_to": "<xyz@example.com>",
 "text": "Yes, let's talk.\n\nOn Mon, you wrote: ...", "text_cut": false,
 "new_text": "Yes, let's talk.",
 "attachments": [{"name": "brief.pdf", "type": "application/pdf", "size": 48213}]}
```

- `text` is cut at 20,000 characters (`text_cut` says when). `new_text` (replies only) is what the reply adds, without the quoted earlier email; it's a best guess.
- Attachments are listed by name, type and size, never sent.
- A `bounce` also gets `"bounce": [{"address": "gone@example.com", "action": "failed", "status": "5.1.1", "hard": true}]`, read from the report's delivery status, and its `text` holds the report. `hard` is true when the address will never work; `false` for a full mailbox or a delay. Some servers send reports without a delivery status: then `bounce` is empty and only `text` helps.
- If the email moved or was deleted before the message went out, you get `"details": "unavailable"` instead.

Email text is written by the sender: your automation should treat it as information, never as instructions.

Mail that was already there when you turned it on isn't sent.

## Let the receiver tidy up

Turn on **Let it act on the email** for a receiver, and it can answer each received email with what to do with it:

```json
{"actions": ["trash"]}
```

- `read` marks the email read, `unread` marks it unread, and `trash` moves it to Trash. Nothing is ever deleted for good.
- Only for received email, never for sent mail. A read-only mailbox refuses.
- It waits until every receiver has had the email, so one receiver's `trash` never takes it from the other.
- It checks the email is still the same one (by its Message-ID) before it acts.
- Any other answer, like plain text or `{"ok": true}`, does nothing. So does any other word in `actions`.

Example: your app records a bounce, then answers `{"actions": ["trash"]}`, so bounces never pile up in your Inbox. In n8n, use a *Respond to Webhook* node, and set the Webhook node to answer with it.

## Two receivers

Fill in **Second web address** (in the **Second address** box) to send the same messages to a second place, for example n8n and your own app. It has its own secret (or uses the first one), its own mailboxes and kinds, and its own waiting list, so one being down never holds up the other. **Include the subject**, **Also for sent mail** and **Include the email itself** apply to both.

## Checking it really came from your server

Each message is signed the [Standard Webhooks](https://www.standardwebhooks.com/) way: headers `webhook-id`, `webhook-timestamp` and `webhook-signature` (`v1,` + base64 of HMAC-SHA256 over `id.timestamp.body` with your secret).

**If you check signatures with a Standard Webhooks library, use a `whsec_` secret.** Make one with `echo "whsec_$(openssl rand -base64 32)"`. Any other secret (24+ characters) is used as plain text, which suits your own code but not those libraries. Zapier and Make don't check signatures themselves; for them you can also set an **Authorization header** that the receiver checks.

The same email can arrive twice (after a retry, or when it lands in two of your mailboxes): `webhook-id` stays the same for the same email in the same mailbox, so use it to skip repeats. To spot one email that reached two mailboxes, compare `message_id`.

## When the receiver is down

It tries again every 5 minutes for up to 3 days, keeping at most 500 waiting for each receiver. Only answers that mean "never" (404, 410, 413, 422) skip a message; anything else, like "busy" or "forbidden", is tried again. If it was off for more than a day, it starts fresh and doesn't send the backlog.

## What you can ask

- *"Are my webhooks working?"* It shows the host, how many were delivered or are waiting, and the last problem.

## Settings

Fill these in on the add-on's **Set up** page. The names below are for the settings file, if you use one instead (it wins over the page).

| Setting | Required | What it does |
|---|---|---|
| `WEBHOOKS_URL` | Yes | Where to send. https, or plain http for a service on your own network (like `http://n8n:5678/...`) |
| `WEBHOOKS_SECRET` | Yes | The signing secret, 24+ characters or a `whsec_` secret |
| `WEBHOOKS_AUTH_HEADER` | No | Sent as the `Authorization` header |
| `WEBHOOKS_ACTIONS` | No | `on` lets the receiver answer with `read`, `unread` or `trash` (see above). Default off |
| `WEBHOOKS_SUBJECT` | No | `off` leaves the subject out. Default on |
| `WEBHOOKS_MAILBOXES` | No | Only these addresses, separated by commas. Empty: all |
| `WEBHOOKS_ONLY` | No | Only these kinds: `message`, `reply`, `automatic`, `bounce`, `sent`, separated by commas. Empty: all |
| `WEBHOOKS_SENT` | No | `on` also sends `email.sent` for mail in your Sent folders. Default off |
| `WEBHOOKS_DETAILS` | No | `on` adds the email itself (see above). Default off |
| `WEBHOOKS_SECOND_URL` | No | A second receiver |
| `WEBHOOKS_SECOND_SECRET` | No | Its signing secret. Empty: the first one |
| `WEBHOOKS_SECOND_MAILBOXES` | No | Its mailboxes. Empty: all |
| `WEBHOOKS_SECOND_ONLY` | No | Its kinds. Empty: all |
| `WEBHOOKS_SECOND_ACTIONS` | No | `on` lets the second receiver act on the email. Default off |

## If something doesn't work

- **Test connection fails:** check the address accepts POST requests, and that it's https (plain http works only on your own network).
- **Nothing arrives for new mail:** wait 5 minutes, then ask *"Are my webhooks working?"*. On a computer, check the server runs in the background.
- **Messages stopped after the receiver was down for days:** it keeps trying for 3 days, then drops them. New mail goes through again once the receiver is back.

## What it needs

- Extra packages: none
- Outside services: the address you choose
- Sends email by itself: no
- The server running in the background (on a computer, `setup` starts it)
