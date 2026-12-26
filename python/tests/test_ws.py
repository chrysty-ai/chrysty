"""The WebSocket client when a TLS connection says "not now" (on Windows, a reading sent
by one thread while the line thread read the same TLS connection made the read fail with WinError 10035, and the line
dropped for 6 s). Read and sent again, never a lost line; a send that really fails drops the connection whole."""

import os
import socket
import ssl
import struct
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from chrysty.ws import Closed, WebSocket  # noqa: E402

WOULD_BLOCK = BlockingIOError(10035, "A non-blocking socket operation could not be completed immediately")


class FlakySocket:
    """A connected socket that says "not now" to its first reads and sends, as a TLS connection does when another
    thread uses it at the same time. Its fileno is a real socket's (select needs one), always ready."""

    def __init__(self, incoming=b"", reads_refused=1, sends_refused=1, send_error=None, takes=65_536):
        self.incoming = bytearray(incoming)
        self.sent = bytearray()
        self.reads_refused, self.sends_refused, self.send_error, self.takes = reads_refused, sends_refused, send_error, takes
        self.sends = 0
        self._pair = socket.socketpair()
        self._pair[1].sendall(b"x")  # its end is readable and writable: select never waits on it

    def fileno(self):
        return self._pair[0].fileno()

    def settimeout(self, seconds):
        pass

    def recv(self, size):
        if self.reads_refused:
            self.reads_refused -= 1
            raise WOULD_BLOCK
        data = bytes(self.incoming[:size])
        del self.incoming[:size]
        if not data:
            raise socket.timeout("timed out")
        return data

    def send(self, data):
        self.sends += 1
        if self.send_error is not None:
            raise self.send_error
        if self.sends_refused:
            self.sends_refused -= 1
            raise ssl.SSLWantWriteError(3, "The operation did not complete (write)")
        self.sent += data[:self.takes]
        return min(len(data), self.takes)

    def shutdown(self, how):
        pass

    def close(self):
        for end in self._pair:
            end.close()


def websocket(sock, tls=True):
    """A WebSocket on a socket already open (no handshake)."""
    ws = WebSocket.__new__(WebSocket)
    ws.sock, ws.tls, ws.buffer = sock, tls, bytearray()
    ws.protocol, ws.closed, ws.why, ws.patience = "", False, "", lambda: 2.5
    ws._parts, ws._part_op = [], None
    ws.lock = threading.Lock()
    return ws


def unmasked(frame):
    """(opcode, payload) of one masked client frame."""
    size = frame[1] & 0x7F
    at = 2
    if size == 126:
        size, at = struct.unpack(">H", frame[2:4])[0], 4
    mask = frame[at:at + 4]
    payload = bytes(b ^ mask[i % 4] for i, b in enumerate(frame[at + 4:at + 4 + size]))
    return frame[0] & 0x0F, payload


class NotNowTest(unittest.TestCase):
    def test_a_read_that_says_not_now_is_read_again(self):
        sock = FlakySocket(incoming=b"\x81\x05hello", reads_refused=2)
        ws = websocket(sock)
        self.assertEqual(ws.recv(1.0), (0x1, b"hello"))
        self.assertFalse(ws.closed)
        sock.close()

    def test_a_send_that_says_not_now_is_sent_again_whole_once(self):
        sock = FlakySocket(sends_refused=1)
        ws = websocket(sock)
        ws.send_text("hi")
        self.assertEqual(sock.sends, 2)
        self.assertEqual(unmasked(bytes(sock.sent)), (0x1, b"hi"))
        self.assertFalse(ws.closed)
        sock.close()

    def test_a_send_that_fails_drops_the_connection_whole(self):
        sock = FlakySocket(incoming=b"\x81\x02ok", reads_refused=0, send_error=ConnectionResetError(10054, "reset"))
        ws = websocket(sock)
        with self.assertRaises(Closed) as caught:
            ws.send_text("hi")
        self.assertIn("a send failed", caught.exception.reason)
        self.assertTrue(ws.closed)
        with self.assertRaises(Closed) as read:  # the reader hears why, and the line opens again
            ws.recv(0.5)
        self.assertIn("a send failed", read.exception.reason)
        sock.close()

    def test_what_has_left_is_never_sent_twice(self):
        sock = FlakySocket(sends_refused=1, takes=3)  # a plain connection takes a frame bit by bit
        ws = websocket(sock, tls=False)
        ws.send_text("hello")
        self.assertEqual(unmasked(bytes(sock.sent)), (0x1, b"hello"))
        self.assertEqual(sock.sends, 1 + 4)  # refused once, then 11 bytes, 3 at a time
        sock.close()


class SlowUploadTest(unittest.TestCase):
    """A photo on a slow upload (0.1.1 dropped the line on one over ~70 KB: the reader's 0.05 s counted for sends too)."""

    def upload(self, size, seconds, patience):
        """Sends `size` bytes to a connection that takes `seconds` to read them: what arrived, why not, how long it took."""
        near, far = socket.socketpair()
        near.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8_192)
        far.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8_192)
        near.settimeout(0.05)  # what the reader leaves on it
        ws, got = websocket(near, tls=False), bytearray()
        ws.patience = lambda: patience

        def read():
            began = time.monotonic()
            while len(got) < size:
                try:
                    chunk = far.recv(size // 20)
                except OSError:
                    return
                if not chunk:
                    return
                got.extend(chunk)
                time.sleep(max(0, began + seconds * len(got) / size - time.monotonic()))  # a Mac gives a few KB at a time

        reader = threading.Thread(target=read)
        reader.start()
        started = time.monotonic()
        try:
            ws.send_binary(b"p" * size)
            why = None
        except Closed as closed:
            why = closed.reason
        took = time.monotonic() - started
        near.close()
        reader.join(5)
        far.close()
        return len(got), why, took

    def test_a_big_photo_takes_its_time(self):
        got, why, _ = self.upload(400_000, 1.0, 2.5)
        self.assertIsNone(why)
        self.assertGreaterEqual(got, 400_000)

    def test_one_that_never_ends_drops_the_line(self):
        _, why, took = self.upload(4_000_000, 4, 0.4)
        self.assertIn("a send failed", why)
        self.assertLess(took, 1)

    def little_by_little(self, patience):
        """Sends 400 KB to a connection that takes one every 5 ms, and never says "not now": how long until it is dropped."""
        class Slow(FlakySocket):
            def send(self, data):
                time.sleep(0.005)
                return super().send(data)

        sock = Slow(sends_refused=0, takes=1_000)
        ws = websocket(sock, tls=False)
        ws.patience = patience
        began = time.monotonic()
        with self.assertRaises(Closed) as caught:
            ws.send_binary(b"p" * 400_000)
        self.assertIn("a send failed", caught.exception.reason)
        sock.close()
        return time.monotonic() - began

    def test_one_that_goes_on_and_on_is_too_long_too(self):
        took = self.little_by_little(lambda: 0.3)
        self.assertTrue(0.25 < took < 1, took)

    def test_what_begins_to_move_meanwhile_leaves_it_little_time(self):
        began = time.monotonic()
        took = self.little_by_little(lambda: 60 if time.monotonic() - began < 0.3 else 0.2)
        self.assertTrue(0.4 < took < 1.2, took)


if __name__ == "__main__":
    unittest.main()
