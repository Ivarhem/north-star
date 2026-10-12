import json
import shlex
import time
from .common import process


def verdict(text, allowed):
    first = text.splitlines()[0] if text else ''
    return first[len('VERDICT: '):] if first.startswith('VERDICT: ') and first[len('VERDICT: '):] in allowed else 'invalid'


def decode(raw, provider, exit_code):
    data = json.loads(raw)
    text = data.get('result' if provider == 'claude' else 'response', '')
    usage = data.get('usage')
    tokens = None
    if isinstance(usage, dict):
        keys = ('input_tokens', 'output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')
        if provider == 'agy' and 'total_tokens' in usage:
            tokens = usage['total_tokens']
        elif 'input_tokens' in usage and 'output_tokens' in usage:
            tokens = sum(usage.get(k, 0) for k in keys)
    ok = exit_code == 0 and isinstance(text, str) and bool(text.strip())
    ok = ok and not data.get('denied_actions') and not data.get('permission_denials')
    ok = ok and (data.get('status') == 'SUCCESS' if provider == 'agy' else not data.get('is_error'))
    return bool(ok), text if isinstance(text, str) else '', tokens


def _call(provider, prompt, cwd, timeout_s):
    start = time.monotonic()
    result = dict(ok=False, text='', tokens=None, seconds=0, exit=None, error=None)
    raw = ''
    try:
        command = ('env -u ANTHROPIC_API_KEY claude -p --output-format json --tools "" --no-session-persistence' if provider == 'claude'
                   else f'agy -p {shlex.quote(prompt)} --output-format json --print-timeout {shlex.quote(str(timeout_s) + "s")}')
        code, raw = process(['bash', '-lc', command], cwd, timeout_s,
                            prompt if provider == 'claude' else None)
        result['exit'] = code
        result['ok'], result['text'], result['tokens'] = decode(raw, provider, code)
        if not result['ok']:
            result.update(text=raw, tokens=None, error='model_response_failed')
    except Exception as exc:
        result.update(text=raw, tokens=None, error=type(exc).__name__)
    result['seconds'] = time.monotonic() - start
    return result


def call_claude(prompt, cwd, timeout_s):
    return _call('claude', prompt, cwd, timeout_s)


def call_agy(prompt, cwd, timeout_s):
    return _call('agy', prompt, cwd, timeout_s)
