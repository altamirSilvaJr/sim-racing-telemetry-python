from __future__ import annotations

import socket
import threading
import unittest

from telemetry.udp_listener import UdpListener


class UdpListenerTest(unittest.TestCase):
    def test_receives_datagram_on_loopback(self) -> None:
        received: list[bytes] = []
        received_event = threading.Event()

        def callback(packet: bytes) -> None:
            received.append(packet)
            received_event.set()

        listener = UdpListener("127.0.0.1", 0, callback)
        listener.start()
        self.addCleanup(listener.stop)

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            sender.sendto(b"f1-25", ("127.0.0.1", listener.bound_port))

        self.assertTrue(received_event.wait(timeout=1.0))
        self.assertEqual(received, [b"f1-25"])

    def test_callback_error_does_not_stop_listener(self) -> None:
        received: list[bytes] = []
        received_event = threading.Event()

        def callback(packet: bytes) -> None:
            if packet == b"bad":
                raise ValueError("test callback failure")
            received.append(packet)
            received_event.set()

        listener = UdpListener("127.0.0.1", 0, callback)
        listener.start()
        self.addCleanup(listener.stop)

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            address = ("127.0.0.1", listener.bound_port)
            sender.sendto(b"bad", address)
            sender.sendto(b"good", address)

        self.assertTrue(received_event.wait(timeout=1.0))
        self.assertEqual(received, [b"good"])
        self.assertTrue(listener.is_running)


if __name__ == "__main__":
    unittest.main()
