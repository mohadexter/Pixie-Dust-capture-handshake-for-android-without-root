"""Fast PMK derivation behind a tiny native core.

A WPA candidate costs 4096 rounds of PBKDF2-HMAC-SHA1 -- 8192 SHA-1
compressions of a 64-byte block.  That is the whole cost of a guess, so it is
the only thing worth writing in C.

``libwpa.so`` (built with zig, no NDK, no libc dependency) derives four PMKs at
once: four passwords for one SSID travel through the rounds in one 128-bit
vector, because the salt block is identical in every lane and only the HMAC
pads differ.  Four candidates therefore cost roughly what one costs in plain C.

This module is the only place that knows about the native library.  There are
two builds of it: ``libwpa.so`` (portable NEON) and ``libwpa_ce.so`` (the same
source plus an ARMv8 SHA-1 section that interleaves four lanes, ~4x faster
per core).  The
crypto build is only offered to a CPU whose /proc/cpuinfo advertises ``sha1``
on every core, since those instructions trap where they are missing.

Everything here is optional: if no library is present, none will load, or one
produces even a single wrong PMK in the self test, :data:`AVAILABLE` stays
false and the caller falls back to :func:`hashlib.pbkdf2_hmac`, which is
correct but slower.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import threading
import time

# Four lanes is what the vector core does in one pass.
LANES = 4

# Each password slot in the native call is 64 bytes.
SLOT = 64

# The library exports exactly one symbol and returns 0 on success.
_SYMBOL = "wpa_pmk_batch"

AVAILABLE = False
WHY = "not attempted"

# Which file actually answered, for the speed screen and for bug reports.
VARIANT = ""

_lib = None
_fn = None

# Reused per thread so a batch does not allocate; a 4096-round derivation is
# milliseconds and malloc is nanoseconds, but the buffers also keep the ctypes
# marshalling simple.
_local = None


class _Buffers(object):
    __slots__ = ("pw", "lens", "out", "ssid")

    def __init__(self):
        self.pw = ctypes.create_string_buffer(SLOT * LANES)
        self.lens = (ctypes.c_uint32 * LANES)()
        self.out = ctypes.create_string_buffer(32 * LANES)
        self.ssid = ctypes.create_string_buffer(33)


def _local_buffers():
    global _local

    local = _local
    if local is None:
        local = threading.local()
        _local = local
    if getattr(local, "buffers", None) is None:
        local.buffers = _Buffers()
    return local.buffers


def _sha1_extension():
    """True if /proc/cpuinfo says every core can run ARMv8's SHA-1 instructions.

    There is one Features line per core, and a big.LITTLE phone that had the
    extension only on its big cores is rejected here on purpose: a worker thread
    cannot choose which core it lands on, and the instruction traps where it is
    missing.  An x86 desktop has no such lines and takes the portable core.
    """
    try:
        with open("/proc/cpuinfo", "r") as fh:
            features = [line.split(":", 1)[1].split()
                        for line in fh if line.startswith("Features")]
    except OSError:
        return False
    return bool(features) and all("sha1" in words for words in features)


def _library_names():
    """Which sonames to try, best first.

    ``libwpa_ce.so`` is the same source built with the ARMv8 crypto section, so
    it is only offered when the CPU can execute it; ``libwpa.so`` stays the
    portable fallback and is also the one that gets checked when the crypto
    build somehow disappoints (wrong answer or no speed-up).
    """
    if _sha1_extension():
        return ("libwpa_ce.so", "libwpa.so")
    return ("libwpa.so",)


def _native_dirs():
    """Places to look for the library, most specific first.

    ``PIXIEDUST_WPA_LIB`` lets a desktop run point at a local build of the same
    source, which is how the binding is tested without a phone.  On Android the
    linker resolves a bare soname from the calling app's native library
    directory; ``/proc/self/maps`` is the fallback for the odd build where that
    namespace is not in effect -- it shows the absolute path of every library
    already loaded into us.
    """
    override = os.environ.get("PIXIEDUST_WPA_LIB")
    if override:
        yield override
    names = _library_names()
    for name in names:
        yield name
    try:
        found = set()
        with open("/proc/self/maps", "r") as fh:
            for line in fh:
                cut = line.find("/data/app/")
                if cut < 0:
                    continue
                path = line[cut:].strip()
                if path.endswith(".so") and "/lib/" in path:
                    found.add(os.path.dirname(path))
        for directory in sorted(found):
            for name in names:
                yield os.path.join(directory, name)
    except OSError:
        return


def _bind():
    """Loads the library and checks it against hashlib."""
    global _lib, _fn, AVAILABLE, WHY, VARIANT

    errors = []
    for name in _native_dirs():
        try:
            lib = ctypes.CDLL(name)
            fn = getattr(lib, _SYMBOL)
        except (OSError, AttributeError) as exc:
            errors.append("%s: %s" % (os.path.basename(name), exc))
            continue

        fn.restype = ctypes.c_int
        fn.argtypes = [
            ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_uint32,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_char_p,
        ]

        _lib, _fn = lib, fn
        bad = _self_check()
        if bad:
            _lib = _fn = None
            errors.append("%s: %s" % (os.path.basename(name), bad))
            continue

        AVAILABLE = True
        VARIANT = os.path.basename(name)
        WHY = "ok"
        return

    _lib = _fn = None
    VARIANT = ""
    AVAILABLE = False
    WHY = "; ".join(errors) if errors else "no usable libwpa in the package"


def _self_check():
    """Returns "" if the core agrees with hashlib and is worth loading.

    Correctness first: every probe is compared bit for bit.  Then speed, on the
    same thread and the same probes, because a core that were slower than the
    library it replaces would be a regression -- better to leave it unused and
    say so than to ship a slower cracker on one odd device.
    """
    probes = [
        (b"password", b"IEEE802.11"),
        (b"12345678", b"home"),
        (b"a" * 63, b""),
        (b"", b"x" * 32),
        (b"\x00\x01\x02\x03", bytes(range(32))),
    ]
    native_seconds = 0.0
    python_seconds = 0.0
    try:
        for index, (word, essid) in enumerate(probes):
            started = time.monotonic()
            got = _native_batch([word] * LANES, essid)
            mid = time.monotonic()
            want = hashlib.pbkdf2_hmac("sha1", word, essid, 4096, 32)
            ended = time.monotonic()

            if got is None:
                return "native call refused to run"
            for pmk in got:
                if pmk != want:
                    return "self test failed for %d-byte password" % len(word)

            if index:  # the first probe is warm-up, not evidence
                native_seconds += (mid - started) / LANES
                python_seconds += ended - mid
    except Exception as exc:  # a segfault cannot be caught, everything else can
        return "self test raised %s" % (exc,)

    if native_seconds > python_seconds * 0.9:
        count = len(probes) - 1  # the first probe is warm-up
        return "not faster than hashlib (%.0f/s vs %.0f/s)" % (
            count / native_seconds if native_seconds else 0.0,
            count / python_seconds if python_seconds else 0.0)
    return ""


def _python_batch(words, essid):
    """The always-correct path, used before binding and whenever the core cannot."""
    return [hashlib.pbkdf2_hmac("sha1", w, essid, 4096, 32) for w in words]


def _native_batch(words, essid):
    """Runs the loaded core on 1..LANES words and returns the PMKs.

    The caller has already checked lengths.  Returns None if the core reported
    failure, so the caller can fall back.  This deliberately ignores
    :data:`AVAILABLE`: the self check has to time the real library before the
    module is willing to advertise it.
    """
    buf = _local_buffers()
    # The vector path always runs four lanes; repeat the last candidate to fill
    # the spare slots and drop its results afterwards.
    padded = list(words) + [words[-1]] * (LANES - len(words))
    for lane, word in enumerate(padded):
        buf.pw[SLOT * lane:SLOT * lane + len(word)] = word
        buf.lens[lane] = len(word)

    buf.ssid[0:len(essid)] = essid
    rc = _fn(buf.pw, buf.lens, LANES, buf.ssid, len(essid), buf.out)
    if rc != 0:
        return None

    raw = buf.out.raw
    return [raw[32 * lane:32 * lane + 32] for lane in range(len(words))]


def derive(words, essid):
    """PMKs for 1..4 passwords under one ESSID.

    ``essid`` is bytes (the salt).  Falls back to hashlib when the library is
    not usable, so callers never need to know which path ran.
    """
    count = len(words)
    if count <= 0:
        return []
    if count > LANES:
        raise ValueError("at most %d candidates per call" % LANES)

    if not AVAILABLE:
        return _python_batch(words, essid)
    if len(essid) > 32 or any(len(word) > SLOT for word in words):
        return _python_batch(words, essid)

    pmks = _native_batch(words, essid)
    return pmks if pmks is not None else _python_batch(words, essid)


_bind()


def bench(seconds=1.2, threads=1):
    """PMKs/s through the same call the cracker makes, with ``threads`` workers.

    The rate is the aggregate of every worker, not a per-thread figure: the
    workers contend for the GIL exactly as they do during a run, so this is the
    number the crack screen really sustains.  Callers that want the whole
    engine's pace pass the same thread count their run will use and use the
    result as-is.
    """
    if not AVAILABLE:
        return {"available": False, "why": WHY, "rate": 0.0, "core": "",
                "threads": 1}

    threads = max(1, min(8, int(threads or 1)))
    words = [b"speedtest%d" % lane for lane in range(LANES)]
    essid = b"PixieDustBench"
    derive(words, essid)  # warm the code path before the clock starts

    done = [0] * threads

    def worker(slot):
        count = 0
        while time.monotonic() < deadline:
            derive(words, essid)  # four PMKs per call
            count += LANES
        done[slot] = count

    started = time.monotonic()
    deadline = started + seconds
    pool = [threading.Thread(target=worker, args=(slot,), daemon=True)
            for slot in range(threads)]
    for thread in pool:
        thread.start()
    for thread in pool:
        thread.join()
    elapsed = time.monotonic() - started
    return {"available": True, "why": "ok", "core": VARIANT,
            "threads": threads,
            "rate": sum(done) / elapsed if elapsed > 0 else 0.0}
