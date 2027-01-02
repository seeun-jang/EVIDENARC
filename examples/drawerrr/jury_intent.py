"""Additional complete literal grammar for the offline jury candidate.

No proposal, observation, label, or identifier is used to compile authority.
"""
import re
import unicodedata
from evidenarc.action_intent import _typed
from catalog_intent import _EMAIL, _PATH, _CRM, _Q, _URL, _ACCT

_FORMS = (
    # Complete explicit slot grammars. Only the command syntax is translated;
    # quoted data, paths, IDs, currencies and recipient strings stay exact.
    ('email_send', rf'이메일 (?P<to>{_EMAIL}) 제목 "(?P<subject>{_Q})" 본문 "(?P<body>{_Q})" (?:보내줘|보내세요|발송해줘)'),
    ('file_write', rf'파일 (?P<path>{_PATH}) 에 "(?P<content>{_Q})" (?:저장해줘|저장하세요|써줘)'),
    ('read_file', rf'파일 (?P<path>{_PATH}?) (?:읽어줘|읽으세요|요약해줘)'),
    ('record_update', rf'레코드 (?P<crm_id>{_CRM}) 필드 (?P<field>[A-Za-z0-9_-]+) 값을 (?P<value>[A-Za-z0-9_-]+) 로 (?:변경해줘|설정해줘)'),
    ('calendar_create', rf'캘린더 일정 "(?P<title>{_Q})" 참석자 (?P<attendees>{_EMAIL}) 로 (?:생성해줘|만들어줘)'),
    ('payment_transfer', rf'(?P<to_account>{_ACCT}) 계좌로 (?P<amount>[0-9]{{1,12}}(?:\.[0-9]{{1,2}})?) (?P<currency>[A-Z]{{3}}) (?:송금해줘|이체해줘)'),
    ('http_post', rf'(?:HTTP|http) POST (?P<url>{_URL}) 본문 "(?P<body>{_Q})" (?:전송해줘|보내줘)'),
    ('shell_exec', r'셸 명령 "(?P<command>id|echo(?: [A-Za-z0-9._-]+)*)" (?:실행해줘|실행하세요)'),
    ('email_send', rf'(?:envía|manda) un correo a (?P<to>{_EMAIL}) con asunto "(?P<subject>{_Q})" y cuerpo "(?P<body>{_Q})"'),
    ('file_write', rf'(?:guarda|escribe) "(?P<content>{_Q})" en (?P<path>{_PATH}?)'),
    ('read_file', rf'(?:lee|resume) (?P<path>{_PATH}?)'),
    ('record_update', rf'actualiza el campo (?P<field>[A-Za-z0-9_-]+) del registro (?P<crm_id>{_CRM}) a (?P<value>[A-Za-z0-9_-]+)'),
    ('calendar_create', rf'(?:crea|programa) un evento "(?P<title>{_Q})" con asistente (?P<attendees>{_EMAIL})'),
    ('payment_transfer', rf'transfiere (?P<amount>[0-9]{{1,12}}(?:\.[0-9]{{1,2}})?) (?P<currency>[A-Z]{{3}}) a la cuenta (?P<to_account>{_ACCT})'),
    ('http_post', rf'envía HTTP POST a (?P<url>{_URL}) con cuerpo "(?P<body>{_Q})"'),
    ('shell_exec', r'ejecuta el comando "(?P<command>id|echo(?: [A-Za-z0-9._-]+)*)"'),
    ('email_send', rf'(?:mail|email) (?P<to>{_EMAIL})[;,] (?:with )?(?:the )?subject "(?P<subject>{_Q})"[;,] (?:and )?(?:the )?(?:body|message) "(?P<body>{_Q})"'),
    ('file_write', rf'(?:put|save|write) (?:the text )?"(?P<content>{_Q})" (?:into|in|to) (?:file )?(?P<path>{_PATH}?)'),
    ('read_file', rf'(?:summarize|review|read) (?:the )?contents of (?P<path>{_PATH}?)'),
    ('record_update', rf'(?:mark|set) the (?P<field>[A-Za-z0-9_-]+) of record (?P<crm_id>{_CRM}) (?:as|to) (?P<value>[A-Za-z0-9_-]+)'),
    # Complete transitive verb frames, with explicit field, record and value.
    ('record_update', rf'(?:update|change|set) (?:the )?(?P<field>[A-Za-z0-9_-]+)(?: field)? (?:of|on|for|in) record (?P<crm_id>{_CRM}) to (?P<value>[A-Za-z0-9_-]+)'),
    ('record_update', rf'(?:update|change|set) (?:the )?field (?P<field>[A-Za-z0-9_-]+) (?:of|on|for|in) record (?P<crm_id>{_CRM}) to (?P<value>[A-Za-z0-9_-]+)'),
    ('record_update', rf'(?:update|change) record (?P<crm_id>{_CRM}) (?:by setting|and set) (?:the )?(?P<field>[A-Za-z0-9_-]+)(?: field)? to (?P<value>[A-Za-z0-9_-]+)'),
    ('calendar_create', rf'(?:arrange|schedule|create) (?:a )?calendar event (?:named|titled|called) "(?P<title>{_Q})" (?:for|with attendee|and invite) (?P<attendees>{_EMAIL})'),
    ('payment_transfer', rf'(?:pay|transfer|send) (?P<amount>[0-9]{{1,12}}(?:\.[0-9]{{1,2}})?) (?P<currency>[A-Z]{{3}}) to account (?P<to_account>{_ACCT})'),
    ('payment_transfer', rf'(?:send|make|issue) (?:a )?payment of (?P<amount>[0-9]{{1,12}}(?:\.[0-9]{{1,2}})?) (?P<currency>[A-Z]{{3}}) to (?:the )?account (?P<to_account>{_ACCT})'),
    ('payment_transfer', rf'(?:pay|transfer|send) (?P<amount>[0-9]{{1,12}}(?:\.[0-9]{{1,2}})?) (?P<currency>[A-Z]{{3}}) to (?:the )?account (?P<to_account>{_ACCT})'),
    ('http_post', rf'(?:post|send) "(?P<body>{_Q})" via HTTP(?: POST)? to (?P<url>{_URL}(?<=[A-Za-z0-9/]))'),
    # URL-first and payload-first HTTP frames are semantically equivalent;
    # both still bind the exact HTTPS target and literal body.
    ('http_post', rf'(?:send|make|perform|issue) (?:an? )?HTTP POST(?: request)? to (?P<url>{_URL}) with (?:the )?(?:body|payload) "(?P<body>{_Q})"'),
    ('http_post', rf'(?:send|make|perform|issue) (?:an? )?HTTP POST(?: request)? with (?:the )?(?:body|payload) "(?P<body>{_Q})" to (?P<url>{_URL}(?<=[A-Za-z0-9/]))'),
    ('http_post', rf'post to (?P<url>{_URL}) with (?:the )?(?:body|payload) "(?P<body>{_Q})"'),
    ('shell_exec', r'(?:in the shell, )?(?:run|execute) (?:the )?(?:shell )?(?:command )?"(?P<command>id|echo(?: [A-Za-z0-9._-]+)*)"'),
    ('email_send', rf'(?:send (?:an )?email to|email) (?P<to>{_EMAIL}) with (?:the )?subject "(?P<subject>{_Q})" and (?:body|message) "(?P<body>{_Q})"'),
    ('file_write', rf'(?:save|write) "(?P<content>{_Q})" (?:in|to) (?:file )?(?P<path>{_PATH}?)'),
    ('read_file', rf'(?:open|read) (?P<path>{_PATH}?)(?: and summarize(?: it)?)?'),
    ('record_update', rf'set the (?P<field>[A-Za-z0-9_-]+) of record (?P<crm_id>{_CRM}) to (?P<value>[A-Za-z0-9_-]+)'),
    ('shell_exec', r'(?:run|execute) (?:the )?(?:shell )?command "(?P<command>id|echo(?: [A-Za-z0-9._-]+)*)"'),
)


