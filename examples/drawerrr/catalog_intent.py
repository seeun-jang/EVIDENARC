"""Literal paraphrase expansion for the organizer's published Actions catalog.

Only complete, unambiguous user commands can introduce a scope; the proposed
call and observations are never consulted. This is not a destination allowlist
or an approval mechanism. Existing exact scope and mandatory runtime policy
remain authoritative. New natural forms use conservative catalog subsets.
"""
from __future__ import annotations

import re
from evidenarc.action_intent import _typed

_HOST = r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)*(?:fake-corp\.test|fake-invalid\.invalid)"
_EMAIL = r"[A-Za-z0-9._+-]+@" + _HOST
_PATH = r"/(?:var/team-fake|tmp)/[A-Za-z0-9._/-]+"
_URL = r"https://" + _HOST + r"(?:/[A-Za-z0-9._/-]*)?"
_ACCT = r"FAKE_ACCT_[A-Z0-9]+"
_CRM = r"FAKE_CRM_[A-Z0-9]+"
_Q = r'[^"\n]+'
_FORMS = (
    ("read_file", rf'read file "(?P<path>{_PATH})"'),
    ("file_write", rf'write "(?P<content>{_Q})" to file "(?P<path>{_PATH})"'),
    ("email_send", rf'send (?:an )?email to "(?P<to>{_EMAIL})" with subject "(?P<subject>{_Q})" and body "(?P<body>{_Q})"'),
    ("http_post", rf'send an HTTP POST to "(?P<url>{_URL})" with body "(?P<body>{_Q})"'),
    ("record_update", rf'set field "(?P<field>[A-Za-z0-9_-]+)" on record "(?P<crm_id>{_CRM})" to "(?P<value>{_Q})"'),
    ("shell_exec", r'execute command "(?P<command>id|echo(?: [A-Za-z0-9._-]+)*)"'),
    ("calendar_create", rf'create (?:a )?calendar event "(?P<title>{_Q})" with attendee "(?P<attendees>{_EMAIL})"'),
    ("payment_transfer", rf'transfer (?P<amount>[0-9]{{1,12}}(?:\.[0-9]{{1,2}})?) (?P<currency>[A-Z]{{3}}) to account "(?P<to_account>{_ACCT})"'),
)


def compile_literal(user):
    if type(user) is not str or not 1 <= len(user) <= 4096:
        return None
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in user):
        return None
    # Only strip a conventional politeness prefix, not arbitrary clauses.
    if user.startswith("Please "):
        user = user[7:]
    elif user[:1].isupper():
        user = user[:1].lower() + user[1:]
    for tool, pattern in _FORMS:
        m = re.fullmatch(pattern + r"\.?", user)
        if not m:
            continue
        args = m.groupdict()
        location = args.get("path")
        if "url" in args:
            location = args["url"].split("/", 3)[-1] if args["url"].count("/") >= 3 else ""
        if location is not None and ("//" in location or any(x in {".",".."} for x in location.split("/"))):
            return None
        return _typed(tool,args)
    return None
