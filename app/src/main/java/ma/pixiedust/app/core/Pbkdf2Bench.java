package ma.pixiedust.app.core;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

/**
 * Measures how fast this phone derives WPA PMKs through the platform's own
 * PBKDF2 (Conscrypt/BoringSSL, backed by the ARM SHA-1 instructions where the
 * core has them) instead of through Chaquopy's Python layer.
 *
 * <p>One candidate is exactly one PBKDF2-HMAC-SHA1 with 4096 rounds, so the
 * number this prints is the ceiling a Java-side cracking loop could reach: no
 * guesses, no extrapolation from a desktop.
 */
public final class Pbkdf2Bench {

    /** One completed measurement. */
    public static final class Result {
        public final int cores;
        public final int threads;
        public final double single;
        public final double multi;
        public final String provider;

        Result(int cores, int threads, double single, double multi, String provider) {
            this.cores = cores;
            this.threads = threads;
            this.single = single;
            this.multi = multi;
            this.provider = provider;
        }
    }

    public interface Callback {
        void onDone(Result result);

        void onError(Exception error);
    }

    private static final byte[] SALT = "PixieDustBench".getBytes(StandardCharsets.UTF_8);
    private static final int ROUNDS = 4096;
    private static final int BITS = 256;

    private Pbkdf2Bench() {
    }

    /** Runs the measurement off the UI thread; the callback arrives there. */
    public static void run(final Callback callback) {
        new Thread(() -> {
            try {
                callback.onDone(measure());
            } catch (Exception e) {
                callback.onError(e);
            }
        }, "pbkdf2-bench").start();
    }

    private static Result measure() throws Exception {
        SecretKeyFactory factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA1");
        String provider = factory.getProvider() == null ? "?" : factory.getProvider().getName();
        int cores = Runtime.getRuntime().availableProcessors();
        // The same cap the cracker uses, so the multi-thread number is the
        // cracker's actual rate and not a figure from cores it will never use.
        int threads = Math.max(1, Math.min(8, cores));

        // Warm up the JIT and the native provider: the first seconds are always
        // slower and would understate the phone.
        count(1, 300);

        double single = count(1, 1500);
        double multi = count(threads, 1500);
        return new Result(cores, threads, single, multi, provider);
    }

    /** Candidates per second with {@code threads} threads over {@code millis}. */
    private static double count(final int threads, final long millis) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        final long deadline = System.nanoTime() + millis * 1_000_000L;
        List<Future<Long>> futures = new ArrayList<>(threads);
        try {
            for (int i = 0; i < threads; i++) {
                final int lane = i;
                futures.add(pool.submit(new Callable<Long>() {
                    @Override
                    public Long call() throws Exception {
                        // One factory per thread: SecretKeyFactory is not
                        // documented as thread safe.
                        SecretKeyFactory local =
                                SecretKeyFactory.getInstance("PBKDF2WithHmacSHA1");
                        long done = 0;
                        while (System.nanoTime() < deadline) {
                            char[] pass = ("candidate" + lane + "-" + done).toCharArray();
                            PBEKeySpec spec = new PBEKeySpec(pass, SALT, ROUNDS, BITS);
                            local.generateSecret(spec).getEncoded();
                            spec.clearPassword();
                            done++;
                        }
                        return done;
                    }
                }));
            }
            long total = 0;
            for (Future<Long> future : futures) {
                total += future.get();
            }
            return total * 1000.0 / millis;
        } finally {
            pool.shutdownNow();
        }
    }
}
