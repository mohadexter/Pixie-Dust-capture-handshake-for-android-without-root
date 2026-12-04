"""Hash-file toolbox: merge, de-duplicate and export ``.hc22000`` files.

The app writes one hash file per capture, so after a few sessions the phone
holds a pile of small files with overlapping networks.  This module is the
offline equivalent of ``hcxhashtool``'s most used action: read them all, keep
one copy of every distinct hashline, and say what is inside.

Nothing here touches the radio, the network or the disk outside the files the
user picked.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

from wifit3.crack.hc22000_format import Hc22000Line, hashline_id, parse_hc22000


def _rows(lines: list[tuple[str, Hc22000Line]]) -> list[dict]:
    """One row per network, with the hashline types it carries."""
    networks: dict[tuple[str, str], dict] = {}
    for _raw, line in lines:
        key = (line.ssid, line.bssid)
        row = networks.get(key)
        if row is None:
            row = {
                "ssid": line.ssid,
                "bssid": line.bssid,
                "hashes": 0,
                "pmkid": 0,
                "eapol": 0,
                "pairs": [],
            }
            networks[key] = row
        row["hashes"] += 1
        if line.is_pmkid:
            row["pmkid"] += 1
            label = "PMKID"
        else:
            row["eapol"] += 1
            label = line.pair_label
        if label and label not in row["pairs"]:
            row["pairs"].append(label)
    out = list(networks.values())
    out.sort(key=lambda r: (-r["hashes"], r["ssid"].lower()))
    return out


def merge(paths) -> dict:
    """Merge several ``.hc22000`` files into one de-duplicated set.

    ``paths`` is a list, or a newline-separated string (what the Java side can
    pass across the Chaquopy boundary without worrying about list conversion).

    Returns ``{ok, error, files, hashes, invalid, networks, text, csv}`` for the
    Java side.  A file that cannot be read is skipped; only an empty result is
    an error.
    """
    if isinstance(paths, str):
        paths = [p for p in paths.splitlines() if p.strip()]
    out = {
        "ok": False,
        "error": "",
        "files": 0,
        "hashes": 0,
        "invalid": 0,
        "networks": [],
        "text": "",
        "csv": "",
    }
    kept: dict[str, str] = {}
    parsed: list[tuple[str, Hc22000Line]] = []
    for path in paths or []:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        out["files"] += 1
        for raw in text.splitlines():
            raw = raw.strip()
            if not raw:
                continue
            line = parse_hc22000(raw)
            if line is None:
                out["invalid"] += 1
                continue
            key = hashline_id(raw)
            if key in kept:
                continue
            kept[key] = raw
            parsed.append((raw, line))

    if not parsed:
        out["error"] = "no_valid_hashes"
        return out

    out["hashes"] = len(parsed)
    out["networks"] = _rows(parsed)
    out["text"] = "\n".join(raw for raw, _line in parsed) + "\n"
    out["csv"] = to_csv(parsed)
    out["ok"] = True
    return out


def to_csv(lines: list[tuple[str, Hc22000Line]]) -> str:
    """A spreadsheet row per hash: what it is, for which network, from which client."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["ssid", "bssid", "client", "type", "message_pair", "essid_hex"])
    for _raw, line in lines:
        writer.writerow([
            line.ssid,
            line.bssid,
            line.mac_sta,
            "PMKID" if line.is_pmkid else "EAPOL",
            line.pair_label,
            line.essid,
        ])
    return buffer.getvalue()
