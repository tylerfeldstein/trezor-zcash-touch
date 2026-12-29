# This file is part of the Trezor project.
#
# Copyright (C) SatoshiLabs and contributors
#
# This library is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License version 3
# as published by the Free Software Foundation.
#
# This library is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the License along with this library.
# If not, see <https://www.gnu.org/licenses/lgpl-3.0.html>.
"""Host side of the Ledger protocol, over the emulated USB interface."""

import socket
import struct

PORT_OFFSET = 2  # of the interface shared with the security key
CHANNEL_AND_TAG = bytes.fromhex("010105")
OK = 0x9000


class StatusError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"{status:04x}")
        self.status = status


class LedgerClient:
    def __init__(self, port: int, timeout: float = 30) -> None:
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.connect(("127.0.0.1", port + PORT_OFFSET))
        self.socket.settimeout(timeout)

    def close(self) -> None:
        self.socket.close()

    def send(self, command: bytes) -> None:
        payload = struct.pack(">H", len(command)) + command
        for sequence, start in enumerate(range(0, len(payload), 59)):
            header = CHANNEL_AND_TAG + struct.pack(">H", sequence)
            report = header + payload[start : start + 59]
            self.socket.send(report.ljust(64, b"\0"))

    def receive(self) -> bytes:
        """Response including the status word."""
        data = b""
        length = None
        sequence = 0
        while length is None or len(data) < length:
            report = self.socket.recv(64)
            assert len(report) == 64
            assert report[:5] == CHANNEL_AND_TAG + struct.pack(">H", sequence)
            sequence += 1
            data += report[5:]
            if length is None:
                length = struct.unpack(">H", data[:2])[0]
                data = data[2:]
        return data[:length]

    def exchange(self, command: bytes) -> bytes:
        self.send(command)
        return self.receive()

    def call(self, ins: int, p1: int = 0, p2: int = 0, data: bytes = b"") -> bytes:
        return self.call_raw(bytes([0xE0, ins, p1, p2, len(data)]) + data)

    def call_raw(self, command: bytes) -> bytes:
        response = self.exchange(command)
        status = struct.unpack(">H", response[-2:])[0]
        if status != OK:
            raise StatusError(status)
        return response[:-2]
