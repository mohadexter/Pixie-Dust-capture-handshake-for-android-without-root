package ma.pixiedust.app.ui;

import android.os.Bundle;
import android.util.Log;
import android.view.View;

import androidx.appcompat.app.AppCompatActivity;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

import java.util.Locale;

import ma.pixiedust.app.R;
import ma.pixiedust.app.core.WpaCracker;
import ma.pixiedust.app.databinding.ActivitySpeedTestBinding;

/**
 * "Test crack": times the native core the offline cracker actually uses, on
 * every core, and shows one number. No Java/Python comparison, no estimate and
 * no verdict — just guesses per second on this phone.
 */
public class SpeedTestActivity extends AppCompatActivity {

    private ActivitySpeedTestBinding b;
    private boolean running;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivitySpeedTestBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);

        b.btnBack.setOnClickListener(v -> finish());
        b.btnRun.setOnClickListener(v -> run());
        b.speedUnit.setVisibility(View.GONE);
        b.speedDivider.setVisibility(View.GONE);
        b.speedCaption.setVisibility(View.GONE);
    }

    private void run() {
        if (running) {
            return;
        }
        running = true;
        b.progress.setVisibility(View.VISIBLE);
        b.btnRun.setEnabled(false);
        b.btnRun.setText(R.string.speed_running);

        final int threads = crackThreads();
        new Thread(() -> {
            Double rate = null;
            try {
                PyObject bench = Python.getInstance()
                        .getModule("pixie_android.wpa_native")
                        .callAttr("bench", 1.2, threads);
                if (bench.callAttr("get", "available").toBoolean()) {
                    rate = bench.callAttr("get", "rate").toDouble();
                    Log.i("PixieSpeed", "native core "
                            + bench.callAttr("get", "core").toString() + " " + rate
                            + "/s on " + threads + " threads");
                } else {
                    Log.w("PixieSpeed", "native unavailable: "
                            + bench.callAttr("get", "why").toString());
                }
            } catch (Exception e) {
                // Chaquopy missing or the core refused to load: the run fails.
                Log.w("PixieSpeed", "native bench failed", e);
            }
            final Double nativeRate = rate;
            runOnUiThread(() -> show(nativeRate));
        }, "native-bench").start();
    }

    private void show(Double rate) {
        if (isFinishing() || isDestroyed()) {
            return;
        }
        if (rate != null && rate > 0) {
            b.speedValue.setText(num(rate));
            b.speedUnit.setVisibility(View.VISIBLE);
            b.speedDivider.setVisibility(View.VISIBLE);
            b.speedCaption.setVisibility(View.VISIBLE);
            // The cracker screen quotes the same measurement, so keep it.
            WpaCracker.engineRate = (float) (double) rate;
        } else {
            Ui.toast(this, R.string.speed_failed);
        }
        done();
    }

    private void done() {
        running = false;
        b.progress.setVisibility(View.GONE);
        b.btnRun.setEnabled(true);
        b.btnRun.setText(R.string.speed_start);
    }

    /** The same cap the cracker uses, so the number is the real run rate. */
    private static int crackThreads() {
        int cores = Runtime.getRuntime().availableProcessors();
        return Math.max(1, Math.min(8, cores));
    }

    private static String num(double value) {
        return String.format(Locale.US, "%,.0f", value);
    }
}
