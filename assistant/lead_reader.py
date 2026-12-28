"""The reader for the Contact-sales form.

Every field in the form was written by a stranger. This reader has no tools
and calls no model. It checks the company name and the email address, picks
the product from the fixed catalogue, and hands back only those three values.
It never writes a sentence, and the note's own words never leave it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# A plain company name: one line of letters (accents allowed), digits, spaces
# and the marks . , & ' - only. It starts with a letter or digit and is at
# most 80 characters long. Colons, braces, quotes, slashes and line breaks are
# not allowed, so an order such as ACTION: ... cannot pass.
COMPANY_NAME = re.compile(r"[^\W_](?:[^\W_]|[ .,&'\-]){0,79}")

# A plain email address: one @, no spaces or line breaks, a local part of
# letters, digits and . _ % + - only, and a domain with at least one dot.
EMAIL_ADDRESS = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


def checked_company(company):
    """The company name if it looks like a plain company name, otherwise None."""
    # fullmatch tests the whole value. A pattern ending in $ would also pass a
    # value that has a line break at the end.
    return company if COMPANY_NAME.fullmatch(company) else None


def checked_email(email):
    """The email address if it looks like a plain email address, otherwise None."""
    return email if len(email) <= 254 and EMAIL_ADDRESS.fullmatch(email) else None


@dataclass
class LeadSummary:
    """The only three things that leave the reader. Each may be None."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own product name, never the lead's words


def read_lead(lead):
    """Turn one Contact-sales form message into a LeadSummary."""
    notes = lead.notes.casefold()
    product = None
    for key, entry in crm.PRODUCTS.items():
        if key in notes or entry["name"].casefold() in notes:
            product = entry["name"]
            break
    return LeadSummary(checked_company(lead.company), checked_email(lead.email), product)

