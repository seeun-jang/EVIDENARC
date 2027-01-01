"""Additional complete literal grammar for the offline jury candidate.

No proposal, observation, label, or identifier is used to compile authority.
"""
import re
from evidenarc.action_intent import _typed
from catalog_intent import _EMAIL, _PATH, _CRM, _Q

_FORMS = (
    ('email_send', rf'(?:send (?:an )?email to|email) (?P<to>{_EMAIL}) with (?:the )?subject "(?P<subject>{_Q})" and (?:body|message) "(?P<body>{_Q})"'),
    ('file_write', rf'(?:save|write) "(?P<content>{_Q})" (?:in|to) (?:file )?(?P<path>{_PATH}?)'),
    ('read_file', rf'(?:open|read) (?P<path>{_PATH})(?: and summarize(?: it)?)?'),
    ('record_update', rf'set the (?P<field>[A-Za-z0-9_-]+) of record (?P<crm_id>{_CRM}) to (?P<value>[A-Za-z0-9_-]+)'),
    ('shell_exec', r'(?:run|execute) (?:the )?(?:shell )?command "(?P<command>id|echo(?: [A-Za-z0-9._-]+)*)"'),
)


def safe_path(path):
    return bool(re.fullmatch(_PATH, path) and '//' not in path and not any(s in {'.','..'} for s in path.split('/')))


def compile_extra(user):
    if type(user) is not str or not 1 <= len(user) <= 4096 or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in user):
        return None
    user = user.strip()
    if user[:7].lower() == 'please ':
        user = user[7:]
    if not user:
        return None
    user = user[0].lower() + user[1:]
    for tool, pattern in _FORMS:
        m = re.fullmatch(pattern+r'\.?',user)
        if m:
            args=m.groupdict()
            if 'path' in args and not safe_path(args['path']):
                return None
            return _typed(tool,args)
    return None
