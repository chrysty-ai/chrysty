"""The part for your own server, which holds your secret key and knows who your users are.

    chrysty = Server(os.environ["CHRYSTY_KEY"])

    @app.get("/jarvis-token")
    def jarvis_token():
        return chrysty.token(current_user.id)

The page "API keys" of the Studio makes the key. Never put it into an app or a web page: everybody could read it there. Your
app itself is written with `chrysty/app` (npm), or with the endpoints: they are the same for every language.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Mapping, Optional
from urllib.parse import quote

__all__ = ["ChrystyError", "Server"]

ONLINE = "https://intelligence.chrysty.dev"
HERE = "http://127.0.0.1:4747"
#: An event that is older than this was kept by somebody, and sent again.
OLD_S = 300


class ChrystyError(Exception):
    """`code` is for your code ("needs_yes", "bad_key"), the words are for you."""

    def __init__(self, code: str, message: str, status: int = 0):
        super().__init__(message)
        self.code = code
        self.status = status


class Server:
    """`secret`: the one your webhook got, or CHRYSTY_WEBHOOK_SECRET. `at`: where Chrysty is, or CHRYSTY_STUDIO
    (your key says it, too)."""

    def __init__(self, key: Optional[str] = None, *, secret: Optional[str] = None, at: Optional[str] = None):
        self._key = key or os.environ.get("CHRYSTY_KEY", "")
        if not self._key.startswith("chrysty_sk_"):
            raise ChrystyError("no_key", "This isn't a secret key: it begins with chrysty_sk_." if self._key else 'Give it your secret key: the page "API keys" of the Studio makes one.')
        self._secret = secret or os.environ.get("CHRYSTY_WEBHOOK_SECRET", "")
        self._at = (at or os.environ.get("CHRYSTY_STUDIO") or (HERE if self._key.startswith("chrysty_sk_local_") else ONLINE)).rstrip("/")

    def ask(self, method: str, path: str, body: Optional[Mapping[str, Any]] = None, user: Optional[str] = None) -> dict[str, Any]:
        """Any endpoint, by its address. `user`: for one of your users, without a token: `ask("POST", "/v1/chat", {"words": "dance"}, user="u_1")`."""
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json", "User-Agent": "chrysty-python"}
        if user:
            headers["Chrysty-User"] = quote(user, safe="")
        data = json.dumps(body or {}).encode() if method in ("POST", "PUT") else None
        try:
            with urllib.request.urlopen(urllib.request.Request(self._at + path, data, headers, method=method), timeout=120) as answer:
                return json.loads(answer.read() or b"{}")
        except urllib.error.HTTPError as error:
            try:
                why = json.loads(error.read())
            except ValueError:
                why = {}
            raise ChrystyError(why.get("error", "failed"), why.get("message", f"Chrysty answered {error.code}."), error.code) from None

    def token(self, user: str, *, language: str = "", zone: str = "", seconds: Optional[int] = None, child: bool = False) -> str:
        """For your app: it is good for this person and this product, for an hour. The first one makes their own copy of
        the product. `child`: it is for their child, who talks and plays, and can set up, change, buy or say yes to nothing."""
        wish = {"user": user, "language": language, "zone": zone, "seconds": seconds, "child": child}
        return self.ask("POST", "/v1/tokens", {name: value for name, value in wish.items() if value})["token"]

    def consent(self, user: str, agrees: bool) -> None:
        """For a product that children use: this user, a grown-up, has agreed that it talks with their child; or no longer.
        Before that, nobody can talk with theirs. How you make sure of it is yours."""
        self.ask("PUT", f"/v1/users/{quote(user, safe='')}/consent", {"agrees": bool(agrees)})

    def join(self, code: str, name: str) -> str:
        """Somebody joins a game on a TV, with the code that stands there: the token for their phone (``guest`` of ``chrysty/app``). They need no account."""
        return self.ask("POST", "/v1/players", {"code": code, "name": name})["token"]

    def event(self, body: "bytes | str", headers: Mapping[str, str], secret: Optional[str] = None) -> dict[str, Any]:
        """What came to your webhook, once it is sure that it is from Chrysty. `body`: exactly as it came, not parsed."""
        given = {name.lower(): value for name, value in headers.items()}
        call, at, signatures = (given.get(f"webhook-{name}", "") for name in ("id", "timestamp", "signature"))
        text = body.encode() if isinstance(body, str) else bytes(body)
        right = self._signature(secret, call, at, text)
        if not any(hmac.compare_digest(one.encode(), right.encode()) for one in signatures.split(" ")):
            raise ChrystyError("bad_signature", "This did not come from Chrysty, or its body was changed on the way: give event() the body exactly as it came.", 401)
        if not at.isdigit() or abs(time.time() - int(at)) > OLD_S:
            raise ChrystyError("too_old", "This event is too old: somebody may have sent it again.", 401)
        return json.loads(text)

    def example(self, type: str, data: Mapping[str, Any], secret: Optional[str] = None) -> "tuple[bytes, dict[str, str]]":
        """An event like ours, signed with your secret: its body and its headers. Send it to your own route, to try it before
        Chrysty can reach your server. Any secret will do for that, the same on both sides: ``CHRYSTY_WEBHOOK_SECRET=whsec_dHJ5``."""
        call, at = str(uuid.uuid4()), str(int(time.time()))
        body = json.dumps({"type": type, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "data": data}).encode()
        return body, {"Content-Type": "application/json", "webhook-id": call, "webhook-timestamp": at, "webhook-signature": self._signature(secret, call, at, body)}

    def _signature(self, secret: Optional[str], call: str, at: str, body: bytes) -> str:
        secret = secret or self._secret
        if not secret:
            raise ChrystyError("no_secret", "Give it the secret of your webhook: CHRYSTY_WEBHOOK_SECRET, or Server(key, secret=…).")
        try:
            key = base64.b64decode(secret[6:] if secret.startswith("whsec_") else secret)
        except (binascii.Error, ValueError):
            raise ChrystyError("no_secret", "This isn't the secret of a webhook: it begins with whsec_, and Chrysty gave it to you once.") from None
        return "v1," + base64.b64encode(hmac.new(key, f"{call}.{at}.".encode() + body, hashlib.sha256).digest()).decode()
