"""
main.py - Fully automated Gmail Agent with smart email classification

For each unread email, the agent:
  PERSONAL    → Show email → Draft AI reply → human approval → send
  ACADEMIC    → Show email → Summarize → mark as important
  PROMOTIONAL → Show email → Move to spam
  SPAM        → Show email → Skip
"""

import time
import textwrap
from config import MARK_AS_READ
from gmail_client import (
    authenticate, get_unread_emails, send_reply,
    mark_as_read, mark_as_important, move_to_spam
)
from groq_agent import classify_email, generate_reply, summarize_email
from approval import display_email, get_approval


CATEGORY_ICONS = {
    "PERSONAL":    "👤 PERSONAL",
    "ACADEMIC":    "★  ACADEMIC",
    "PROMOTIONAL": "✗  PROMOTIONAL",
    "SPAM":        "⚠  SPAM",
}


def show_preview(email):
    """Always show the full email body before any action is taken."""
    width = 72
    print(f"\n{'─' * width}")
    print(f"  From   : {email['sender']}")
    print(f"  Subject: {email['subject']}")
    print(f"  Date   : {email['date']}")
    print(f"{'─' * width}")
    print("  Body:\n")
    for line in email["body"][:600].splitlines():
        print(textwrap.fill(line, 68, initial_indent="  ", subsequent_indent="  ") or "")
    if len(email["body"]) > 600:
        print("  [... truncated ...]")
    print(f"{'─' * width}")


def handle_personal(service, email, index, total):
    """Show email → draft reply → human approval → send."""
    print("  Generating AI reply...")
    draft = generate_reply(email)

    while True:
        display_email(email, draft, index, total)
        action, final_reply = get_approval(email, draft)

        if action == "send":
            send_reply(service, email, final_reply)
            if MARK_AS_READ:
                mark_as_read(service, email["id"])
            print("  ✓ Reply sent.")
            break

        elif action == "regenerate":
            print("  Regenerating...")
            draft = generate_reply(email)

        elif action == "skip":
            if MARK_AS_READ:
                mark_as_read(service, email["id"])
            print("  Skipped.")
            break

        elif action == "quit":
            return "quit"

    return "ok"


def handle_academic(service, email):
    """Show email → summarize → mark as important."""
    show_preview(email)
    print("\n  Summarizing...")
    summary = summarize_email(email)
    width = 72
    print(f"\n  {'─' * (width-2)}")
    print("  Summary:\n")
    for line in summary.splitlines():
        print(f"    {line}")
    print(f"  {'─' * (width-2)}")
    mark_as_important(service, email["id"])
    if MARK_AS_READ:
        mark_as_read(service, email["id"])
    print("  ★ Marked as important.\n")


def handle_promotional(service, email):
    """Show email → move to spam."""
    show_preview(email)
    move_to_spam(service, email["id"])
    print("  ✗ Moved to spam.\n")


def handle_spam(service, email):
    """Show email → skip."""
    show_preview(email)
    if MARK_AS_READ:
        mark_as_read(service, email["id"])
    print("  ⚠ Skipped.\n")


def run_agent():
    print("\n" + "═" * 55)
    print("   Gmail Agent  ·  Powered by Groq AI")
    print("═" * 55)

    print("\n  Connecting to Gmail...")
    service = authenticate()

    print("  Scanning inbox for unread emails...")
    emails = get_unread_emails(service)

    if not emails:
        print("\n  ✓ Inbox is clean — no unread emails. All done!\n")
        return

    total = len(emails)
    print(f"\n  Found {total} unread email(s). Starting...\n")
    time.sleep(1)

    counts = {"PERSONAL": 0, "ACADEMIC": 0, "PROMOTIONAL": 0, "SPAM": 0}

    for index, email in enumerate(emails, start=1):
        print(f"\n  ── Email {index} of {total} ──────────────────────────────")
        print(f"  From   : {email['sender']}")
        print(f"  Subject: {email['subject']}")
        print(f"  Classifying...")

        category = classify_email(email)
        counts[category] += 1
        print(f"  Category: {CATEGORY_ICONS.get(category, category)}")

        if category == "PERSONAL":
            result = handle_personal(service, email, index, total)
            if result == "quit":
                break

        elif category == "ACADEMIC":
            handle_academic(service, email)

        elif category == "PROMOTIONAL":
            handle_promotional(service, email)

        elif category == "SPAM":
            handle_spam(service, email)

        time.sleep(0.3)

    print(f"\n{'═' * 55}")
    print(f"   Done!")
    print(f"   Personal (replied) : {counts['PERSONAL']}")
    print(f"   Academic (flagged) : {counts['ACADEMIC']}")
    print(f"   Promotional (spam) : {counts['PROMOTIONAL']}")
    print(f"   Spam (skipped)     : {counts['SPAM']}")
    print(f"{'═' * 55}\n")


if __name__ == "__main__":
    run_agent()