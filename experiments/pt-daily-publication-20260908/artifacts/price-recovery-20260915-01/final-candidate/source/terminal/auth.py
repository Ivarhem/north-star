"""Authentication boundary. No permissive fallback; external login is POST-only."""
import base64
import hashlib
import hmac
import json
import time
from pathlib import Path


class Auth:
    def __init__(self, secret, users_path=None, users=None, external_login=None):
        if not secret or len(secret) < 32:
            raise ValueError("explicit_session_secret_required")
        self.secret = secret.encode()
        self.users_path, self.users, self.external_login = users_path, users, external_login

    def local_users(self):
        if self.users is not None:
            return self.users
        if not self.users_path:
            return {}
        try:
            data = json.loads(Path(self.users_path).read_text())
            return data.get("users", {})
        except (OSError, ValueError):
            return {}

    def login(self, username, password):
        users = self.local_users()
        row = users.get(username)
        if row:
            if row.get("active", True) is not True:
                return None
            stored = row.get("password", row.get("password_hash", {}))
            try:
                digest = hashlib.pbkdf2_hmac("sha256", password.encode(), stored["salt"].encode(), int(stored.get("iterations", 200000))).hex()
                valid = hmac.compare_digest(digest, stored["hash"])
            except (KeyError, TypeError, ValueError, AttributeError):
                valid = False
            return {"username": username, "roles": row.get("roles", ["viewer"]), "source": "local"} if valid else None
        return self.external_login(username, password) if self.external_login else None

    def token(self, user):
        payload = dict(user, exp=int(time.time()) + 12 * 3600)
        data = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
        return "v2:" + data + ":" + hmac.new(self.secret, data.encode(), hashlib.sha256).hexdigest()

    def verify(self, token):
        try:
            version, data, signature = token.split(":")
            if version != "v2" or not hmac.compare_digest(signature, hmac.new(self.secret, data.encode(), hashlib.sha256).hexdigest()):
                return None
            user = json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))
            if user["exp"] <= time.time() or not user.get("username"):
                return None
            if user.get("source") == "local":
                row = self.local_users().get(user["username"])
                if not row or row.get("active", True) is not True:
                    return None
                user["roles"] = row.get("roles", ["viewer"])
            elif user.get("source") != "pjtmgr":
                return None
            return user
        except (ValueError, KeyError, TypeError):
            return None


def pjtmgr_login(base_url):
    """Explicit external authentication command; never called by query GET."""
    def login(username, password):
        import urllib.request
        import http.cookiejar
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            request = urllib.request.Request(base_url.rstrip("/") + "/api/v1/auth/login",
                data=json.dumps({"login_id": username, "password": password}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with opener.open(request, timeout=5) as response:
                response.read()
            with opener.open(base_url.rstrip("/") + "/api/v1/auth/me", timeout=5) as response:
                raw = json.load(response)
            person = raw.get("user", raw)
            if not isinstance(person,dict):
                return None
            permissions=person.get("permissions") or {}
            return {"username": username, "source": "pjtmgr", "display_name":person.get("name") or username,
                    "pjtmgr_user_id":person.get("id"),"must_change_password":bool(person.get("must_change_password")),
                    "roles": ["admin"] if permissions.get("admin") or str(person.get("role","")).lower() == "admin" else ["viewer"]}
        except (OSError, ValueError, KeyError):
            return None
    return login
