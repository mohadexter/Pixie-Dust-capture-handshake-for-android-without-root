"""Offline WPA/WPA2 dictionary cracker for hashcat ``-m 22000`` files.

The verifier is already in the app: :func:`read_hc22000` parses every
``WPA*01``-``WPA*04`` line and :class:`PreparedLine` decides whether a PMK
cracks it (key versions 1-3, PMKID, FT-PSK, and the ANonce corrections
hashcat 8 applies).  Only the *search* lives here: PBKDF2-HMAC-SHA1 with 4096 rounds,
spread over a few CPU threads.

No radio, no root, no OpenCL, no network.  This is arithmetic on two files the
user picked, and it never leaves the phone.
"""
from __future__ import annotations

import os
import re
import string
import threading
import time
from pathlib import Path

from pixie_android import wpa_native
from wifit3.crack.hc22000_format import read_hc22000
from wifit3.crack.passwords import DEFAULT_PASSWORDS_PATH, ssid_variants
from wifit3.crack.wpa_psk import PreparedLine

# One work item is small enough to keep the cores fed and large enough that the
# per-chunk lock is noise next to a 4096-round PBKDF2.
CHUNK_WORDS = 256

# How often the caller is told about progress.  Faster than this only burns
# battery on JNI calls the eye cannot follow anyway.
REPORT_SECONDS = 0.25

# Every core, because the native core is arithmetic-bound and leaving cores
# idle costs more than the heat saved.  Measured on a Redmi Note 9 (2xA75 +
# 6xA55): the portable core held ~1,500/s on 8 threads; the ARMv8 SHA-1 build
# reaches ~4,900/s in this cracker, close to the ~5,400/s the bare core hits
# when nothing else touches the GIL.
MAX_THREADS = 8

# The cracker's two "virtual wordlists": a file the user picked is a path, but
# these are generated on the fly and never touch the disk.
BUILTIN_SOURCE = "builtin"
SSID_SOURCE = "ssid"
MASK_PREFIX = "mask:"

# A mask this large costs hours on a phone (~6,000 guesses/s), so the screen
# refuses anything above it.  10^7 is seven digits: about 28 minutes at that rate.
MAX_MASK_KEYSPACE = 10_000_000

_HEX64 = re.compile(rb"[0-9a-fA-F]{64}")

_MASK_CHARSETS = {
    "d": string.digits,
    "l": string.ascii_lowercase,
    "u": string.ascii_uppercase,
    "s": " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~",
    "a": string.ascii_letters + string.digits + " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~",
}



def _word_of(raw: bytes) -> bytes:
    """One line of a wordlist as the candidate hashcat would try."""
    return raw.rstrip(b"\r\n")


def _plausible(word: bytes) -> bool:
    """Whether this candidate can be a WPA passphrase at all.

    The standard allows 8-63 octets, or a raw 64-hex PMK.  Skipping the rest
    saves a 4096-round PBKDF2 on every ``1234`` and ``admin`` in a real list.
    """
    if 8 <= len(word) <= 63:
        return True
    return len(word) == 64 and _HEX64.fullmatch(word) is not None


def _raw_pmk(word: bytes):
    """The PMK itself when the line is a 64-hex key, else None.

    A raw PMK needs no derivation, so it never goes through the native batch.
    """
    if len(word) == 64 and _HEX64.fullmatch(word):
        return bytes.fromhex(word.decode("ascii"))
    return None


def _derive(words, essid):
    """PMKs for a small batch of candidates under one ESSID.

    One or four at a time: the native core works on four lanes, and one lane of
    spare work is cheaper than falling back to a scalar 4096-round PBKDF2.
    """
    return wpa_native.derive(words, essid)


def _pmk(word: bytes, essid: bytes) -> bytes:
    """PMK for one candidate: a 64-hex line is the PMK itself, else PBKDF2."""
    raw = _raw_pmk(word)
    if raw is not None:
        return raw
    return _derive([word], essid)[0]


