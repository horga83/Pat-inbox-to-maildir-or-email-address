# Pat B2F Tools

Two small Python utilities for importing [Pat](https://getpat.io) Winlink messages into standard email workflows. Pat stores received messages as `.b2f` files; these scripts convert them into formats that any mail client can read.

---

## pat_to_maildir.py

Converts `.b2f` files from your Pat inbox into [Maildir](https://en.wikipedia.org/wiki/Maildir) format, letting you read Winlink mail in Evolution, Thunderbird, or any Maildir-aware client.

**Usage:**

```
python pat_to_maildir.py [inbox_dir] [maildir_dir]
python pat_to_maildir.py --dry-run
```

- Defaults to `~/.local/share/pat/mailbox/<CALLSIGN>/in` → `~/Maildir/new/`
- Skips files already converted (safe to run repeatedly)
- Sets each message's `time` to the original transmission date
- Passes Winlink headers through as `X-Pat-*` fields

---

## pat_to_email.py

Forwards `.b2f` messages from your Pat inbox to any email address via SMTP — useful for pushing Winlink mail into a regular inbox on a local mail server or relay.

**Usage:**

```
python pat_to_email.py [inbox_dir] --to user@example.com
python pat_to_email.py --dry-run
```

- Defaults to localhost SMTP (port 25, no auth); edit the config block at the top to change host, port, TLS, or credentials
- Subjects are prefixed with `[FROM-PAT]` for easy filtering
- Supports STARTTLS (port 587) and SMTPS (port 465)

---

## Requirements

- Python 3.9+ (stdlib only — no external packages)
- [Pat](https://getpat.io) installed and configured with your callsign

## Configuration

Edit the constants near the top of each file:

| Variable | Default | Description |
|---|---|---|
| `CALLSIGN` | `MYCALL` | Your Winlink callsign |
| `PAT_INBOX` | `~/.local/share/pat/mailbox/<CALLSIGN>/in` | Pat inbox directory |
| `MAILDIR` | `~/Maildir` | *(pat_to_maildir only)* Destination Maildir |
| `FORWARD_TO` | *(your address)* | *(pat_to_email only)* Destination email |
| `SMTP_HOST` | `localhost` | *(pat_to_email only)* SMTP server |
