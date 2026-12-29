"""
Framing of commands (APDUs) into HID reports.

Report: channel (2 bytes), tag (1 byte), sequence number (2 bytes), data. The data of the
first report starts with the length of the command (2 bytes). Integers are big endian.
"""

from micropython import const
from typing import TYPE_CHECKING

from trezor import io, loop, utils

if TYPE_CHECKING:
    from buffer_types import AnyBytes
    from trezorio import USBIF

_REPORT_LEN = const(64)
_HEADER_LEN = const(5)
_CHANNEL = const(0x0101)
_TAG = const(0x05)
_TIMEOUT_MS = const(1_000)
# CLA, INS, P1, P2, length and at most 255 bytes of data
_MAX_COMMAND_LEN = const(260)


async def read_command(iface: USBIF) -> bytearray | None:
    """Wait for a command. Returns None if the reports do not make sense."""
    report = bytearray(_REPORT_LEN)
    read = loop.wait(iface.iface_num() | io.POLL_READ)

    await read
    iface.read(report, 0)
    if not _is_expected(report, 0):
        return None
    length = int.from_bytes(report[5:7], "big")
    if not 0 < length <= _MAX_COMMAND_LEN:
        return None

    command = bytearray(length)
    offset = utils.memcpy(command, 0, report, _HEADER_LEN + 2)
    sequence = 1
    read.timeout_ms = _TIMEOUT_MS
    while offset < length:
        try:
            await read
        except loop.Timeout:
            return None
        iface.read(report, 0)
        if not _is_expected(report, sequence):
            return None
        offset += utils.memcpy(command, offset, report, _HEADER_LEN)
        sequence += 1
    return command


def _is_expected(report: AnyBytes, sequence: int) -> bool:
    return (
        int.from_bytes(report[0:2], "big") == _CHANNEL
        and report[2] == _TAG
        and int.from_bytes(report[3:5], "big") == sequence
    )


def _reports(status: int, data: AnyBytes) -> list[bytearray]:
    payload = bytearray(2 + len(data) + 2)
    payload[0:2] = (len(data) + 2).to_bytes(2, "big")
    utils.memcpy(payload, 2, data, 0)
    payload[-2:] = status.to_bytes(2, "big")

    reports = []
    offset = 0
    while offset < len(payload):
        report = bytearray(_REPORT_LEN)
        report[0:2] = _CHANNEL.to_bytes(2, "big")
        report[2] = _TAG
        report[3:5] = len(reports).to_bytes(2, "big")
        offset += utils.memcpy(report, _HEADER_LEN, payload, offset)
        reports.append(report)
    return reports


def write_status(iface: USBIF, status: int) -> None:
    """Answer without data. It fits into one report, so there is nothing to wait for."""
    iface.write(_reports(status, b"")[0])


async def write_response(iface: USBIF, status: int, data: AnyBytes) -> None:
    write = loop.wait(iface.iface_num() | io.POLL_WRITE, timeout_ms=_TIMEOUT_MS)
    for report in _reports(status, data):
        while True:
            try:
                await write
            except loop.Timeout:
                return  # the host is gone
            if iface.write(report) > 0:
                break