def _decode(word: bytes) -> str:
    return word.decode("utf-8", errors="replace")


class _GeneratedSource:
    """A wordlist that is produced on the fly, exposing the one method the
    workers use on a real file: ``readline()``."""

    def __init__(self, lines) -> None:
        self._lines = lines

    def readline(self, *_args) -> bytes:
        try:
            return next(self._lines)
        except StopIteration:
            return b""

    def close(self) -> None:
        self._lines = iter(())


def _essid_list(hash_path: str) -> list[str]:
    """The ESSIDs in a hash file, once each; the seed of the SSID wordlist."""
    out: list[str] = []
    for _raw, line in read_hc22000(hash_path):
        if line.ssid and line.ssid not in out:
            out.append(line.ssid)
    return out


def _ssid_lines(ssids: list[str]):
    """Every password wifit3 builds from an SSID, streamed and de-duplicated."""
    seen: set[str] = set()
    for ssid in ssids:
        for psk in ssid_variants(ssid):
            if psk in seen:
                continue
            seen.add(psk)
            yield psk.encode("utf-8", "ignore") + b"\n"


def _mask_tokens(pattern: str):
    """``?d?d?l`` -> [(set, digits), (set, digits), (set, lowercase)]."""
    tokens = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if char == "?" and index + 1 < len(pattern):
            code = pattern[index + 1]
            if code == "?":
                tokens.append(("lit", "?"))
                index += 2
                continue
            charset = _MASK_CHARSETS.get(code)
            if charset is None:
                raise ValueError("mask_bad_charset")
            tokens.append(("set", charset))
            index += 2
            continue
        tokens.append(("lit", char))
        index += 1
    if not tokens:
        raise ValueError("mask_empty")
    return tokens


def _mask_keyspace(pattern: str) -> int:
    total = 1
    for kind, value in _mask_tokens(pattern):
        total *= len(value) if kind == "set" else 1
    return total


def _mask_lines(pattern: str):
    import itertools

    pools = [tuple(value) if kind == "set" else (value,) for kind, value in _mask_tokens(pattern)]
    for combo in itertools.product(*pools):
        yield "".join(combo).encode("utf-8", "ignore") + b"\n"


def _source_exists(path: str, hash_path: str) -> bool:
    if path == BUILTIN_SOURCE:
        return DEFAULT_PASSWORDS_PATH.is_file()
    if path == SSID_SOURCE:
        return bool(_essid_list(hash_path))
    if path.startswith(MASK_PREFIX):
        try:
            return _mask_keyspace(path[len(MASK_PREFIX):]) > 0
        except ValueError:
            return False
    return os.path.isfile(path)


def _open_source(path: str, hash_path: str):
    if path == BUILTIN_SOURCE:
        return open(DEFAULT_PASSWORDS_PATH, "rb", buffering=1024 * 1024)
    if path == SSID_SOURCE:
        return _GeneratedSource(_ssid_lines(_essid_list(hash_path)))
    if path.startswith(MASK_PREFIX):
        return _GeneratedSource(_mask_lines(path[len(MASK_PREFIX):]))
    return open(path, "rb", buffering=1024 * 1024)


def count_words(path: str, hash_path: str = "") -> int:
    """Number of candidates the screen should expect from this word source.

    A real wordlist is counted in big blocks instead of line by line: a
    14-million-line rockyou would otherwise take seconds of Python before the
    screen can say anything.  The generated sources know their own size.
    """
    if path == BUILTIN_SOURCE:
        return _count_file(str(DEFAULT_PASSWORDS_PATH))
    if path == SSID_SOURCE:
        return sum(1 for _line in _ssid_lines(_essid_list(hash_path)))
    if path.startswith(MASK_PREFIX):
        try:
            keyspace = _mask_keyspace(path[len(MASK_PREFIX):])
        except ValueError:
            return 0
        # Keep the number in Java's int range; the screen only needs to know
        # that a too-large mask was refused, not its exact astronomic size.
        return keyspace if keyspace <= MAX_MASK_KEYSPACE else MAX_MASK_KEYSPACE + 1
    return _count_file(path)


