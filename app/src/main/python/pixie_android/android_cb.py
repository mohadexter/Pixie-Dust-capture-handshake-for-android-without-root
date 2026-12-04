"""Bridge a Java log sink to a plain Python callable.

Java objects are not directly callable from Python, so the Android layer hands
us an object with a public ``onLog(String)`` method and we expose a Python
function that forwards to it.
"""


def wrap(sink):
    def _callback(line):
        try:
            sink.onLog(str(line))
        except Exception:  # never let UI logging break the WPS session
            pass

    return _callback


def wrap_progress(sink):
    """The cracker's beat: (tried, total, speed) -> the screen."""
    def _callback(tried, total, speed):
        try:
            sink.onProgress(int(tried), int(total), float(speed))
        except Exception:  # a closed screen must never stop a run
            pass

    return _callback


def wrap_word(sink):
    """The newest candidate: (password) -> the live word on screen."""
    def _callback(word):
        try:
            sink.onWord(str(word))
        except Exception:  # a closed screen must never stop a run
            pass

    return _callback


def wrap_stop(flag):
    """A Java flag read as a plain callable, polled every report interval."""
    def _callback():
        try:
            return bool(flag.shouldStop())
        except Exception:
            return False

    return _callback
