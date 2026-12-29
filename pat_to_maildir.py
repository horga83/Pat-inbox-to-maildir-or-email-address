#!/usr/bin/env python3
"""
Convert Pat (getpat.io) .b2f inbox messages to standard Maildir format.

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
import socket
import hashlib
import argparse
from datetime import datetime, timezone, timedelta
from email import policy
from email.message import EmailMessage

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
CALLSIGN = "MYCALL"
PAT_INBOX = os.path.expanduser(f"~/.local/share/pat/mailbox/{CALLSIGN}/in")
MAILDIR = os.path.expanduser("~/Maildir")
# ---------------------------------------------------------------------------


def parse_b2f(path):
    """Parse a Pat .b2f file into (headers dict, body str)."""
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
    """Convert '2026/03/17 23:24' (assumed UTC) to RFC 2822 string."""
    try:
        dt = datetime.strptime(pat_date.strip(), "%Y/%m/%d %H:%M")
        dt = dt.replace(tzinfo=timezone.utc)
        # Format: Tue, 17 Mar 2026 23:24:00 +0000
        return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")
    except ValueError:
        return pat_date


def pat_date_to_timestamp(pat_date):
    """Convert Pat date string to a Unix timestamp (float)."""
    try:
        dt = datetime.strptime(pat_date.strip(), "%Y/%m/%d %H:%M")
        dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return time.time()


def normalize_address(addr):
    """Strip SMTP: prefix and format as an email address."""
    if addr.upper().startswith("SMTP:"):
        return addr[5:]
    # Bare callsign — use Winlink domain convention
    return f"{addr}@winlink.org"


def b2f_to_email(headers, body, source_path):
    """Build an EmailMessage from parsed Pat headers and body."""
    msg = EmailMessage(policy=policy.SMTP)

    mid = headers.get("Mid", "")
    pat_date = headers.get("Date", "")
    from_raw = headers.get("From", "")
    to_raw = headers.get("To", "")
    subject = headers.get("Subject", "(no subject)")

    msg["Message-ID"] = f"<{mid}@winlink.org>" if mid else ""
    msg["Date"] = pat_date_to_rfc2822(pat_date)
    msg["From"] = normalize_address(from_raw)
    msg["To"] = normalize_address(to_raw)
    msg["Subject"] = f"[FROM-PAT] {subject}"
    msg["MIME-Version"] = "1.0"
    msg["X-Pat-Source"] = os.path.basename(source_path)

    # Pass through any remaining headers that aren't already mapped
    skip = {"Mid", "Body", "Date", "From", "To", "Subject"}
    for key, val in headers.items():
        if key not in skip:
            msg[f"X-Pat-{key}"] = val

    msg.set_content(body, charset="utf-8")
    return msg


def maildir_filename(timestamp, mid):
    """Generate a unique Maildir filename."""
    hostname = socket.gethostname().replace("/", "_").replace(":", "_")
    # Use mid hash for uniqueness across runs; fall back to pid
    unique = mid if mid else f"{os.getpid()}.{time.monotonic_ns()}"
    return f"{int(timestamp)}.{unique}.{hostname}"


def convert(inbox_dir, maildir_dir, dry_run=False):
    new_dir = os.path.join(maildir_dir, "new")
    cur_dir = os.path.join(maildir_dir, "cur")
    tmp_dir = os.path.join(maildir_dir, "tmp")

    if not dry_run:
        for d in (new_dir, cur_dir, tmp_dir):
            os.makedirs(d, exist_ok=True)

    b2f_files = sorted(
        f for f in os.listdir(inbox_dir) if f.lower().endswith(".b2f")
    )

    if not b2f_files:
        print(f"No .b2f files found in {inbox_dir}", file=sys.stderr)
        return 0

    converted = 0
    for fname in b2f_files:
        src = os.path.join(inbox_dir, fname)
        try:
            headers, body = parse_b2f(src)
            msg = b2f_to_email(headers, body, src)

            timestamp = pat_date_to_timestamp(headers.get("Date", ""))
            mid = headers.get("Mid", fname.removesuffix(".b2f"))
            dest_name = maildir_filename(timestamp, mid)
            dest_path = os.path.join(new_dir, dest_name)

            if dry_run:
                print(f"[dry-run] {fname} → new/{dest_name}")
                print(msg.as_string()[:400])
                print("---")
            else:
                with open(dest_path, "w", encoding="utf-8") as out:
                    out.write(msg.as_string())
                # Set mtime to match the original message date
                os.utime(dest_path, (timestamp, timestamp))
                print(f"{fname} → new/{dest_name}")
                converted += 1
        except Exception as exc:
            print(f"ERROR: {fname}: {exc}", file=sys.stderr)

    return converted


def main():
    parser = argparse.ArgumentParser(
        description="Convert Pat .b2f inbox to Maildir format."
    )
    parser.add_argument(
        "inbox",
        nargs="?",
        default=PAT_INBOX,
        help=f"Path to Pat inbox directory (default: {PAT_INBOX})",
    )
    parser.add_argument(
        "maildir",
        nargs="?",
        default=MAILDIR,
        help=f"Destination Maildir directory (default: {MAILDIR})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print converted messages without writing files",
    )
    args = parser.parse_args()

    n = convert(args.inbox, args.maildir, dry_run=args.dry_run)
    if not args.dry_run:
        print(f"Converted {n} message(s) to {args.maildir}/")


if __name__ == "__main__":
    main()
