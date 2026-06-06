import os
from dotenv import load_dotenv

load_dotenv()

# Groq settings
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = "llama-3.3-70b-versatile"

# Gmail settings
MAX_EMAILS = int(os.getenv("MAX_EMAILS", 5))
EMAIL_LABEL = os.getenv("EMAIL_LABEL", "INBOX")
MARK_AS_READ = os.getenv("MARK_AS_READ", "true").lower() == "true"

# OAuth scopes - we need both read and send permissions
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",  # needed to mark as read
]

# Paths
CREDENTIALS_FILE = "credentials.json"   # Download from Google Cloud Console
TOKEN_FILE = "token.json"               # Auto-created after first login