def _count_file(path: str) -> int:
    total = 0
    last = b"\n"
    try:
        with open(path, "rb", buffering=1024 * 1024) as fh:
            while True:
                block = fh.read(1024 * 1024)
                if not block:
                    break
                total += block.count(b"\n")
                last = block[-1:]
    except OSError:
        return 0
    if last != b"\n":
        total += 1
    return total


def inspect_hash_file(path: str) -> dict:
    """What a ``.hc22000`` file holds, in the shape the screen shows."""
    out = {"ok": False, "error": "", "valid": 0, "invalid": 0, "networks": []}
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        out["error"] = "unreadable"
        return out

    valid = read_hc22000(path)
    out["valid"] = len(valid)
    if not valid:
        out["error"] = "no_valid_hashes"
        return out

    raw_lines = [line.strip() for line in text.splitlines()]
    out["invalid"] = max(0, sum(1 for line in raw_lines if line) - len(valid))

    seen: dict = {}
    for _raw, line in valid:
        key = (line.ssid, line.bssid)
        pairs = seen.setdefault(key, [])
        label = line.pair_label
        if label not in pairs:
            pairs.append(label)

    out["networks"] = [
        {"ssid": ssid, "bssid": bssid, "pairs": ", ".join(pairs)}
        for (ssid, bssid), pairs in seen.items()
    ]
    out["ok"] = True
    return out


