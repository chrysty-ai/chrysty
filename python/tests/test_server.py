"""chrysty.server: the part for a maker's own server. Against a small server of the test's own, which answers as Chrysty does."""
import base64
import hashlib
import hmac
import json
import os
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from chrysty.server import ChrystyError, Server

KEY = "chrysty_sk_test"
SECRET = "whsec_" + base64.b64encode(b"a secret of the test").decode()


class Chrysty(BaseHTTPRequestHandler):
    asked = []

    def do_GET(self):
        self.answer({})

    def do_POST(self):
        self.answer(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    def answer(self, body):
        self.asked.append((self.command, self.path, self.headers["Authorization"], self.headers["Chrysty-User"], body))
        status, given = {
            "/v1/tokens": (200, {"ok": True, "token": "chrysty_ut_1"}),
            "/v1/do": (409, {"ok": False, "error": "needs_yes", "message": "Ask them first."}),
            "/v1/broken": (502, None),
        }.get(self.path, (200, {"ok": True, "user": self.headers["Chrysty-User"]}))
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(given).encode() if given else b"<html>")

    def log_message(self, *_):
        pass


def signed(body, at=None, call="msg_1", secret=SECRET):
    at = str(int(time.time()) if at is None else at)
    key = base64.b64decode(secret[len("whsec_"):])
    right = base64.b64encode(hmac.new(key, f"{call}.{at}.".encode() + body, hashlib.sha256).digest()).decode()
    return {"Webhook-Id": call, "Webhook-Timestamp": at, "Webhook-Signature": f"v1,{right}"}


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = HTTPServer(("127.0.0.1", 0), Chrysty)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.at = f"http://127.0.0.1:{cls.http.server_address[1]}/"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def setUp(self):
        Chrysty.asked.clear()
        self.chrysty = Server(KEY, secret=SECRET, at=self.at)

    def refused(self, code, fn):
        with self.assertRaises(ChrystyError) as raised:
            fn()
        self.assertEqual(raised.exception.code, code)
        self.assertNotIn(KEY, str(raised.exception))
        return raised.exception

    def test_a_token_for_somebody(self):
        self.assertEqual(self.chrysty.token("u_1", language="fr"), "chrysty_ut_1")
        self.assertEqual(Chrysty.asked, [("POST", "/v1/tokens", f"Bearer {KEY}", None, {"user": "u_1", "language": "fr"})])

    def test_a_key_says_where_chrysty_is_and_what_you_say_wins(self):
        asked, really = [], urllib.request.urlopen

        def urlopen(request, timeout):
            asked.append(request.full_url)
            return really(f"{self.at}v1/me", timeout=timeout)

        with mock.patch.dict(os.environ), mock.patch("urllib.request.urlopen", urlopen):
            os.environ.pop("CHRYSTY_STUDIO", None)
            Server("chrysty_sk_local_1").ask("GET", "/v1/users")
            Server("chrysty_sk_1").ask("GET", "/v1/users")
            os.environ["CHRYSTY_STUDIO"] = "http://127.0.0.1:5000"
            Server("chrysty_sk_local_1").ask("GET", "/v1/users")
            Server("chrysty_sk_1", at="http://192.168.1.4:4747/").ask("GET", "/v1/users")
        self.assertEqual(asked, [f"{at}/v1/users" for at in (
            "http://127.0.0.1:4747", "https://intelligence.chrysty.dev", "http://127.0.0.1:5000", "http://192.168.1.4:4747")])

    def test_any_endpoint_in_the_name_of_a_user(self):
        self.assertTrue(self.chrysty.ask("GET", "/v1/me", user="zoé@example.com")["ok"])
        self.assertEqual(Chrysty.asked[0][3], "zo%C3%A9%40example.com", "a header takes plain letters only")

    def test_a_refusal_has_a_word_for_the_code_and_a_sentence_for_you(self):
        why = self.refused("needs_yes", lambda: self.chrysty.ask("POST", "/v1/do", {"name": "open_door"}, user="u_1"))
        self.assertEqual((why.status, str(why)), (409, "Ask them first."))
        self.assertEqual(self.refused("failed", lambda: self.chrysty.ask("GET", "/v1/broken")).status, 502)

    def test_no_key_or_another_one(self):
        self.refused("no_key", lambda: Server("sk-something", at=self.at))

    def test_what_comes_to_the_webhook_is_from_chrysty_or_refused(self):
        body = '{"type": "message", "data": {"text": "Ça va ?"}}'.encode()
        self.assertEqual(self.chrysty.event(body, signed(body))["data"]["text"], "Ça va ?")
        # As a string, with the names in small letters, and beside an older signature: as some servers give it.
        small = {name.lower(): value for name, value in signed(body).items()}
        small["webhook-signature"] = f"v1,b2xk {small['webhook-signature']}"
        self.assertEqual(self.chrysty.event(body.decode(), small)["type"], "message")
        self.refused("bad_signature", lambda: self.chrysty.event(body + b" ", signed(body)))
        self.refused("bad_signature", lambda: self.chrysty.event(body, {}))
        self.refused("bad_signature", lambda: self.chrysty.event(body, {**signed(body), "Webhook-Signature": "v1,é"}))
        self.refused("too_old", lambda: self.chrysty.event(body, signed(body, at=int(time.time()) - 600)))
        self.refused("no_secret", lambda: Server(KEY, at=self.at).event(body, signed(body)))

    def test_an_event_like_ours_to_try_a_route(self):
        body, headers = self.chrysty.example("worry", {"user": "u_1", "words": "Ça va ?"})
        event = self.chrysty.event(body, headers)
        self.assertEqual((event["type"], event["data"]), ("worry", {"user": "u_1", "words": "Ça va ?"}))
        self.refused("bad_signature", lambda: self.chrysty.event(body.replace(b"u_1", b"u_2"), headers))
        # Any secret will do on one's own computer, the same on both sides.
        own = Server(KEY, secret="whsec_dHJ5", at=self.at)
        self.assertEqual(own.event(*own.example("message", {"user": "u_1"}))["type"], "message")
        self.refused("bad_signature", lambda: self.chrysty.event(*own.example("message", {"user": "u_1"})))
        self.refused("no_secret", lambda: Server(KEY, at=self.at).example("message", {}))
        self.refused("no_secret", lambda: Server(KEY, secret="whsec_a", at=self.at).example("message", {}))


if __name__ == "__main__":
    unittest.main()
