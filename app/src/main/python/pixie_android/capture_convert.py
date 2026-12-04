"""Capture-file converter: ``.pcap`` / ``.pcapng`` / ``.cap`` -> hashcat ``-m 22000``.

This is the offline twin of a live capture.  Instead of reading frames from a
USB adapter, it reads them from a file a phone or a laptop recorded earlier
(hcxdumptool, airodump-ng, tcpdump, Wireshark, ...), and folds them into the
very same :class:`wifit3.wlan.sink.WlanSink` the scanner feeds while it runs.

That reuse is the whole point: the handshake pairing, the crackability verdict
and the hash lines are produced by the same code either way, so a converted
file can never disagree with what the app would have written had it sniffed the
network itself.

The file format is detected from the magic bytes, never from the extension, so
``.cap`` (airodump-ng / hcxdumptool naming) works exactly like ``.pcap``.
"""
from __future__ import annotations

import struct
import time
import zlib
from typing import Iterator, Optional, Tuple

from wifit3.crack.hc22000_format import eapol_hashlines, parse_hc22000, pmkid_hashline
from wifit3.dot11.packet import BeaconPacket, EapolPacket
from wifit3.dot11.parser import WlanFrameParser
from wifit3.wlan.sink import WlanSink

# ---------------------------------------------------------------- link types

LINKTYPE_ETHERNET = 1
LINKTYPE_IEEE802_11 = 105
LINKTYPE_PRISM = 119
LINKTYPE_RADIOTAP = 127
LINKTYPE_AVS = 163
LINKTYPE_PPI = 192

_RADIOTAP_FLAGS_FCS = 0x10
_PRISM_HEADER_LEN = 144
_RSSI_UNKNOWN = -100

# A capture record larger than this is corrupt, not a frame: stop instead of
# allocating whatever the header claims.
_MAX_RECORD = 1 << 20


class CaptureError(Exception):
    """The file is not a capture this converter understands."""


# -------------------------------------------------------------- record reads


def _iter_pcap(fh) -> Iterator[Tuple[int, bytes]]:
    head = fh.read(24)
    if len(head) < 24:
        raise CaptureError("too_short")
    magic = head[:4]
    if magic == b"\xd4\xc3\xb2\xa1":
        endian = "<"
    elif magic == b"\xa1\xb2\xc3\xd4":
        endian = ">"
    elif magic == b"\x4d\x3c\xb2\xa1":
        endian = "<"
    elif magic == b"\xa1\xb2\x3c\x4d":
        endian = ">"
    else:
        raise CaptureError("bad_magic")

    linktype = struct.unpack(endian + "I", head[20:24])[0] & 0x0FFFFFFF
    while True:
        header = fh.read(16)
        if len(header) < 16:
            return
        incl = struct.unpack(endian + "I", header[8:12])[0]
        if incl == 0:
            return
        if incl > _MAX_RECORD:
            raise CaptureError("corrupt_record")
        packet = fh.read(incl)
        if len(packet) < incl:
            if packet:
                yield linktype, packet
            return
        yield linktype, packet


