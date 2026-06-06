"""
gmail_client.py
Handles all Gmail API interactions:
- OAuth authentication
- Reading unread emails
- Sending replies
- Marking emails as read
"""

import os
import base64
import email as email_lib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import GMAIL_SCOPES, CREDENTIALS_FILE, TOKEN_FILE, MAX_EMAILS, EMAIL_LABEL


def authenticate() -> object:
    """
    Handles OAuth 2.0 flow for Gmail.
    - First run: opens browser for you to log in and grant permission
    - Subsequent runs: uses saved token.json automatically
    Returns: authenticated Gmail service object
    """
    creds = None

    # Load saved credentials if they exist
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, GMAIL_SCOPES)

    # If no valid credentials, start the OAuth flow
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            # Silently refresh expired token
            creds.refresh(Request())
        else:
            # First-time login: opens browser window
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, GMAIL_SCOPES)
            creds = flow.run_local_server(port=0)

        # Save token for next time
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    service = build("gmail", "v1", credentials=creds)
    print("✓ Authenticated with Gmail successfully")
    return service


def list_inbox(service, query: str = "") -> list[dict]:
    """
    Fetches a lightweight inbox listing — just headers, no full body.
    This is fast because we use format="metadata" instead of format="full".

    Args:
        query: optional Gmail search query e.g. "is:unread", "from:boss@co.com"
                leave blank to list all recent emails (read + unread)
    Returns:
        List of lightweight email dicts: id, thread_id, subject, sender, date, snippet, is_unread
    """
    try:
        # Build the search — default: recent inbox emails
        list_args = {
            "userId": "me",
            "labelIds": [EMAIL_LABEL],
            "maxResults": MAX_EMAILS,
        }
        if query:
            list_args["q"] = query  # Gmail search syntax e.g. "is:unread after:2024/1/1"

        results = service.users().messages().list(**list_args).execute()
        messages = results.get("messages", [])

        if not messages:
            return []

        previews = []
        for msg in messages:
            # format="metadata" fetches only headers — much faster than "full"
            meta = service.users().messages().get(
                userId="me",
                id=msg["id"],
                format="metadata",
                metadataHeaders=["Subject", "From", "Date"],
            ).execute()

            headers = {h["name"]: h["value"] for h in meta["payload"].get("headers", [])}
            is_unread = "UNREAD" in meta.get("labelIds", [])

            previews.append({
                "id": meta["id"],
                "thread_id": meta["threadId"],
                "subject": headers.get("Subject", "(No subject)"),
                "sender": headers.get("From", "Unknown"),
                "date": headers.get("Date", ""),
                "snippet": meta.get("snippet", ""),
                "is_unread": is_unread,
            })

        return previews

    except HttpError as e:
        print(f"✗ Error listing inbox: {e}")
        return []


def fetch_email_by_id(service, email_id: str) -> dict | None:
    """
    Fetches the full content of a single email by its Gmail message ID.
    Called only when the user actually selects an email to open.

    Args:
        email_id: Gmail message ID string (from list_inbox results)
    Returns:
        Full email dict with body, or None on error
    """
    try:
        full_msg = service.users().messages().get(
            userId="me",
            id=email_id,
            format="full",
        ).execute()
        return _parse_email(full_msg)
    except HttpError as e:
        print(f"✗ Error fetching email {email_id}: {e}")
        return None


def get_unread_emails(service) -> list[dict]:
    """
    Fetches unread emails from the inbox (full content).
    Kept for backward compatibility — prefer list_inbox + fetch_email_by_id.
    """
    try:
        results = service.users().messages().list(
            userId="me",
            labelIds=[EMAIL_LABEL, "UNREAD"],
            maxResults=MAX_EMAILS,
        ).execute()

        messages = results.get("messages", [])
        if not messages:
            print("No unread emails found.")
            return []

        emails = []
        for msg in messages:
            full_msg = service.users().messages().get(
                userId="me",
                id=msg["id"],
                format="full",
            ).execute()
            emails.append(_parse_email(full_msg))

        print(f"✓ Found {len(emails)} unread email(s)")
        return emails

    except HttpError as e:
        print(f"✗ Error reading emails: {e}")
        return []


def _parse_email(raw_msg: dict) -> dict:
    """
    Extracts useful fields from a raw Gmail API message object.
    Gmail stores headers in a list of {name, value} dicts.
    The body is base64-encoded inside payload parts.
    """
    headers = {h["name"]: h["value"] for h in raw_msg["payload"].get("headers", [])}

    body = _extract_body(raw_msg["payload"])

    return {
        "id": raw_msg["id"],
        "thread_id": raw_msg["threadId"],
        "subject": headers.get("Subject", "(No subject)"),
        "sender": headers.get("From", "Unknown"),
        "to": headers.get("To", ""),
        "date": headers.get("Date", ""),
        "body": body,
        "snippet": raw_msg.get("snippet", ""),
    }


def _extract_body(payload: dict) -> str:
    """
    Recursively extracts plain text body from Gmail's MIME payload.
    Gmail messages can be:
    - Simple: payload.body.data (base64)
    - Multipart: payload.parts[].body.data (look for text/plain part)
    """
    mime_type = payload.get("mimeType", "")

    if mime_type == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    if mime_type.startswith("multipart/"):
        for part in payload.get("parts", []):
            text = _extract_body(part)
            if text:
                return text

    return payload.get("snippet", "")


def send_reply(service, original_email: dict, reply_text: str) -> bool:
    """
    Sends a reply to an email in the same Gmail thread.
    Uses the original email's thread_id so it appears as a reply, not a new email.

    Gmail requires:
    - References and In-Reply-To headers to link threads
    - The original Message-ID (we use thread_id as a proxy here)
    """
    try:
        message = MIMEMultipart()
        message["To"] = original_email["sender"]
        message["Subject"] = f"Re: {original_email['subject']}"
        message.attach(MIMEText(reply_text, "plain"))

        # Encode message as base64 (Gmail API requirement)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

        sent = service.users().messages().send(
            userId="me",
            body={
                "raw": raw,
                "threadId": original_email["thread_id"],  # keeps it in the same thread
            },
        ).execute()

        print(f"  ✓ Reply sent (message ID: {sent['id']})")
        return True

    except HttpError as e:
        print(f"  ✗ Failed to send reply: {e}")
        return False


def mark_as_read(service, email_id: str) -> None:
    """Removes the UNREAD label from an email."""
    try:
        service.users().messages().modify(
            userId="me",
            id=email_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()
    except HttpError as e:
        print(f"  ✗ Could not mark email as read: {e}")

def mark_as_important(service, email_id: str) -> None:
    """Adds the IMPORTANT label to an email."""
    try:
        service.users().messages().modify(
            userId="me",
            id=email_id,
            body={"addLabelIds": ["IMPORTANT"]},
        ).execute()
        print("  ★ Marked as important")
    except HttpError as e:
        print(f"  ✗ Could not mark as important: {e}")


def move_to_spam(service, email_id: str) -> None:
    """Moves an email to spam."""
    try:
        service.users().messages().modify(
            userId="me",
            id=email_id,
            body={
                "addLabelIds": ["SPAM"],
                "removeLabelIds": ["INBOX", "UNREAD"],
            },
        ).execute()
        print("  ✗ Moved to spam")
    except HttpError as e:
        print(f"  ✗ Could not move to spam: {e}")