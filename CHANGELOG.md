# Changelog

All notable changes to this project. Versions follow [semantic versioning](https://semver.org).

## 0.22.2 (2026-12-24)

A security update.

- Security: the sign-ins you asked to remember on the settings page are stored in a safer way.
- After this update, sign in to the settings page once more if your passphrase is set as `LOGIN_PASSPHRASE`. With `LOGIN_HASH` (from `set-passphrase`) you stay signed in. Connected AI apps stay connected, and your passphrase stays the same.
- Fix: a search that leaves out a word with an accent now works (imapclient, the library that talks to the mail server, is updated to 4.3.0).

## 0.22.1 (2026-12-23)

A security update. Nothing changes in how you use it.

- Security: pypdf, the library that reads and cleans PDFs, is updated to 7.4.0. It fixes a known problem where a crafted PDF could use very much memory.
- Newer versions of the calendar, PDF maker, time zone and HEIC photo libraries (caldav 3.7.0, fpdf2 2.9.0, tzdata 2026.6, pillow-heif 1.9.0).

## 0.22.0 (2026-12-10)

Webhooks add-on: a receiver can now tidy up the email it was told about. Off until you turn it on, for each receiver.

- New setting **Let it act on the email**: the receiver answers `{"actions": ["trash"]}`, `["read"]` or `["unread"]`, and the server does it on that email. Only for received email, never sent mail; nothing is deleted for good; a read-only mailbox refuses.
- It waits until every receiver has had the email, and checks the email is still the same one before acting.
- Add-on toolbox: `api.act(email_id, what, message_id)` for background jobs.

## 0.21.1 (2026-12-10)

A clearer webhooks setup page.

- The two settings you need, the web address and the signing secret, are at the top. The rest is in three boxes that open on a tap: what each message holds, filters and login for the first address, and a second address. A box with something set in it starts open.
- Plainer help for each setting, and the add-on's short description no longer says the email itself is never sent: since 0.21.0 it is, when you turn that on.
- Add-on toolbox: a setting can name a `group`, and settings in a row with the same group show in one box.

## 0.21.0 (2026-12-10)

Webhooks add-on: richer messages for automations that track replies and bounces. Everything new is off until you turn it on, and with the old settings a receiver gets the same as before plus one field, `kind`.

- Every message now says what kind of email it is: `message`, `reply`, `automatic` (out-of-office answers, newsletters and other robot mail) or `bounce` (a delivery report). Read from the headers only, never the text.
- New setting **Include the email itself** (off by default): adds the text (at most 20,000 characters), the part a reply adds, the other people it went to, attachment names and sizes, and for a bounce the address that failed and whether it will never work. It's read when the message goes out, so the waiting list never keeps email text.
- New setting **Also for sent mail** (off by default): an `email.sent` message for each email in your Sent folders.
- New setting **Only these kinds**, and an optional second receiver with its own secret, mailboxes, kinds and waiting list, so one being down never holds up the other.
- The same email in the same mailbox now always gets the same `webhook-id`, so receivers can skip repeats.
- Fixes: the mailbox filter ignores upper and lower case; the delivered count only counts messages that really left the list; the last problem names the receiver.
- Add-on toolbox: `api.text_of()`, `api.files_of()`, and `api.new_mail("sent")` for each mailbox's own Sent folder.

## 0.20.0 (2026-12-03)

Fewer, shorter tools, so your AI app spends fewer tokens on the tool list: 15 tools where there were 24 (calendar and phishing-alert add-ons on), and about 20% less text.

- **Breaking: tool names changed.** One new tool, `view`, does all the reading. Its `action` is one of `accounts`, `folders`, `emails`, `search`, `thread`, `attachment` or `scheduled`, which were seven tools before. `contacts` now also shows one person (`email=`), in place of `contact`. `templates` now also shows one template (`ref=`), in place of `template`. Each action answers the same as the old tool did. New chats pick the new tools up by themselves. If you allowed tools one by one in your AI app, or wrote your own instructions that name the old tools, update them: see [docs/tools.md](docs/tools.md).
- **Breaking, calendar add-on:** `calendar_events` and `calendar_free` are now one tool, `calendar`, with `action="events"` or `action="free"`. `add_event`, `edit_event` and `delete_event` stay as they are.
- Nothing changes for sending: `send_email` and `schedule_send` are still the only two tools that send, and still separate, so "Always ask" works as before.
- Shorter tool descriptions: `draft`, `emails`, `search` and `schedule_send` said some things twice. The rules are all still there, once.
- `thread` and `attachment` take the ID as `id` in `view` (`thread` used `message_id` before).
- Security: two libraries are updated. dnspython 2.9.2 (it reads DNS answers for the domain check) and opentelemetry-api 1.45.3 fix problems where crafted input could make the server use very high memory or CPU.

## 0.19.9 (2026-11-09)

- Calendar add-on: an event that runs into another year now shows the year in the answer, like "Fri 20 Nov 2026 to Sat 20 Nov 2027, all day", so a year-long event can't read as one day.

## 0.19.8 (2026-11-09)

- Calendar add-on: events can now be longer than a day, up to a year (it was 24 hours at most). New: all-day events over one or more days, for a trip, a holiday or a festival (`days` in `add_event` and `edit_event`). An all-day event now stays all-day when you move it to another date.

## 0.19.7 (2026-11-01)

- Security: pypdf, the library that reads and cleans the PDFs you attach, is updated to 6.21.4. It fixes 7 known problems with damaged or crafted PDF files (endless loops and very high memory use).

## 0.19.6 (2026-11-01)

- New setting `ALLOW_LOCALHOST_REDIRECTS`. Set it to `off` to refuse apps on a computer (localhost), when they sign up and when they log in, including apps that signed up before. Use it when only web apps reach your server, for example through a gateway. It stays `on` by default, so nothing changes unless you set it. More in [docs/settings.md](docs/settings.md).
- Calendar add-on: `calendar_events` now covers up to a year in one call (it was 31 days), past dates too, and takes a search word for the title or place. For example "birthday" over a year lists every birthday at once.
- Updated libraries: caldav 3.5.0 (calendar add-on) and markdown 3.11.2.

## 0.19.5 (2026-10-23)

- Security: pypdf, the library that reads and cleans the PDFs you attach, is updated to 6.21.2. It fixes 7 known problems with damaged or crafted PDF files.
- Releases now come with a signature file next to the Claude Desktop extension (`selfhost-remote-mail-mcp.mcpb.sigstore.json`), so you can check the download is the one this project built. How: [docs/updates.md](docs/updates.md#check-a-downloads-signature).
- The phishing-alert add-on listed two brands twice. The duplicates are removed; the alerts work the same.
- A new automatic bug check runs on every change. Repository: code scanning, an OpenSSF Scorecard check, a pull request template and the community files (code of conduct, governance, support, contributors).

## 0.19.4 (2026-10-21)

- Security: Pillow, the library that handles photos you attach, is updated to 13.0.0. It fixes 9 known problems with damaged or crafted image files (JPEG, TIFF, GIF, EPS and PDF).

## 0.19.3 (2026-10-21)

- Clearer tool descriptions for AI apps: each says what the tool does and returns, whether it changes anything, and which tool to use instead.

## 0.19.2 (2026-10-21)

- Every tool input now has a short description, so AI apps know what to pass (for example a mailbox, a folder or a search filter).
- AI apps see the server's version number when they connect.

## 0.19.1 (2026-10-20)

- The project moved to the [Self-hosted MCP](https://github.com/Self-hosted-MCP) organisation on GitHub. Old links to the repository redirect to the new one.
- The ready-made Docker image is now `ghcr.io/self-hosted-mcp/selfhost-remote-mail-mcp`. If you run the old image name, switch to this one to keep getting updates.
- `scripts/update.sh` follows GitHub's redirects.

## 0.19.0 (2026-10-15)

- **Claude Desktop extension:** download one file (`selfhost-remote-mail-mcp.mcpb`), double-click it and type a passphrase. Claude Desktop installs and runs the server, with the same settings page at `localhost:8765/settings`, with no terminal and nothing else to install. A tick box chooses whether the settings page keeps running when Claude is closed. The file is attached to each release. Guide: [claude-desktop-extension.md](docs/claude-desktop-extension.md).
- **One-click deploy on Railway and Render:** buttons in the README. Both run the ready-made Docker image, `ghcr.io/s17sh70x2jfl031ag/selfhost-remote-mail-mcp`, now built for each release (amd64 and arm64).

## 0.18.1 (2026-10-15)

- **Tidier mailbox rows on the settings page:** each mailbox has one row of buttons. Test login, Check domain and Make default work right away; Mode, Signature, Rename, Server and password, and Remove open a panel below the row, one at a time. No more stack of folds and empty space.
- **Adding a mailbox keeps what you typed:** if the test fails or something is missing, the form shows your entries again (never the password) and opens Server settings, so nothing has to be typed twice.
- A clearer line at the top of the settings page, "Everything your AI can do with your email, in one place.", with two labels under it: Private, and Open source (it links to this project).

## 0.18.0 (2026-10-15)

- **Make default:** a button on the settings page picks the mailbox used for new emails and plain folder names like `INBOX`. `MAIL_DEFAULT` in the settings wins over it. Start a new chat after changing it.
- **A signature for each mailbox:** every mailbox has its own **Signature** box on the settings page, plain text or HTML. There's no shared signature any more. The one you had (`signature.html`, `signature.md` or `MAIL_SIGNATURE`) is copied to every mailbox once on update, and the old file is kept as `.old`. Asked to change your signature, the AI asks which mailbox, or all of them.
- **Mode on each mailbox:** change full, draft only or read only on the page. When adding a mailbox, you now choose the mode yourself, with nothing pre-filled. `setup --terminal` asks too.
- **Remove, with a check first:** a clear **Remove** on each mailbox added on the page shows what happens (emails stay, scheduled emails from it won't go out, apps lose it) and asks you to tick "Yes". Its name, signature and default choice are cleaned up.
- **Mailboxes live on the settings page everywhere:** the hosting and own-server guides, `render.yaml`, `docker-compose.yml` and `.env.example` no longer ask for mail variables. You set a passphrase (and, on a host, the key), then add mailboxes on the page. Variables still work for anyone who prefers them.

## 0.17.1 (2026-10-15)

- **setup leaves your own server alone:** if this server's web version already runs on the computer (for example your own systemd service on a VPS), setup and `service install` say so and change nothing, instead of moving it to another port.
- **The local pages are the right ones:** the AI on your computer only points to the settings and upload pages of the copy that shares its settings, never to another copy on the same port (like Docker).
- `service install` again picks up a changed start-at-login file. A port in use by any program counts as taken. `update` no longer starts a server you stopped. The passphrase must be in the settings file, where the background copy can read it.
- Guides: uninstalling removes the start-at-login file first, the own-server guide uses `set-passphrase` instead of `setup`, and a few leftovers from before 0.17.0 are fixed (tool count, add-ons that send, `setup --terminal`).

## 0.17.0 (2026-10-15)

- **The full version on every computer.** `setup` now asks for a passphrase, starts the server in the background, makes it start by itself when you log in (Mac and Linux), and opens your settings page at `http://localhost:8765/settings`. You add your mailbox there, the same way as on a server. Every computer now gets the settings page, the upload page, scheduled send and add-ons that work in the background. On Windows, start it by hand for now.
- **Already using it on a computer?** Run `selfhost-remote-mail-mcp service install` once. Your mailboxes and settings stay as they are, and your AI app keeps connecting the same way.
- **New `service` command:** `install`, `start`, `stop`, `restart`, `status` and `remove`. `update` restarts the background server by itself.
- **Another copy on a server?** setup asks whether another copy already uses the same mailboxes. If so, this one leaves scheduled emails and background add-ons to the other copy, so nothing happens twice (`SCHEDULED_SEND=off`, and the new `ADDON_JOBS=off`).
- **The AI on your computer** now names the local settings and upload pages, and the add-on setup links.
- `setup --terminal` still asks for a mailbox in the terminal and can keep its password in your computer's keychain.
- FAQ: **What are my server's links?** Your address on each option, and what to add at the end.

## 0.16.2 (2026-10-15)

- **Safer when two copies share one computer:** the web version and the copy your AI app starts can now change the same settings at the same moment without one undoing the other (a switch, an add-on, a name, the change list). Each save uses its own temporary file, and two copies starting for the first time can no longer each make a different secret key.

## 0.16.1 (2026-10-15)

- **Update check after an update:** the settings page could name a newest release older than the server itself, from a check saved before the update. The server now checks again right after it was updated.

## 0.16.0 (2026-10-15)

- **Calendar: change and delete events.** Your AI app can now see, add, change and delete events. Deleting is always double checked: it shows you the event and asks first. Repeating events can't be changed here, and events with guests can't be changed or deleted here, so no one gets an unexpected email.
- **Calendar: one setting for which calendars.** "Calendars to use" (names separated by commas, empty means all) now covers reading and writing. The "Calendar for new events" setting is gone: with more than one calendar, your AI app asks you which one a new event goes in.
- Add-on writers: `api.DELETE` marks a tool that deletes something.

## 0.15.3 (2026-10-15)

- **Calendar reads all your calendars:** with "Calendars to read" empty, events and free times now come from every calendar on the account, and each event says which calendar it's in. To read only some, list their names separated by commas.
- **Calendar for new events:** a new setting picks where added events go. Empty means the first calendar read. Test connection now lists the calendars it reads and where new events go.

## 0.15.2 (2026-10-15)

- **Time zones from a list:** every add-on's time zone setting (Calendar, Invoices, Follow-ups, Out of office) is now a dropdown, so a typo like "Europe/LIisbon" can't happen. A mistyped value saved earlier stays visible, marked "not a time zone", until you pick the right one.
- Add-on writers: `"choices": "timezone"` in a SETTINGS field makes it a time zone list.

## 0.15.1 (2026-10-15)

- **Test connection:** the setup pages of Calendar and Webhooks have a button that checks the connection right away: which calendar it uses and how many events are coming up, or whether your web address accepted a test message. Add-on writers get it with `api.on_test`.
- Tests: the daily send limit tests no longer fail just after midnight.

## 0.15.0 (2026-10-14)

- **Two new library add-ons** (off until you turn them on):
  - `caldav` (Calendar): your AI app sees your events, finds free times in your working hours and adds events, for CalDAV calendars (iCloud, Fastmail, Nextcloud, mailbox.org, Posteo, Zoho). It never invites anyone by itself. Not for Google Calendar or Microsoft 365.
  - `webhooks`: when new mail arrives, posts the sender, subject and date (never the email itself) to your address, signed the Standard Webhooks way, with retries for up to 3 days. For Zapier, Make, n8n or your own app.
- **For add-on writers:** `api.http` now also reaches addresses saved on the setup page, plain http to your own network (like a Docker service), and says clearly when a host can't be reached.
- The add-on extras now include `caldav`.

## 0.14.1 (2026-10-14)

- **phishing_alert catches real scams it missed:** tested on real phishing from a Spam folder, v0.14.0 let three through. Now it also lowers trust when:
  - your provider put the email in Spam or marked it as spam;
  - the sender's name pretends to be your own domain ("yourdomain.com Admin") while the email comes from elsewhere;
  - the name mixes alphabets (Russian letters inside a Latin brand name);
  - a zip file holds a program or a web page (a common way to hide a fake login page).
  It also knows a few more brands scammers copy (MetaMask, Ledger, Trust Wallet, cPanel).

## 0.14.0 (2026-10-14)

- **Three new library add-ons** (all off until you turn them on):
  - `phishing_alert`: gives each email a trust level (high, medium or low) with the main reason in one line. It checks automatically when your AI app opens an email and only speaks up when something looks wrong: failed sender checks, lookalike domains, links that hide where they go, risky files. Normal newsletter tracking links don't count.
  - `follow_ups`: *"Remind me if Sam doesn't reply in 3 days."* Lists what's due, clears itself when a real reply arrives.
  - `out_of_office`: while you're away, answers new emails once per person with your message. It skips mailing lists, robots, Bcc, spam, forged senders and old mail, never quotes the original, and keeps to 20 replies a day.
- **For add-on writers:** `api.on_read` (a short note with each email the AI opens), `api.sender_checks` (your provider's own SPF/DKIM/DMARC results, never ones a sender could fake), `api.locate`, `api.delete_draft`, and `quote=False` for `api.new_draft`.

## 0.13.0 (2026-10-14)

- **New license: AGPL-3.0.** From this version the project is under the GNU Affero General Public License v3.0 (AGPL-3.0-only) with a few additional terms in `NOTICE`: keep the author credit in the page footers, mark changed versions as changed, and don't use the project's names for your own product. Anyone who shares a changed version, or runs one for other people over the internet, must offer its source code.
- **`SOURCE_URL`:** for changed versions, the address of their source code. The page footers and the settings page link to it.
- The AI no longer gets a setup link for your own add-ons that have nothing to set up.
- **About shows more:** the license with links to the source code and the license text, who made the project (with the author's GitHub picture, loaded by your browser only when you open About), and buttons to report a problem, ask a question or suggest an idea, report a provider, share an add-on or report a security problem privately.

- **Add-on pages redesigned:** each add-on has a title, a clear **All add-ons** button at the top and bottom, and the settings tabs, so it feels part of the settings page. Short fields sit side by side on wide screens; on phones the buttons line up under each add-on.
- **Update checks can be turned on and off** with a switch under **About**.
- Opening a tab no longer hides its heading under the tab bar.
- **Light or dark, your choice:** a small button at the top right of every page switches between your device's setting (the default), light and dark. The choice is remembered in this browser for a year.

## 0.12.0 (2026-10-14)

- **A setup page for each add-on:** the Add-ons tab has a **Set up** button that opens the add-on's own page, with its on/off button and a form for the details it needs (for invoices: your business name, address, tax number, payment details, tax rate). Saved encrypted on your server and used right away. An add-on missing something shows **Needs setting up**. The settings file and host variables still work and win.
- **The AI gives you the link:** it can't turn add-ons on or type your details, but the `settings` tool lists every add-on with its setup link, and an add-on missing a detail answers with the link too.
- **For add-on writers:** a `SETTINGS` list at the top of an add-on makes its setup form; `api.setup_link()` gives the page's address.

## 0.11.0 (2026-10-14)

- **Settings page in tabs:** each tab (Mailboxes, Apps, Privacy, Devices, ...) now shows only its own section instead of one long page, and after saving a form you stay on its tab.
- **Add-ons tab:** lists every library add-on, on or off, with what it does and a link to its page. Library add-ons turn on and off with one button, right away, without a restart. Add-ons turned on in `MAIL_ADDONS` are marked as such.
- **Docs:** how to connect OpenClaw and Hermes Agent.

## 0.10.0 (2026-10-14)

- **The add-on library:** ready-made add-ons that come with the server, all off until you turn them on. `selfhost-remote-mail-mcp addons list` shows them, `addons enable <name>` and `addons disable <name>` turn one on or off. Each has its own page. The first three:
  - `calendar_invite`: attaches a calendar invite to a draft (moved from `examples/addons`; your `MAIL_ADDONS` setting keeps working). Now with event details, and long lines folded as calendar apps expect.
  - `pdf_maker`: turns text with headings, lists, tables and links into a PDF and attaches it.
  - `invoices`: numbered quotes, proformas and invoices as PDFs, with exact totals, and a list of what you made.
- **Add-on extras:** packages some library add-ons need (`fpdf2`, `tzdata`), already in the Docker image. On a computer: see each add-on's page. `update` keeps them.
- **More for add-on writers:** read emails (`api.find`, `api.message`, `api.replies_to`), make drafts (`api.new_draft`), keep encrypted data (`api.store`), run background jobs (`api.every`, `api.new_mail`), reach outside services they list (`api.http`), and, for add-ons whose job is sending, send through the normal limits (`api.send`). A file of your own replaces the library add-on of the same name.

## 0.9.0 (2026-10-14)

- **The pages in 20 languages:** English, Spanish, Portuguese (Brazil), French, German, Italian, Dutch, Polish, Swedish, Turkish, Russian, Ukrainian, Japanese, Chinese (Simplified and Traditional), Korean, Hindi, Indonesian, Vietnamese and Greek. They follow the browser; `LANGUAGE` can fix one. Missing texts fall back to English.
- **Add any language with an AI agent:** `selfhost-remote-mail-mcp translate <code>` makes the file to fill in, `translate --check <code>` checks it. Your own files win over the shipped ones.
- The AI is told to speak to the user in their own language (tool answers stay in English).

## 0.8.1 (2026-10-14)

- Docs: dropping a file in the chat is described for any AI app that can run code, with Claude as one example.

## 0.8.0 (2026-10-14)

- **Drop a file in the chat, it goes in the email:** the new `upload_link` tool gives the AI a one-time link (one file, 10 minutes, 25 MB), and its code tool uploads the file you dropped into the chat. If it can't, the AI gives you the link to pick the file yourself, with no passphrase. Works in Claude (web, desktop, phone) with code execution on, and in coding apps.
- Upload links keep only a fingerprint, go through the usual file checks, show in the Sign-ins list, and can be turned off on the settings page or with `UPLOAD_LINKS=off`.

## 0.7.0 (2026-10-14)

- **Photo size:** photos go as they are (HD), or smaller when you ask: at most 2560 pixels on the long side, at high quality, often 5 to 10 times lighter. When files are over the size limit, the AI offers to make the photos smaller instead of failing.
- **iPhone HEIC photos:** the AI asks first, then changes them to JPG (full size, location removed) or keeps them as they are.
- New dependencies: Pillow and pillow-heif (about 25 MB installed).

## 0.6.1 (2026-10-14)

- **Where to find the settings:** the login page shows the settings page link, and the `accounts` tool gives the AI the settings and upload links to share once you've connected.
- **Clearer sending choice** on the login page: not ticked, the app writes drafts and you press send; ticked, it can press send for you.
- **Connected apps** on the settings page only lists apps that finished logging in. Unfinished connection attempts (for example a wrong passphrase) are removed after an hour.
- Editing a draft keeps notes that add-ons put on it, like which attachments to leave out of the Sent copy.
- `check` and `help` describe what they do today (several mailboxes, the domain check).
- Docs: a guide to the settings page, section by section; what `check` prints; how to open the settings file; more example requests; every file the server keeps; many small corrections.

## 0.6.0 (2026-10-14)

- **Add-ons:** plug in your own features as small Python files (`MAIL_ADDONS`). An add-on can add tools, change drafts and attach files through the same checks as everything else, and keep large files out of the Sent copy. It can never send email itself. Guide: [docs/addons.md](docs/addons.md).
- Two example add-ons: `hello` (the smallest one) and `calendar_invite` (attaches an `.ics` invite to a draft).
- New command `selfhost-remote-mail-mcp addons` checks that add-ons load and lists their tools.
- New "Share an add-on" form on GitHub. Good add-ons can join the official version.

## 0.5.0 (2026-10-14)

- **Two new tools:** `settings` shows the settings an AI app may change; `change_setting` changes one of six, only when you ask: remove photo location, remove document details, update check, your signature, templates, and files on the upload page. The AI always tells you what it changed.
- **Changes by AI apps** on the settings page: every change an AI app made, for 30 days.
- The update check can now also be switched on or off by asking your AI (`UPDATE_CHECK` in the settings still wins).

## 0.4.0 (2026-10-14)

- **Remember this device:** the settings and upload pages keep a browser signed in for 90 days (on by default), even across restarts. Changing the passphrase signs every browser out.
- **Device log** on the settings page: the browsers signed in now (sign out any of them), and every sign-in of the last 7 days, including wrong passphrases and AI app logins, with device and network address. Turn it off on the page or with `DEVICE_LOG=off`.
- **Privacy for attachments:** photos lose their location, camera and dates (jpg, png, webp); Word, Excel, PowerPoint, OpenDocument and PDF files lose the author and company. On by default, with switches on the settings page (`REMOVE_PHOTO_LOCATION`, `REMOVE_DOCUMENT_DETAILS`).
- **Domain check:** a button per mailbox on the settings page (and in `check`) looks up MX, SPF, DKIM and DMARC for your own domain and says in plain words what to fix. Uses the new `dnspython` dependency.
- **New look:** a lighter purple, lime highlights and small pink details. The settings page has a section bar that stays at the top while you scroll. New icon colour.
- FAQ: opening the settings page, uploading from a phone, typing the passphrase less, a forgotten passphrase, seeing who signed in, photo location, emails in spam.

## 0.3.0 (2026-10-14)

- **Attach new files**, not only ones from other emails: from your computer (`attach_path`, computer version), small files the AI writes (`attach_content`, up to 2 MB), or the new **upload page** (`attach_upload`).
- **Upload page** at `/upload` (web version, behind your passphrase): upload a file, then tell your AI "attach the file I just uploaded" or use its name. The AI can list the waiting files to check with you first. Files are stored encrypted and deleted 1 hour after first going into a draft, or after 24 hours if never used.
- **File checks:** photos, PDFs, documents, audio, video and zips are allowed. Programs and scripts, files whose content doesn't match their name, and zips with programs inside are refused. Suspect files (macros, svg and html, archives that can't be checked) are only attached after you say yes. See [docs/attachments.md](docs/attachments.md).
- New settings: `ATTACH_MAX_MB` (25), `ATTACH_FOLDERS` (your home folder), `UPLOAD_PAGE` (on).

## 0.2.0 (2026-10-14)

- **Several mailboxes:** up to 5 (`MAX_MAILBOXES`), at any providers, from the settings file (`MAIL_2_*` ...), `setup`, or the new settings page. The older `READ_ONLY_*` settings still work.
- **A mode per mailbox:** full, draft only (never sends) or read only, enforced by the server.
- **Names for mailboxes**, like "Work". Tools accept them instead of addresses. Rename any mailbox on the settings page.
- **Per-app choices:** the login page asks which mailboxes an AI app may use; change it later or disconnect apps on the settings page.
- **Settings page** at `/settings`: add, test, rename, edit and remove mailboxes; choose mailboxes per app. Passphrase sign-in, locked-down cookie, CSRF and same-origin checks. Passwords stored encrypted (`MAIL_SECRET_KEY`).
- **Server icon:** an envelope mark for AI apps that show server icons, plus a favicon.
- Unreachable mail servers give a clear message instead of a crash.
- **Updates, opt-in:** `UPDATE_CHECK=on` shows "Update available" on the settings page and in the `accounts` tool; `selfhost-remote-mail-mcp update`; a GitHub Action for forks on hosting companies; `scripts/update.sh` for own servers. Official releases only. The settings page shows the version and recent changes.
- **Send permission per app:** "Allow sending" on the login page, off by default; change it on the settings page.
- **Checked against the MCP security guidance:** access keys now last 1 hour and are refused if issued for another server; the settings cookie uses the `__Host-` prefix on HTTPS; the login page warns when an app returns to `localhost`; line breaks in addresses or subjects are refused (header injection); PDFs are read up to 50 pages.
- **More encryption by default:** `setup` keeps mail passwords in the system keychain; mail connections use a strict TLS setting (certificate always checked, TLS 1.2 or newer); the send log is private (owner-only); HTTPS pages send HSTS.
- **Daily send limit is now per mailbox, 40 by default** (was 20 in total). The per-minute limit (3) still counts all mailboxes together.

## 0.1.0 (2026-10-14)

First public version.

- 15 tools: read, search, threads, attachments, drafts (new, reply, reply-all, forward, edit, delete), organising, contacts, templates, send now, scheduled send.
- Two ways to run: `stdio` for apps on the same computer, `serve` for web and phone apps with a passphrase login (OAuth 2.1).
- Three ways to host: your computer, Railway or Render, your own server with Docker and Caddy.
- Safety: separate sending tools, daily and per-minute limits, allowed recipients, read-only mode, a read-only second mailbox, no double sends, scheduled emails held when something is wrong, email text labelled as untrusted.
- Privacy: send log without names or subjects by default, login keys stored only as fingerprints, no telemetry.
- `setup` wizard with known providers, and `check` to test the login without sending.
- Starter files in `examples/`: five signature designs that work in light and dark mail apps, two plain signatures, and five templates (thank you, follow-up, reschedule, invoice reminder, out of office).
- Signatures get a clean plain-text copy: one line per row, links keep their address.
