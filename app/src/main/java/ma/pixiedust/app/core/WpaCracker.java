package ma.pixiedust.app.core;

import android.os.Handler;
import android.os.Looper;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The offline dictionary cracker: a hashcat {@code -m 22000} file plus a
 * wordlist, tried on the phone's CPU with the app's own WPA verifier.
 *
 * <p>Nothing here touches the radio, so a run never competes with a capture:
 * it keeps going while the user moves around the app, and stops only when it
 * finds the passphrase, runs out of candidates, or is told to stop.
 */
public final class WpaCracker {

    public interface Listener {
        /** Any state changed: progress, a result, the end of the run. */
        void onCrackState();
    }

    /** What a picked {@code .hc22000} file holds. */
    public static final class HashInfo {
        public boolean ok;
        public String error = "";
        public int valid;
        public int invalid;
        public final List<String> ssids = new ArrayList<>();
        public final List<String> bssids = new ArrayList<>();
        public final List<String> pairs = new ArrayList<>();
    }

    public interface HashInfoCallback {
        void onHashInfo(HashInfo info);
    }

    public interface WordCountCallback {
        void onWordCount(int total);
    }

    /** A capture file already turned into an {@code .hc22000} on disk. */
    public interface ConvertCallback {
        void onConverted(boolean ok, String error, int hashes);
    }

    /** A plain flag Python can poll; kept separate so JNI stays trivial. */
    public static final class StopFlag {
        volatile boolean stop;

        public boolean shouldStop() {
            return stop;
        }
    }

    private static final String MODULE = "pixie_android.cracker";

    private final Handler main = new Handler(Looper.getMainLooper());
    private final List<Listener> listeners = new ArrayList<>();
    private final ExecutorService prep = Executors.newSingleThreadExecutor();
    private final StopFlag stopFlag = new StopFlag();

    public volatile boolean running;
    public volatile boolean finished;
    public volatile boolean found;
    /**
     * The success card already fired for this result. Kept here, not in the
     * screen, so leaving and re-opening the cracker does not show it again.
     */
    public volatile boolean celebrated;
    public volatile boolean cancelled;
    public volatile int tried;
    public volatile int total;
    public volatile float speed;
    public volatile float seconds;
    public volatile String password = "";
    public volatile String ssid = "";
    public volatile String bssid = "";
    public volatile String kind = "";
    public volatile String error = "";
    public volatile String hashPath = "";
    public volatile String wordPath = "";
    /** The newest candidate the workers are testing, for the live word line. */
    public volatile String currentWord = "";
    /** What the user picked, for the two file rows. */
    public volatile String hashLabel = "";
    public volatile String wordLabel = "";
    /** Uptime when the current run started, for the terminal clock. */
    public volatile long startedAt;

    // ------------------------------------------------------------- listeners

    public void addListener(Listener listener) {
        if (!listeners.contains(listener)) {
            listeners.add(listener);
        }
    }

    public void removeListener(Listener listener) {
        listeners.remove(listener);
    }

    private void fire() {
        main.post(() -> {
            for (Listener listener : listeners) {
                listener.onCrackState();
            }
        });
    }

    // --------------------------------------------------------------- reading

    /**
     * Candidates per second the whole cracking engine reaches on this phone,
     * or 0 until it has been timed. Static because it describes the phone, not
     * a run, and one measurement serves every visit to the screen.
     *
     * This is the aggregate of every worker, measured with the same thread
     * count a real run uses. Timing one thread and multiplying by the core
     * count overstates the phone: the workers share the GIL, so eight threads
     * deliver about 5,800/s rather than 8 x 1,100.
     */
    public static volatile float engineRate;

    /** Times the core once; {@code onDone} runs on the UI thread either way. */
    public void measureEngine(final Runnable onDone) {
        if (engineRate > 0f || running) {
            main.post(onDone);
            return;
        }
        prep.submit(() -> {
            float rate = 0f;
            try {
                PyObject res = Python.getInstance()
                        .getModule("pixie_android.wpa_native")
                        .callAttr("bench", 0.25, threads());
                if (bool(res.callAttr("get", "available"))) {
                    rate = (float) doubleOf(res.callAttr("get", "rate"));
                }
            } catch (Throwable ignored) {
                // No core on this build or ABI: the estimate keeps its default.
            }
            if (rate > 0f) {
                engineRate = rate;
            }
            main.post(onDone);
        });
    }

    /** Parses a hash file off the UI thread; the callback runs on the UI thread. */
    public void inspect(String path, HashInfoCallback callback) {
        prep.submit(() -> {
            HashInfo info = new HashInfo();
            try {
                PyObject res = module().callAttr("inspect_hash_file", path);
                info.ok = bool(res.callAttr("get", "ok"));
                info.error = str(res.callAttr("get", "error"));
                info.valid = intOf(res.callAttr("get", "valid"));
                info.invalid = intOf(res.callAttr("get", "invalid"));
                PyObject networks = res.callAttr("get", "networks");
                for (PyObject net : networks.asList()) {
                    info.ssids.add(str(net.callAttr("get", "ssid")));
                    info.bssids.add(str(net.callAttr("get", "bssid")));
                    info.pairs.add(str(net.callAttr("get", "pairs")));
                }
            } catch (Throwable t) {
                info.ok = false;
                info.error = message(t);
            }
            main.post(() -> callback.onHashInfo(info));
        });
    }