def crack(hash_path: str, word_path: str, threads: int = 2, total: int = 0,
          on_progress=None, should_stop=None, on_word=None) -> dict:
    """Try every candidate in ``word_path`` against the hashes in ``hash_path``.

    ``on_progress(tried, total, speed)`` is called a few times a second and
    ``on_word(text)`` every time the newest candidate changes, so the screen can
    scroll real password guesses without the terminal filling up.
    ``should_stop()`` is polled on the same beat.  Returns a plain dict so the
    Java side can read it without knowing Python types.
    """
    started = time.monotonic()
    result = {
        "ok": False,
        "error": "",
        "found": False,
        "cancelled": False,
        "password": "",
        "ssid": "",
        "bssid": "",
        "kind": "",
        "tried": 0,
        "total": 0,
        "seconds": 0.0,
        "threads": 0,
        "engine": "",
    }

    entries = read_hc22000(hash_path)
    if not entries:
        result["error"] = "no_valid_hashes"
        return result
    if not _source_exists(word_path, hash_path):
        result["error"] = "wordlist_unreadable"
        return result
    if word_path.startswith(MASK_PREFIX):
        # The screen refuses an oversized mask already; this is the same rule
        # one layer down, so nothing can start a multi-hour run by accident.
        try:
            keyspace = _mask_keyspace(word_path[len(MASK_PREFIX):])
        except ValueError:
            result["error"] = "empty_wordlist"
            return result
        if keyspace > MAX_MASK_KEYSPACE:
            result["error"] = "mask_too_large"
            return result

    # The PMK is the same for every line of one ESSID, so derive it once per
    # network and then test every line that network has.  Each line is parsed
    # and pre-hashed once here, not once per candidate.
    groups: dict = {}
    for _raw, line in entries:
        groups.setdefault(line.essid, []).append(line)
    groups = [(bytes.fromhex(essid), [PreparedLine(line) for line in lines])
              for essid, lines in groups.items()]

    if total <= 0:
        total = count_words(word_path, hash_path)
    if total <= 0:
        result["error"] = "empty_wordlist"
        return result

    threads = max(1, min(MAX_THREADS, int(threads or 1)))
    result["total"] = total
    result["threads"] = threads
    if wpa_native.AVAILABLE:
        result["engine"] = "native-sha1" if "ce" in wpa_native.VARIANT else "native"
    else:
        result["engine"] = "python"

    lock = threading.Lock()
    abort = threading.Event()
    # ``tried`` counts the lines read (what the progress bar measures) and
    # ``tested`` the candidates that really cost a derivation, so the speed on
    # screen is not inflated by the short words no WPA key can be.
    state = {"tried": 0, "tested": 0, "found": None, "error": "", "word": None}

    fh = _open_source(word_path, hash_path)
    read_lock = threading.Lock()

    def next_chunk():
        with read_lock:
            chunk = []
            for _ in range(CHUNK_WORDS):
                raw = fh.readline()
                if not raw:
                    break
                chunk.append(_word_of(raw))
            return chunk

    def match(pmk, word, prepared_lines):
        """Records the first line this PMK cracks; True means stop."""
        for prepared in prepared_lines:
            if prepared.matches(pmk):
                with lock:
                    if state["found"] is None:
                        state["found"] = (word, prepared.line)
                abort.set()
                return True
        return False

    def run_batch(words):
        """Derives this batch for every ESSID and tests it. True = found."""
        for essid, lines in groups:
            for pmk, word in zip(_derive(words, essid), words):
                if match(pmk, word, lines):
                    return True
                if abort.is_set():
                    return False
        return False

    def worker():
        try:
            while not abort.is_set():
                chunk = next_chunk()
                if not chunk:
                    return
                batch = []
                for word in chunk:
                    usable = _plausible(word)
                    with lock:
                        state["tried"] += 1
                        if usable:
                            state["tested"] += 1
                    if not usable:
                        continue

                    raw = _raw_pmk(word)
                    if raw is not None:
                        state["word"] = word
                        for essid, lines in groups:
                            if match(raw, word, lines):
                                return
                        continue

                    batch.append(word)
                    if len(batch) == wpa_native.LANES:
                        state["word"] = batch[-1]
                        if run_batch(batch):
                            return
                        batch = []
                    if abort.is_set():
                        return

                if batch and not abort.is_set():
                    state["word"] = batch[-1]
                    if run_batch(batch):
                        return
        except BaseException as exc:  # a crashed worker must not look like "not found"
            with lock:
                if not state["error"]:
                    state["error"] = str(exc) or exc.__class__.__name__
            abort.set()

    pool = [threading.Thread(target=worker, name="wpa-crack-%d" % i, daemon=True)
            for i in range(threads)]
    for thread in pool:
        thread.start()

    last_tested, last_at = 0, time.monotonic()
    last_word = None
    next_report = 0.0
    try:
        while any(thread.is_alive() for thread in pool):
            if should_stop is not None:
                try:
                    if should_stop():
                        abort.set()
                except Exception:
                    pass
            # Waking 30 times a second keeps the on-screen password moving at
            # the speed of the run.  Reading one bytes reference is free, and
            # the progress callback itself still fires four times a second.
            time.sleep(0.033)
            word = state["word"]
            if word is not None and on_word is not None:
                text = _decode(word)
                if text != last_word:
                    last_word = text
                    try:
                        on_word(text)
                    except Exception:
                        pass
            now = time.monotonic()
            if now < next_report:
                continue
            next_report = now + REPORT_SECONDS
            tried = state["tried"]
            tested = state["tested"]
            speed = (tested - last_tested) / (now - last_at) if now > last_at else 0.0
            last_tested, last_at = tested, now
            if on_progress is not None:
                try:
                    on_progress(tried, total, speed)
                except Exception:
                    pass
    finally:
        for thread in pool:
            thread.join(timeout=2.0)
        try:
            fh.close()
        except Exception:
            pass

    found = state["found"]
    result["ok"] = True
    result["tried"] = state["tried"]
    result["seconds"] = time.monotonic() - started
    result["cancelled"] = bool(found is None and abort.is_set())
    if state["error"]:
        result["error"] = state["error"]
    if found is not None:
        word, line = found
        result["found"] = True
        result["password"] = _decode(word)
        result["ssid"] = line.ssid
        result["bssid"] = line.bssid
        result["kind"] = line.pair_label

    if on_progress is not None:
        try:
            on_progress(state["tried"], total, 0.0)
        except Exception:
            pass
    return result
