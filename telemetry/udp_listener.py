"""Background UDP listener for racing game telemetry."""

from __future__ import annotations

from collections.abc import Callable
import logging
import socket
import threading


PacketCallback = Callable[[bytes], object]
LOGGER = logging.getLogger(__name__)


class UdpListener:
    """Receive UDP datagrams without blocking the Qt event loop."""

    def __init__(
        self,
        host: str,
        port: int,
        callback: PacketCallback,
        *,
        buffer_size: int = 2048,
    ) -> None:
        if not 0 <= port <= 65535:
            raise ValueError("UDP port must be between 0 and 65535.")

        self.host = host
        self.port = port
        self.callback = callback
        self.buffer_size = buffer_size
        self.bound_port: int | None = None
        self.last_error: OSError | None = None

        self._socket: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.is_running:
            return

        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_socket.settimeout(0.2)
        try:
            udp_socket.bind((self.host, self.port))
        except OSError:
            udp_socket.close()
            raise

        self._socket = udp_socket
        self.bound_port = udp_socket.getsockname()[1]
        self.last_error = None
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._receive_loop,
            name="f1-telemetry-udp",
            daemon=True,
        )
        self._thread.start()
        LOGGER.info("UDP listener started on %s:%s", self.host, self.bound_port)

    def stop(self) -> None:
        self._stop_event.set()
        udp_socket = self._socket
        self._socket = None
        if udp_socket is not None:
            udp_socket.close()

        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        LOGGER.info("UDP listener stopped")

    def _receive_loop(self) -> None:
        while not self._stop_event.is_set():
            udp_socket = self._socket
            if udp_socket is None:
                break

            try:
                packet, _ = udp_socket.recvfrom(self.buffer_size)
            except socket.timeout:
                continue
            except OSError as error:
                if not self._stop_event.is_set():
                    self.last_error = error
                break

            try:
                self.callback(packet)
            except Exception:
                LOGGER.exception("Unhandled error while processing UDP packet")