    /**
     * Counts candidates for a word source off the UI thread. A picked file is a
     * path; the generated sources are the tokens {@code builtin}, {@code ssid}
     * and {@code mask:?d?d...}, and {@code hashPath} is what the SSID variants
     * are built from.
     */
    public void countWords(String path, String hashPath, WordCountCallback callback) {
        prep.submit(() -> {
            int counted = 0;
            try {
                counted = intOf(module().callAttr("count_words", path,
                        hashPath == null ? "" : hashPath));
            } catch (Throwable ignored) {
                // An unreadable file simply counts as empty; the screen says so.
            }
            int value = counted;
            main.post(() -> callback.onWordCount(value));
        });
    }

    // ------------------------------------------------------------------- run

    /**
     * Turns a {@code .pcap}/{@code .pcapng}/{@code .cap} into an
     * {@code .hc22000} before a run: the capture itself is far too slow to scan
     * per candidate, the hash file is what the cracker needs.
     */
    public void convertCapture(String source, String dest, ConvertCallback callback) {
        prep.submit(() -> {
            boolean ok = false;
            String error = "";
            int hashes = 0;
            try {
                PyObject result = Python.getInstance()
                        .getModule("pixie_android.capture_convert")
                        .callAttr("convert_to_file", source, dest);
                ok = bool(result.callAttr("get", "ok"));
                error = str(result.callAttr("get", "error"));
                hashes = intOf(result.callAttr("get", "hashes"));
            } catch (Throwable exc) {
                error = exc.getMessage() == null ? "convert_failed" : exc.getMessage();
            }
            boolean done = ok;
            String why = error;
            int lines = hashes;
            main.post(() -> callback.onConverted(done, why, lines));
        });
    }

    public void start(String hashes, String words, int candidates) {
        if (running) {
            return;
        }
        hashPath = hashes;
        wordPath = words;
        password = "";
        ssid = "";
        bssid = "";
        kind = "";
        error = "";
        tried = 0;
        total = candidates;
        speed = 0f;
        seconds = 0f;
        found = false;
        celebrated = false;
        cancelled = false;
        finished = false;
        running = true;
        startedAt = android.os.SystemClock.uptimeMillis();
        currentWord = "";
        stopFlag.stop = false;
        fire();

        Thread thread = new Thread(this::run, "wpa-cracker");
        thread.setDaemon(true);
        thread.start();
    }

    public void stop() {
        stopFlag.stop = true;
        fire();
    }

    /** A new hash file or wordlist invalidates whatever the last run found. */
    public void clearResult() {
        if (running) {
            return;
        }
        found = false;
        celebrated = false;
        cancelled = false;
        finished = false;
        password = "";
        ssid = "";
        bssid = "";
        kind = "";
        error = "";
        tried = 0;
        speed = 0f;
        seconds = 0f;
        startedAt = 0L;
        currentWord = "";
        fire();
    }

    /** Called by Python, on the run thread, whenever a new candidate is tried. */
    @SuppressWarnings("unused")
    public void onWord(String word) {
        currentWord = word;
    }

    /** Called by Python, on the run thread, a few times a second. */
    @SuppressWarnings("unused")
    public void onProgress(int count, int size, float rate) {
        tried = count;
        total = size;
        speed = rate;
        seconds = 0f;
        fire();
    }

    private void run() {
        try {
            PyObject cb = Python.getInstance().getModule("pixie_android.android_cb");
            PyObject res = module().callAttr("crack",
                    hashPath, wordPath, threads(), total,
                    cb.callAttr("wrap_progress", this),
                    cb.callAttr("wrap_stop", stopFlag),
                    cb.callAttr("wrap_word", this));

            boolean ok = bool(res.callAttr("get", "ok"));
            if (!ok) {
                error = str(res.callAttr("get", "error"));
            }
            found = bool(res.callAttr("get", "found"));
            cancelled = bool(res.callAttr("get", "cancelled"));
            password = str(res.callAttr("get", "password"));
            ssid = str(res.callAttr("get", "ssid"));
            bssid = str(res.callAttr("get", "bssid"));
            kind = str(res.callAttr("get", "kind"));
            tried = intOf(res.callAttr("get", "tried"));
            total = intOf(res.callAttr("get", "total"));
            seconds = (float) doubleOf(res.callAttr("get", "seconds"));
        } catch (Throwable t) {
            error = message(t);
        } finally {
            running = false;
            finished = true;
            speed = 0f;
            currentWord = "";
            fire();
        }
    }

    private static int threads() {
        // The cracker's own cap used to be cores-1, capped at four, which
        // quietly halved the speed of the ARMv8 SHA-1 core: 4 threads measured
        // ~2,900 guesses/s on a Redmi Note 9 against ~5,000+ on eight. Cores
        // are cheap here and the loop is arithmetic-bound, so use them.
        int cores = Runtime.getRuntime().availableProcessors();
        return Math.max(1, Math.min(8, cores));
    }

    private PyObject module() {
        return Python.getInstance().getModule(MODULE);
    }

    // ---------------------------------------------------------------- helpers

    private static boolean bool(PyObject value) {
        return value != null && value.toBoolean();
    }

    private static String str(PyObject value) {
        return value == null ? "" : value.toString();
    }

    private static int intOf(PyObject value) {
        return value == null ? 0 : value.toInt();
    }

    private static double doubleOf(PyObject value) {
        return value == null ? 0d : value.toDouble();
    }

    private static String message(Throwable t) {
        String text = t.getMessage();
        return text == null || text.trim().isEmpty() ? t.getClass().getSimpleName() : text;
    }
}
