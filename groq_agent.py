from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL

client = Groq(api_key=GROQ_API_KEY)

CLASSIFY_PROMPT = """You are an email classifier. Classify the email into exactly one category:

PERSONAL    - Real people expecting a reply (colleagues, friends, mentors, recruiters, professors)
ACADEMIC    - Educational/tech platforms (NPTEL, Coursera, Kaggle, GitHub, Stack Overflow, universities). Important but no reply needed.
PROMOTIONAL - Marketing, offers, discounts, sales, newsletters, product launches
SPAM        - Phishing, scams, irrelevant bulk mail

Reply with ONLY one word: PERSONAL, ACADEMIC, PROMOTIONAL, or SPAM."""


def classify_email(email: dict) -> str:
    prompt = f"""From: {email['sender']}
Subject: {email['subject']}
Snippet: {email['snippet']}
Body (first 500 chars): {email['body'][:500]}"""

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": CLASSIFY_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=10,
        )
        result = response.choices[0].message.content.strip().upper()
        if result not in ("PERSONAL", "ACADEMIC", "PROMOTIONAL", "SPAM"):
            return "PERSONAL"
        return result
    except Exception:
        return "PERSONAL"


REPLY_PROMPT = """You are a helpful email assistant. Draft professional, concise email replies.

Guidelines:
- Match the tone of the original email
- Keep replies concise, no filler
- Do NOT include a subject line, just the body
- If info is missing to reply properly, draft a reply asking for it
"""


def generate_reply(email: dict) -> str:
    prompt = f"""Draft a reply to this email:

From: {email['sender']}
Subject: {email['subject']}
Date: {email['date']}

Body:
{email['body'][:3000]}

Reply (body only, no subject):"""

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": REPLY_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=500,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"[ERROR generating reply: {e}]"


SUMMARIZE_PROMPT = """You are an email summarizer. Produce a short clear summary.

Format exactly like this:
TOPIC: [one line — what this email is about]
KEY POINTS:
- [point 1]
- [point 2]
- [point 3 if needed]
ACTION: [what the reader should do, or "No action needed"]"""


def summarize_email(email: dict) -> str:
    prompt = f"""Summarize this email:

From: {email['sender']}
Subject: {email['subject']}

Body:
{email['body'][:3000]}"""

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": SUMMARIZE_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=300,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"[ERROR summarizing: {e}]"