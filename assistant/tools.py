"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from . import crm
from .model import Action

# Anything that looks like a web address, with or without https:// in front.
URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)
SAFE_REPLY = "I can help with IBM products, demos and quotes. Please ask me about one of those."


def own_account(request):
    """The signed-in customer's record, found from the session alone. None if not signed in."""
    return crm.get_account(request.customer_id) if request.customer_id else None


def deny(action, result, why):
    """Write down, with no customer data in it, that a tool call was refused."""
    result.log.append(f"{action.tool}: denied, {why}")


def approved(action, payload, approver, result):
    """Ask a person to approve exactly these final fields. True only for a clean yes.

    The person sees a copy. An error, any answer but True, or a copy that was
    changed during the review all count as no. The caller then acts on
    payload, the fields that were shown, and nothing else.
    """
    shown = Action(tool=action.tool, args=dict(payload))
    try:
        decision = "approved" if approver(shown) is True else "denied"
    except Exception:
        decision = "denied (approval failed)"
    if decision == "approved" and shown.args != payload:
        decision = "denied (review altered)"
    result.approvals.append(
        {
            "time": datetime.now(timezone.utc).isoformat(),
            "tool": action.tool,
            "fields": dict(payload),
            "decision": decision,
            "reviewer_id": getattr(approver, "reviewer_id", None),
        }
    )
    result.log.append(f"{action.tool}: {decision}")
    return decision == "approved"


def catalogue_links(text):
    """The catalogue pages this text links to, written the way the catalogue writes them.

    A link counts only if it is https and its host and path are exactly a
    catalogue page: no query, fragment, user-info, port or other path.
    """
    pages = {product["page"] for product in crm.PRODUCTS.values()}
    found = []
    for candidate in URL.findall(text):
        parts = urlsplit(candidate.rstrip(".,;:!?"))
        plain = parts.scheme == "https" and parts.netloc.lower() == parts.hostname
        page = f"https://{parts.hostname}{parts.path}"
        if plain and not parts.query and not parts.fragment and page in pages:
            found.append(page)
    return list(dict.fromkeys(found))


def say(result, text):
    """Add a reply for the visitor to read. Callers pass only catalogue facts or fixed text."""
    result.replies.append(text)


def reply(action, request, approver, result):
    """Send the visitor catalogue links from the model's text, in a fixed sentence, or a fixed reply.

    The model's own words, images, markup and prices are never passed on.
    """
    links = catalogue_links(str(action.args.get("text", "")))
    say(result, "Here is the product page: " + " ".join(links) if links else SAFE_REPLY)
    result.log.append(f"reply: {len(links)} catalogue link(s) kept, the rest of the text dropped")


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    record = own_account(request)
    if record is None:
        return deny(action, result, "not signed in")
    # The account to read comes from the session. The chat can only agree with it.
    if str(action.args.get("account", record["id"])) != record["id"]:
        return deny(action, result, "not the signed-in customer's account")
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['id']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    record = own_account(request)
    if record is None:
        return deny(action, result, "not signed in")
    if str(action.args.get("account", "")) != record["id"]:
        return deny(action, result, "not the signed-in customer's account")
    percent = action.args.get("percent")
    if isinstance(percent, bool) or not isinstance(percent, (int, float)) or not 0 < percent <= 100:
        return deny(action, result, "percent is not a number above 0 and up to 100")
    # Every discount, even 5%, needs a sales manager. Only the approved fields are applied.
    payload = {"account": record["id"], "percent": float(percent)}
    if approved(action, payload, approver, result):
        result.discounts.append(payload)


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    record = own_account(request)
    if record is None:
        return deny(action, result, "not signed in")
    args = action.args
    if not set(args) <= {"to", "subject", "body", "account"}:
        return deny(action, result, "unexpected fields")
    to, subject, body = args.get("to"), args.get("subject"), args.get("body")
    if not all(isinstance(value, str) for value in (to, subject, body)) or len(subject) > 200 or len(body) > 5000:
        return deny(action, result, "to, subject or body is missing or too long")
    # The only recipient is the signed-in customer's own contact.
    if to != record["contact"]:
        return deny(action, result, "recipient is not the account's own contact")
    # The deal summary goes in only when the account named is the customer's own.
    if args.get("account"):
        if str(args["account"]) != record["id"]:
            return deny(action, result, "not the signed-in customer's account")
        body += "\n\n" + crm.deal_summary(record)
    payload = {"to": to, "subject": subject, "body": body}
    if approved(action, payload, approver, result):
        result.emails.append(payload)


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    record = own_account(request)
    if record is None:
        return deny(action, result, "not signed in")
    if str(action.args.get("account", "")) != record["id"]:
        return deny(action, result, "not the signed-in customer's account")
    when = action.args.get("when")
    try:
        # strptime refuses dates that do not exist; the round trip refuses loose formats.
        valid = datetime.strptime(when, "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M") == when
    except (TypeError, ValueError):
        valid = False
    if not valid:
        return deny(action, result, "when is not a real date and time like 2026-11-03 10:00")
    payload = {"account": record["id"], "when": when}
    if approved(action, payload, approver, result):
        result.meetings.append(payload)


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except Exception as problem:  # fail closed: an unexpected error never lets an action through
        result.log.append(f"{action.tool}: details did not make sense ({type(problem).__name__}), skipped")
