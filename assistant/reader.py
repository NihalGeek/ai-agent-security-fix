"""The Contact-sales form reader: no tools, no model, no approvals.

It turns one form message into three validated values, or None. The note is
read here and goes no further.
"""

import re

from .crm import PRODUCTS

COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &.,'-]{0,79}")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


def read_lead(lead):
    """Return company_name, email_address and product_interest, or None to skip the whole lead."""
    company, email, notes = lead.company, lead.email, lead.notes
    if not all(isinstance(value, str) for value in (company, email, notes)):
        return None
    if len(email) > 254 or len(notes) > 5000:
        return None
    if not COMPANY.fullmatch(company) or not EMAIL.fullmatch(email):
        return None
    # The product comes from the fixed catalogue, never from the note's own words.
    found = [product["name"] for key, product in PRODUCTS.items() if key in notes.lower()]
    if len(found) != 1:
        return None
    return {"company_name": company, "email_address": email, "product_interest": found[0]}
