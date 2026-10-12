"""Operator-only token upkeep; exactly one token endpoint, no quotes or orders."""
import fcntl
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terminal.kis_credentials import read_private, settings
from terminal.kis_transport import BASE, ENV_NAMES, TOKEN_PATH, secure_open, send

MIN_REMAINING = 2100


def remaining(path, now):
    try:
        data = json.loads(read_private(path, 16384))
    except ValueError:
        if not Path(path).exists():
            return None
        raise ValueError('token_cache_invalid') from None
    token, expiry = data.get('access_token'), data.get('expires_at_epoch')
    if (not isinstance(token, str) or not token or len(token) > 12000
            or any(ord(c) < 33 or ord(c) == 127 for c in token)
            or type(expiry) not in (int, float) or not math.isfinite(expiry)
            or 'issued_at' not in data):
        raise ValueError('token_cache_invalid')
    return expiry - now


def ensure(env, sender=send, clock=time.time):
    values = settings(env, ENV_NAMES)
    if (values['KIS_ENABLE_READONLY'] not in ('1', 'true')
            or values['KIS_BASE_URL'] != BASE
            or values['KIS_TOKEN_CACHE_MODE'] != 'legacy_readonly'
            or not values['KIS_APP_KEY'] or not values['KIS_APP_SECRET']):
        raise ValueError('token_preflight_configuration_invalid')
    path = Path(values['KIS_TOKEN_CACHE'])
    fd = secure_open(str(path) + '.preflight.lock', os.O_RDWR | os.O_CREAT)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lifetime = remaining(path, clock())
        if lifetime is not None and lifetime > MIN_REMAINING:
            return {'state': 'reused', 'token_posts': 0, 'remaining_seconds': int(lifetime)}
        started = clock()
        response = sender('POST', BASE + TOKEN_PATH, {'Content-Type': 'application/json'},
                          json.dumps({'grant_type': 'client_credentials',
                                      'appkey': values['KIS_APP_KEY'],
                                      'appsecret': values['KIS_APP_SECRET']}).encode())
        if response.get('status') != 200:
            raise ValueError('token_refresh_failed')
        try:
            payload = json.loads(response['body'])
            token, seconds = payload['access_token'], int(payload['expires_in'])
            if (not isinstance(token, str) or not token or len(token) > 12000
                    or any(ord(c) < 33 or ord(c) == 127 for c in token)
                    or not MIN_REMAINING < seconds <= 86400):
                raise ValueError()
        except Exception:
            raise ValueError('token_refresh_response_invalid') from None
        # Count validity from request start, never overstate lifetime after network delay.
        expiry = started + seconds
        if expiry - clock() <= MIN_REMAINING:
            raise ValueError('token_refresh_lifetime_insufficient')
        cache = {'access_token': token, 'expires_at_epoch': expiry, 'issued_at': started}
        out, name = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
        try:
            os.fchmod(out, 0o600)
            with os.fdopen(out, 'w') as stream:
                json.dump(cache, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        return {'state': 'refreshed', 'token_posts': 1,
                'remaining_seconds': int(remaining(path, clock()))}
    finally:
        os.close(fd)


if __name__ == '__main__':
    try:
        print(json.dumps(ensure(os.environ)))
    except Exception:
        # No exception/provider bodies or authentication values in the journal.
        print('{"state":"failed","reason":"token_preflight_failed"}')
        sys.exit(1)