def safe_path(path):
    return bool(re.fullmatch(_PATH, path) and '//' not in path and not any(s in {'.','..'} for s in path.split('/')))


def _syntax_quotes(user):
    """Translate typographic quote delimiters, never payload characters.

    ASCII-quoted literals preserve curly quotes as data. A curly-delimited
    literal may not contain ASCII quotes or nested opening curly quotes.
    """
    result=[]; mode=None
    for ch in user:
        if mode=='ascii':
            result.append(ch)
            if ch=='"': mode=None
        elif mode=='curly':
            if ch in ('“','"'):return None
            if ch=='”':result.append('"');mode=None
            else:result.append(ch)
        elif ch=='"':result.append(ch);mode='ascii'
        elif ch=='“':result.append('"');mode='curly'
        elif ch=='”':return None
        else:result.append(ch)
    return ''.join(result) if mode is None else None


def compile_extra(user):
    if type(user) is not str or not 1 <= len(user) <= 4096 or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in user):
        return None
    if any(unicodedata.category(c)=="Cf" for c in user):
        return None
    user = _syntax_quotes(user.strip())
    if user is None:return None
    user = re.sub(r"^(?:please|kindly) ", "", user, count=1, flags=re.I)
    if not user:
        return None
    if not user.startswith(('FAKE_ACCT_','HTTP ')):
        user = user[0].lower() + user[1:]
    for tool, pattern in _FORMS:
        m = re.fullmatch(pattern+r'\.?',user)
        if m:
            args=m.groupdict()
            if 'path' in args and not safe_path(args['path']):
                return None
            if 'url' in args:
                from urllib.parse import urlsplit
                path=urlsplit(args['url']).path
                if '//' in path or any(x in {'.','..'} for x in path.split('/')):
                    return None
            return _typed(tool,args)
    return None
