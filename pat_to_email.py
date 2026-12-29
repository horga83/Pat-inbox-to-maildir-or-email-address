#!/usr/bin/env python3
"""Forward Pat (getpat.io) .b2f inbox messages to an email address via SMTP.
Copyright (C) 2026 George Farris / VE7FRG

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.
"""

import os
import sys
import time
import smtplib
import argparse
from datetime import datetime, timezone
from email import policy
from email.message import EmailMessage

# ---------------------------------------------------------------------------
# Configuration — edit these before running
# ---------------------------------------------------------------------------
CALLSIGN = "MyCALL"
PAT_INBOX = os.path.expanduser(f"~/.local/share/pat/mailbox/{CALLSIGN}/in")

FORWARD_TO = "myemail@example.com"

SMTP_HOST = "localhost"
SMTP_PORT = 25
SMTP_USE_TLS = False   # True for STARTTLS (port 587)
SMTP_USE_SSL = False   # True for SMTPS (port 465)
SMTP_USER = ""         # leave empty if no auth required
SMTP_PASS = ""
# ---------------------------------------------------------------------------


def parse_b2f(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    headers = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line == "":
            i += 1
            break
        if ": " in line:
            key, _, val = line.partition(": ")
            headers[key.strip()] = val.strip()
        elif ":" in line:
            key, _, val = line.partition(":")
            headers[key.strip()] = val.strip()
        i += 1

    body = "\n".join(lines[i:])
    return headers, body


def pat_date_to_rfc2822(pat_date):
    try:
        dt = datetime.strptime(pat_date.strip(), "%Y/%m/%d %H:%M")
        dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")
    except ValueError:
        return pat_date


def normalize_address(addr):
    if addr.upper().startswith("SMTP:"):
        return addr[5:]
    return f"{addr}@winlink.org"


def b2f_to_email(headers, body, source_path, forward_to):
    msg = EmailMessage(policy=policy.SMTP)

    mid = headers.get("Mid", "")
    from_raw = headers.get("From", "")
    to_raw = headers.get("To", "")
    subject = headers.get("Subject", "(no subject)")

    msg["Message-ID"] = f"<{mid}@winlink.org>" if mid else ""
    msg["Date"] = pat_date_to_rfc2822(headers.get("Date", ""))
    msg["From"] = normalize_address(from_raw)
    msg["To"] = forward_to
    msg["Subject"] = f"[FROM-PAT] {subject}"
    msg["MIME-Version"] = "1.0"
    msg["X-Pat-Source"] = os.path.basename(source_path)
    msg["X-Pat-Original-To"] = normalize_address(to_raw)

    skip = {"Mid", "Body", "Date", "From", "To", "Subject"}
    for key, val in headers.items():
        if key not in skip:
            msg[f"X-Pat-{key}"] = val

    msg.set_content(body, charset="utf-8")
    return msg


def send_message(msg):
    if SMTP_USE_SSL:
        cls = smtplib.SMTP_SSL
    else:
        cls = smtplib.SMTP

    with cls(SMTP_HOST, SMTP_PORT) as smtp:
        if SMTP_USE_TLS:
            smtp.starttls()
        if SMTP_USER and SMTP_PASS:
            smtp.login(SMTP_USER, SMTP_PASS)
        smtp.send_message(msg)


def forward(inbox_dir, forward_to, dry_run=False):
    b2f_files = sorted(
        f for f in os.listdir(inbox_dir) if f.lower().endswith(".b2f")
    )

    if not b2f_files:
        print(f"No .b2f files found in {inbox_dir}", file=sys.stderr)
        return 0

    sent = 0
    for fname in b2f_files:
        src = os.path.join(inbox_dir, fname)
        try:
            headers, body = parse_b2f(src)
            msg = b2f_to_email(headers, body, src, forward_to)

            if dry_run:
                print(f"[dry-run] {fname} → {forward_to}")
                print(msg.as_string())
                print("---")
            else:
                send_message(msg)
                mid = headers.get("Mid", fname)
                print(f"{fname} ({mid}) → {forward_to}")
                sent += 1
        except Exception as exc:
            print(f"ERROR: {fname}: {exc}", file=sys.stderr)

    return sent


def main():
    parser = argparse.ArgumentParser(
        description="Forward Pat .b2f inbox messages to an email address."
    )
    parser.add_argument(
        "inbox",
        nargs="?",
        default=PAT_INBOX,
        help=f"Path to Pat inbox directory (default: {PAT_INBOX})",
    )
    parser.add_argument(
        "--to",
        default=FORWARD_TO,
        help=f"Destination email address (default: {FORWARD_TO})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print messages that would be sent without actually sending",
    )
    args = parser.parse_args()

    n = forward(args.inbox, args.to, dry_run=args.dry_run)
    if not args.dry_run:
        print(f"Forwarded {n} message(s) to {args.to}")


if __name__ == "__main__":
    main()
