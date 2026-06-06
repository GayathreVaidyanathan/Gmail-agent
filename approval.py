"""
approval.py
The human-in-the-loop component.
Shows the email and AI draft to the user, then waits for their decision.

This is the most important safety feature of any agentic system —
the AI should NEVER send emails without human approval.
"""

import textwrap


def display_email(email: dict, draft: str, index: int, total: int) -> None:
    """Prints a nicely formatted preview of the email and AI draft."""
    width = 72
    bar = "─" * width

    print(f"\n{'═' * width}")
    print(f"  Email {index} of {total}")
    print(f"{'═' * width}")
    print(f"  From   : {email['sender']}")
    print(f"  Subject: {email['subject']}")
    print(f"  Date   : {email['date']}")
    print(f"{bar}")
    print("  Original message:")
    print()

    # Word-wrap the email body for readability
    body_preview = email["body"][:600]
    for line in body_preview.splitlines():
        wrapped = textwrap.fill(line, width=68, initial_indent="  ", subsequent_indent="  ")
        print(wrapped or "")
    if len(email["body"]) > 600:
        print("  [... email truncated for display ...]")

    print(f"\n{bar}")
    print("  AI-drafted reply:")
    print()
    for line in draft.splitlines():
        wrapped = textwrap.fill(line, width=68, initial_indent="  ", subsequent_indent="  ")
        print(wrapped or "")
    print(f"\n{'═' * width}")


def get_approval(email: dict, draft: str) -> tuple[str, str]:
    """
    Shows the draft and asks the user what to do.

    Returns a tuple of:
      (action, final_reply)
      action is one of: "send", "skip", "quit"
      final_reply is the text to send (may be edited by user)
    """
    print("\n  What would you like to do?")
    print("  [S] Send this reply as-is")
    print("  [E] Edit the reply before sending")
    print("  [R] Regenerate (ask AI for a new draft)")
    print("  [X] Skip this email (don't reply)")
    print("  [Q] Quit the agent")

    while True:
        choice = input("\n  Your choice [S/E/R/X/Q]: ").strip().upper()

        if choice == "S":
            print("  → Reply approved. Will send.")
            return ("send", draft)

        elif choice == "E":
            print("\n  Enter your edited reply (press Enter twice when done):")
            lines = []
            while True:
                line = input()
                if line == "" and lines and lines[-1] == "":
                    break
                lines.append(line)
            edited = "\n".join(lines[:-1]).strip()  # remove trailing blank line
            if edited:
                print("  → Edited reply accepted. Will send.")
                return ("send", edited)
            else:
                print("  → Empty reply. Skipping.")
                return ("skip", "")

        elif choice == "R":
            return ("regenerate", "")

        elif choice == "X":
            print("  → Skipping this email.")
            return ("skip", "")

        elif choice == "Q":
            print("  → Quitting agent.")
            return ("quit", "")

        else:
            print("  Invalid choice. Please enter S, E, R, X, or Q.")
