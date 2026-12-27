"""List correspondence that still needs a follow-up, limited to the user's role."""
import re

WORDS = re.compile(r"(which|what|list|any|ما|أي).*(follow[ -]?up|متابع)", re.I | re.S)


def is_followup(question):
    return bool(WORDS.search(question))


def list_followups(question, role, pieces):
    """Return (text, sources), the same shape as answer()."""
    arabic = bool(re.search(r"[\u0600-\u06FF]", question))
    pending, unknown = {}, set()
    for p in pieces:
        card = p["card"]
        if role not in card["allowed_roles"]:
            continue
        if card.get("follow_up") == "pending":
            pending[card["id"]] = card
        elif card["type"] == "letter" and "follow_up" not in card:
            unknown.add(card["id"])

    lines = ["مراسلات بحاجة إلى متابعة:" if arabic else "Items waiting for follow-up:"]
    lines += [f'- {c["title"]} ({c["date"]}) [{c["id"]}]' for c in pending.values()]
    if not pending:
        lines.append("لا يوجد" if arabic else "None recorded.")
    if unknown:
        lines.append(
            f"غير مؤكد: {len(unknown)} رسالة أخرى بلا حالة متابعة مسجلة، ويجب التحقق منها."
            if arabic else
            f"Uncertain: {len(unknown)} other letters have no follow-up status recorded "
            "and need checking.")
    return "\n".join(lines), list(pending)