def _iter_pcapng(fh) -> Iterator[Tuple[int, bytes]]:
    endian: Optional[str] = None
    interfaces: list[Tuple[int, int]] = []  # (linktype, snaplen)
    while True:
        head = fh.read(8)
        if len(head) < 8:
            return
        block_type = head[:4]
        if block_type == b"\x0a\x0d\x0d\x0a":  # Section Header Block
            bom = fh.read(4)
            if bom == b"\x4d\x3c\x2b\x1a":
                endian = "<"
            elif bom == b"\x1a\x2b\x3c\x4d":
                endian = ">"
            else:
                raise CaptureError("pcapng_bad_bom")
            total = struct.unpack(endian + "I", head[4:8])[0]
            if total < 28 or total > _MAX_RECORD:
                raise CaptureError("pcapng_corrupt_section")
            fh.read(total - 12)
            interfaces = []
            continue

        if endian is None:
            raise CaptureError("pcapng_no_section")
        total = struct.unpack(endian + "I", head[4:8])[0]
        if total < 12:
            return
        if total > _MAX_RECORD:
            raise CaptureError("pcapng_corrupt_block")
        body = fh.read(total - 8)
        if len(body) < total - 8:
            return
        body = body[:-4]  # drop the trailing total-length copy
        kind = struct.unpack(endian + "I", block_type)[0]

        if kind == 1:  # Interface Description Block
            if len(body) < 8:
                interfaces.append((LINKTYPE_IEEE802_11, 0))
                continue
            linktype = struct.unpack(endian + "H", body[0:2])[0]
            snaplen = struct.unpack(endian + "I", body[4:8])[0]
            interfaces.append((linktype, snaplen))
            continue

        if kind == 6:  # Enhanced Packet Block
            if len(body) < 20:
                continue
            iface, _ts_hi, _ts_lo, caplen, _origlen = struct.unpack(
                endian + "IIIII", body[:20])
            data = body[20:20 + caplen]
            if len(data) < caplen:
                continue
            linktype = interfaces[iface][0] if iface < len(interfaces) else LINKTYPE_ETHERNET
            yield linktype, data
            continue

        if kind == 3:  # Simple Packet Block
            if len(body) < 4:
                continue
            origlen = struct.unpack(endian + "I", body[:4])[0]
            data = body[4:]
            if interfaces:
                linktype, snaplen = interfaces[0]
                if snaplen and origlen > snaplen:
                    data = data[:snaplen]
            else:
                linktype = LINKTYPE_ETHERNET
            if len(data) > origlen:
                data = data[:origlen]
            yield linktype, data
            continue
        # every other block type (name resolution, statistics, ...) is skipped


def iter_records(fh) -> Iterator[Tuple[int, bytes]]:
    """``(linktype, record bytes)`` for a pcap or pcapng file object, streamed."""
    magic = fh.read(4)
    if len(magic) < 4:
        raise CaptureError("too_short")
    if magic == b"\x0a\x0d\x0d\x0a":
        fh.seek(0)
        yield from _iter_pcapng(fh)
        return
    fh.seek(0)
    yield from _iter_pcap(fh)


# ------------------------------------------------------------- 802.11 strip


def _trim_fcs(frame: bytes) -> bytes:
    """Drop a trailing 4-byte FCS when the frame really carries one.

    Plain ``LINKTYPE_IEEE802_11`` has no flag saying so, and a capture can come
    from either kind of driver.  The 802.11 FCS is the standard CRC-32, so a
    real one matches what ``zlib.crc32`` computes over the rest of the frame;
    the odds of a frame without FCS ending in its own CRC are 2^-32.
    """
    if len(frame) >= 32 and zlib.crc32(frame[:-4]) == int.from_bytes(frame[-4:], "little"):
        return frame[:-4]
    return frame


def strip_link_layer(linktype: int, packet: bytes) -> Optional[bytes]:
    """The raw 802.11 frame inside ``packet``, or None for a non-802.11 record."""
    if linktype == LINKTYPE_RADIOTAP:
        if len(packet) < 8:
            return None
        radiotap_len = struct.unpack("<H", packet[2:4])[0]
        if not 8 <= radiotap_len <= len(packet):
            return None
        present = struct.unpack("<I", packet[4:8])[0]
        frame = packet[radiotap_len:]
        flags = None
        if present & 0x02:  # FLAGS field is present
            offset = 8
            if present & 0x01:  # TSFT comes first and is 8-byte aligned
                offset += 8
            if offset < radiotap_len:
                flags = packet[offset]
        if flags is not None and flags & _RADIOTAP_FLAGS_FCS:
            return frame[:-4] if len(frame) >= 4 else frame
        return _trim_fcs(frame)

    if linktype == LINKTYPE_IEEE802_11:
        return _trim_fcs(packet)

    if linktype == LINKTYPE_PPI:
        if len(packet) < 8:
            return None
        ppi_len = struct.unpack("<H", packet[2:4])[0]
        if not 8 <= ppi_len <= len(packet):
            return None
        return _trim_fcs(packet[ppi_len:])

    if linktype == LINKTYPE_PRISM:
        if len(packet) <= _PRISM_HEADER_LEN:
            return None
        return _trim_fcs(packet[_PRISM_HEADER_LEN:])

    if linktype == LINKTYPE_AVS:
        if len(packet) <= 64:
            return None
        return _trim_fcs(packet[64:])

    return None


# ------------------------------------------------------------------ conversion


