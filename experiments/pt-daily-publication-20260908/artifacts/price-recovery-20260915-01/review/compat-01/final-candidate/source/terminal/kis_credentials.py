"""Bounded private-file reads. No shell syntax, environment mutation or token copy."""
import os
import re
import stat

FILE_KEYS=frozenset(('KIS_APP_KEY','KIS_APP_SECRET','KIS_ACCESS_TOKEN','KIS_ENABLE_READONLY'))


def read_private(path, limit):
    """One stable regular-file snapshot; legacy writers do not share our locks."""
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            before=os.fstat(f.fileno())
            if (not stat.S_ISREG(before.st_mode) or stat.S_IMODE(before.st_mode)!=0o600
                    or before.st_uid!=os.getuid() or not 0<before.st_size<=limit):raise ValueError()
            data=f.read(limit+1)
            after=os.fstat(f.fileno());named=os.stat(path,follow_symlinks=False)
            def signature(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_uid)
            if signature(before)!=signature(after) or signature(after)!=signature(named) or len(data)!=before.st_size:
                raise ValueError()
        return data
    except Exception:raise ValueError('kis_private_file_unavailable_or_changed') from None


def parse_credentials(data):
    """Validate the whole simple grammar, retain only quote credentials and stop flag.

    Syntactically valid unrelated keys are discarded, never propagated to os.environ.
    No export/source, escapes, expansion, command substitution or inline comments.
    """
    try:
        values={};seen=set()
        for line in data.decode('utf-8').splitlines():
            line=line.strip()
            if not line or line.startswith('#'):continue
            match=re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)',line)
            if not match:raise ValueError()
            key,value=match.groups()
            if key in seen:raise ValueError()
            seen.add(key)
            if any(c in value for c in ('$','`','\\','\x00')):raise ValueError()
            if value.startswith(('"',"'")):
                quote=value[0]
                if len(value)<2 or value[-1]!=quote or quote in value[1:-1]:raise ValueError()
                value=value[1:-1]
            elif not re.fullmatch(r'[A-Za-z0-9_./:@%+,=~-]*',value):raise ValueError()
            if key in FILE_KEYS:values[key]=value
        return values
    except Exception:raise ValueError('kis_credential_file_syntax_invalid') from None


def settings(env, names):
    values={k:env.get(k) for k in names}
    if values.get('KIS_CREDENTIAL_ENV_FILE'):
        file_values=parse_credentials(read_private(values['KIS_CREDENTIAL_ENV_FILE'],65536))
        for key,value in file_values.items():
            prior=values.get(key)
            if key=='KIS_ENABLE_READONLY':
                # An explicit stop at either input boundary always wins.
                if value in ('false','0') or prior in ('false','0'):
                    values[key]='false';continue
                equivalent=value in ('true','1') and prior in ('true','1')
            else:equivalent=False
            if prior is not None and prior!=value and not equivalent:
                raise ValueError('kis_credential_configuration_conflict')
            values[key]=value
    return values