def _network_row(ap) -> dict:
    return {
        "ssid": ap.ssid or "",
        "bssid": ap.bssid,
        "channel": int(ap.channel or 0),
        "encryption": ap.encryption or "",
        "hashlines": 0,
        "pmkid": 0,
        "eapol": 0,
        "pairs": [],
        "note": "",
    }


def convert(path: str) -> dict:
    """Convert one capture file into ``WPA*01``/``WPA*02`` lines.

    Returns a plain dict for the Java side::

        {ok, error, packets, eapol, beacons, networks, hashes, text, seconds}

    ``networks`` is one row per AP that had at least one handshake or PMKID,
    including the ones that turned out not to be crackable (``note`` says why).
    """
    started = time.monotonic()
    out = {
        "ok": False,
        "error": "",
        "packets": 0,
        "eapol": 0,
        "beacons": 0,
        "skipped_linktypes": 0,
        "networks": [],
        "hashes": 0,
        "text": "",
        "seconds": 0.0,
    }

    try:
        fh = open(path, "rb")
    except OSError:
        out["error"] = "unreadable"
        return out

    sink = WlanSink()
    seen: set[str] = set()
    lines: list[str] = []
    try:
        with fh:
            for linktype, record in iter_records(fh):
                frame = strip_link_layer(linktype, record)
                if not frame:
                    out["skipped_linktypes"] += 1
                    continue
                packet = WlanFrameParser.parse_80211_frame(frame, _RSSI_UNKNOWN)
                if packet is None:
                    continue
                out["packets"] += 1
                if isinstance(packet, EapolPacket):
                    out["eapol"] += 1
                elif isinstance(packet, BeaconPacket):
                    out["beacons"] += 1
                sink.update(packet, "capture", getattr(packet, "channel", None) or 1)
    except CaptureError as exc:
        out["error"] = str(exc)
        return out
    except Exception as exc:  # a truncated file must not read as "no hashes"
        out["error"] = f"parse_error: {exc}"
        return out

    if out["packets"] == 0:
        out["error"] = "no_80211_frames"
        return out

    for ap in sink.access_points.values():
        row = _network_row(ap)
        if not ap.ssid:
            row["note"] = "hidden_ssid"
        for handshake in ap.handshakes.values():
            if ap.ssid and handshake.pmkid:
                line = pmkid_hashline(ap.ssid, handshake)
                if line and line not in seen:
                    seen.add(line)
                    lines.append(line)
                    row["pmkid"] += 1
                    row["hashlines"] += 1
                    if "PMKID" not in row["pairs"]:
                        row["pairs"].append("PMKID")
            if not ap.ssid:
                continue
            for line in eapol_hashlines(ap.ssid, handshake):
                if not line or line in seen:
                    continue
                seen.add(line)
                lines.append(line)
                row["eapol"] += 1
                row["hashlines"] += 1
                parsed = parse_hc22000(line)
                label = parsed.pair_label if parsed is not None else ""
                if label and label not in row["pairs"]:
                    row["pairs"].append(label)
        if row["hashlines"] == 0:
            # Keep it only when the capture did show a handshake attempt, so the
            # screen can explain "M1 only" instead of hiding the network.
            captured = sum(1 for hs in ap.handshakes.values() if hs.messages)
            if not captured:
                continue
            row["note"] = row["note"] or "not_crackable"
        out["networks"].append(row)

    out["networks"].sort(key=lambda r: (-r["hashlines"], r["ssid"].lower()))
    out["hashes"] = len(lines)
    out["text"] = "\n".join(lines) + ("\n" if lines else "")
    out["ok"] = True
    out["seconds"] = time.monotonic() - started
    return out


def convert_to_file(src: str, dest: str) -> dict:
    """Convert a capture and write the ``.hc22000`` next to it.

    Java only needs a small summary, not the per-network rows: the cracker
    screen shows the hash file it just produced.
    """
    result = convert(src)
    summary = {
        "ok": result["ok"],
        "error": result["error"],
        "packets": result["packets"],
        "eapol": result["eapol"],
        "networks": len(result["networks"]),
        "hashes": result["hashes"],
        "seconds": result["seconds"],
    }
    if not result["ok"]:
        return summary
    if not result["text"]:
        summary["ok"] = False
        summary["error"] = "no_hashes"
        return summary
    try:
        with open(dest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(result["text"])
    except OSError:
        summary["ok"] = False
        summary["error"] = "unwritable"
    return summary
