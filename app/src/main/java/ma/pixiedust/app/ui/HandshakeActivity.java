package ma.pixiedust.app.ui;

import android.animation.ValueAnimator;
import android.content.Intent;
import android.content.res.ColorStateList;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;

import com.google.android.material.dialog.MaterialAlertDialogBuilder;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import ma.pixiedust.app.PixieApp;
import ma.pixiedust.app.R;
import ma.pixiedust.app.core.Data;
import ma.pixiedust.app.core.Repo;
import ma.pixiedust.app.databinding.ActivityHandshakeBinding;

/**
 * One handshake capture: monitor RX stays on, a bounded deauth burst provokes a
 * re-handshake, and the result is saved to the handshake folder chosen in Settings.
 * A single button starts and stops the capture; every stage is spelled out for a
 * beginner, and success is only announced when a file really exists.
 */
public class HandshakeActivity extends AppCompatActivity implements Repo.Listener {

    private static final int CAPTURE_SECONDS = 120;

    private ActivityHandshakeBinding b;
    private Repo repo;
    private Data.AccessPoint ap;
    private ValueAnimator pulse;
    private String lastLog = "";

    public static void start(android.app.Activity from, Data.AccessPoint ap) {
        Intent intent = new Intent(from, HandshakeActivity.class);
        Ui.putAp(intent, ap);
        from.startActivity(intent);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivityHandshakeBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        repo = PixieApp.from(this).repo();
        ap = Ui.getAp(getIntent());
        if (ap == null) {
            finish();
            return;
        }
        // Every visit starts clean: a capture announced on a previous visit is not
        // shown again, and nothing pops up by itself.
        repo.resetHandshake();

        b.targetText.setText(getString(R.string.handshake_target,
                ap.displayName(getString(R.string.scan_hidden)), ap.bssid));
        b.stepper.setStepCount(5);

        b.btnBack.setOnClickListener(v -> leave());
        b.btnStart.setOnClickListener(v -> primaryAction());

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                leave();
            }
        });

        render();

        // The disclaimer is the only step: agreeing starts the capture, with no
        // second tap on the main button.
        if (savedInstanceState == null) {
            b.getRoot().post(this::confirmAndStart);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        repo.addListener(this);
        repo.setForeground(true);
        render();
    }

    @Override
    protected void onPause() {
        repo.setForeground(false);
        repo.removeListener(this);
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        stopPulse();
        super.onDestroy();
    }

    @Override
    public void onState() {
        render();
    }

    // ------------------------------------------------------------------ actions

    /** The one main button: start when idle, stop while the capture runs. */
    private void primaryAction() {
        if (repo.capturing) {
            repo.cancelCapture();
            return;
        }
        confirmAndStart();
    }

    private void confirmAndStart() {
        if (repo.capturing) {
            return;
        }
        new MaterialAlertDialogBuilder(this)
                .setTitle(R.string.handshake_consent_title)
                .setMessage(getString(R.string.handshake_consent_body,
                        ap.displayName(getString(R.string.scan_hidden))))
                .setNegativeButton(R.string.generic_cancel, (d, w) -> render())
                .setPositiveButton(R.string.handshake_consent_start, (d, w) -> begin())
                .show();
    }

    private void begin() {
        repo.note(getString(R.string.hs_log_1, ap.channel));
        repo.note(getString(R.string.hs_log_2));
        repo.note(getString(R.string.hs_log_3));
        repo.note(getString(R.string.hs_log_4));
        repo.note(getString(R.string.hs_log_5));
        repo.captureHandshake(ap, CAPTURE_SECONDS, true);
        render();
    }

    private void leave() {
        if (repo.capturing) {
            new MaterialAlertDialogBuilder(this)
                    .setTitle(R.string.attack_cancel_confirm)
                    .setMessage(R.string.handshake_stop_body)
                    .setNegativeButton(R.string.attack_keep_open, null)
                    .setPositiveButton(R.string.handshake_stop, (d, w) -> {
                        repo.cancelCapture();
                        finish();
                    })
                    .show();
            return;
        }
        finish();
    }

    // ------------------------------------------------------------------- render

    private void render() {
        if (b == null) {
            return;
        }
        Data.Handshake handshake = repo.handshakeResultFor(ap.bssid) ? repo.handshake : null;
        boolean running = repo.capturing;
        boolean finished = !running && handshake != null;
        boolean hasFile = handshake != null && handshake.hasFile() && handshake.complete;

        int step = step();
        b.stepper.setStep(step, finished && !hasFile, finished && hasFile);
        b.stageText.setText(stageLabel(step));
        b.detailText.setText(detail(step));
        b.progress.setVisibility(running ? View.VISIBLE : View.GONE);

        // One button does both jobs; its label always says what a tap will do.
        b.btnStart.setText(running ? R.string.handshake_stop : R.string.handshake_start);
        b.btnStart.setIconResource(running ? R.drawable.ic_close : R.drawable.ic_play);
        b.btnStart.setEnabled(true);
        updatePulse(running);
        renderDevices(running);

        b.successCard.setVisibility(handshake == null ? View.GONE : View.VISIBLE);
        if (handshake != null) {
            if (hasFile) {
                b.successCard.setCardBackgroundColor(getColor(R.color.green_soft));
                b.successIcon.setImageResource(R.drawable.ic_check);
                b.successIcon.setImageTintList(ColorStateList.valueOf(getColor(R.color.green)));
                b.successText.setText(R.string.handshake_valid_title);
                b.successText.setTextColor(getColor(R.color.green));
                b.successSub.setTextColor(getColor(R.color.green));
                String saved = getString(R.string.handshake_valid_sub, handshake.displayPath());
                if (handshake.hasHashFile()) {
                    saved += "\n" + getString(R.string.handshake_hash_sub,
                            handshake.displayHashPath());
                }
                b.successSub.setText(saved);
            } else if (!handshake.error.isEmpty()) {
                b.successCard.setCardBackgroundColor(getColor(R.color.red_soft));
                b.successIcon.setImageResource(R.drawable.ic_fail);
                b.successIcon.setImageTintList(ColorStateList.valueOf(getColor(R.color.red)));
                b.successText.setText(R.string.handshake_failed_title);
                b.successText.setTextColor(getColor(R.color.red));
                b.successSub.setTextColor(getColor(R.color.red));
                b.successSub.setText(handshake.error);
            } else {
                b.successCard.setCardBackgroundColor(getColor(R.color.red_soft));
                b.successIcon.setImageResource(R.drawable.ic_fail);
                b.successIcon.setImageTintList(ColorStateList.valueOf(getColor(R.color.red)));
                b.successText.setText(R.string.handshake_no_valid_title);
                b.successText.setTextColor(getColor(R.color.red));
                b.successSub.setTextColor(getColor(R.color.red));
                b.successSub.setText(getString(R.string.handshake_no_valid_sub, reason(handshake)));
            }

            StringBuilder stats = new StringBuilder(getString(R.string.handshake_stats,
                    handshake.frames,
                    handshake.eapolFrames,
                    handshake.clients,
                    String.format(Locale.US, "%.1fs", handshake.elapsedS)));
            if (handshake.deauthSent > 0) {
                stats.append("  ·  ").append(getString(R.string.handshake_deauth_stats,
                        handshake.deauthSent, handshake.deauthAcked, handshake.deauthBursts));
            }
            if (handshake.complete) {
                stats.append('\n').append(getString(R.string.handshake_pair_line,
                        Ui.orDash(handshake.pair),
                        handshake.validPairs,
                        Ui.orDash(handshake.clientMac)));
            }
            b.statsText.setText(stats);
            b.statsText.setVisibility(View.VISIBLE);
        } else {
            b.statsText.setVisibility(View.GONE);
        }

        boolean showLog = running || handshake != null;
        String plain = showLog ? TerminalLog.plain(repo.logs, running) : "";
        if (!plain.equals(lastLog)) {
            lastLog = plain;
            b.logText.setText(showLog ? TerminalLog.render(this, repo.logs, running) : "");
            b.logScroll.post(() -> b.logScroll.fullScroll(View.FOCUS_DOWN));
        }

        // One announcement per result, not per screen: reopening the same
        // network keeps the green banner but never pops the dialog again.
        if (hasFile && !repo.handshakeAnnounced) {
            repo.handshakeAnnounced = true;
            Ui.vibrateSuccess(this);
            Ui.enter(b.successCard);
            showSuccessDialog(handshake);
        }
    }

    /**
     * Centered result card with the saved pcap and, when written, the hashcat
     * Paths stay selectable, and the copy action prefers the .hc22000 file.
     */
    private void showSuccessDialog(Data.Handshake handshake) {
        if (isFinishing()) {
            return;
        }
        List<SuccessSheet.Row> rows = new ArrayList<>();
        rows.add(new SuccessSheet.Row(getString(R.string.sheet_label_pcap),
                handshake.displayPath(), R.color.green));
        if (handshake.hasHashFile()) {
            rows.add(new SuccessSheet.Row(getString(R.string.sheet_label_hc22000),
                    handshake.displayHashPath(), R.color.amber));
        }

        List<SuccessSheet.Action> actions = new ArrayList<>();
        actions.add(new SuccessSheet.Action(getString(R.string.generic_close),
                R.color.ink_soft, null));
        actions.add(new SuccessSheet.Action(getString(R.string.success_crack),
                R.color.indigo, () -> openCracker(
                        handshake.publicHc22000Uri, handshake.hc22000Path)));
        actions.add(new SuccessSheet.Action(getString(R.string.hs_dialog_open),
                R.color.indigo, () -> {
                    String path = handshake.displayPath();
                    if (!Ui.openDocument(this, handshake.publicUri, path,
                            "application/vnd.tcpdump.pcap")) {
                        Ui.copy(this, path, R.string.handshake_path_copied);
                        Ui.toast(this, R.string.hs_dialog_open_failed);
                    }
                }));
        actions.add(new SuccessSheet.Action(getString(R.string.handshake_copy_path),
                R.color.indigo, () -> {
                    String path = handshake.hasHashFile()
                            ? handshake.displayHashPath()
                            : handshake.displayPath();
                    Ui.copy(this, path, R.string.handshake_path_copied);
                }));

        SuccessSheet.show(this, getString(R.string.hs_dialog_title),
                getString(R.string.sheet_sub_handshake), rows, actions);
    }

    /** Opens the offline cracker with this .hc22000 file already selected. */
    private void openCracker(String uri, String path) {
        Intent intent = new Intent(this, CrackActivity.class);
        if (uri != null && !uri.trim().isEmpty()) {
            intent.putExtra(CrackActivity.EXTRA_HASH_URI, uri);
        } else if (path != null && !path.trim().isEmpty()) {
            intent.putExtra(CrackActivity.EXTRA_HASH_PATH, path);
        } else {
            Ui.toast(this, R.string.crack_import_failed);
            return;
        }
        startActivity(intent);
    }

    /** Live client table: only stations heard within this window count as online. */
    private static final float ONLINE_WINDOW_S = 8f;

    /** Live client table streamed by the engine every ~0.5 s. */
    private void renderDevices(boolean running) {
        if (!running) {
            b.devicesCount.setText("0");
            b.devicesText.setTextColor(getColor(R.color.terminal_dim));
            b.devicesText.setText(R.string.handshake_devices_empty);
            return;
        }
        List<Data.Client> online = new ArrayList<>();
        for (Data.Client client : repo.clientsFor(ap.bssid)) {
            if (client.ageS <= ONLINE_WINDOW_S) {
                online.add(client);
            }
        }
        b.devicesCount.setText(String.valueOf(online.size()));
        if (online.isEmpty()) {
            b.devicesText.setTextColor(getColor(R.color.terminal_dim));
            b.devicesText.setText(R.string.handshake_devices_scanning);
            return;
        }
        b.devicesText.setTextColor(getColor(R.color.terminal_text));
        StringBuilder sb = new StringBuilder();
        for (Data.Client client : online) {
            if (sb.length() > 0) {
                sb.append('\n');
            }
            sb.append(client.mac)
                    .append("  ")
                    .append(client.rssi)
                    .append(" dBm  ")
                    .append(String.format(Locale.US, "%.1fs", client.ageS));
        }
        b.devicesText.setText(sb);
    }

    /** Last honest note from the engine, without the deauth bookkeeping lines. */
    private String reason(Data.Handshake handshake) {
        if (handshake.notes != null) {
            for (int i = handshake.notes.size() - 1; i >= 0; i--) {
                String note = handshake.notes.get(i);
                if (note != null && !note.isEmpty()
                        && !note.startsWith("deauth burst")
                        && !note.startsWith("cancelled by")) {
                    return note;
                }
            }
        }
        return getString(R.string.handshake_no_valid_reason);
    }

    private int step() {
        if (!repo.capturing) {
            return repo.handshakeResultFor(ap.bssid) ? 4 : 0;
        }
        if (!repo.isSessionOpen()) {
            return 0;
        }
        if (sawDeauth()) {
            return repo.handshakeResultFor(ap.bssid) ? 3 : 2;
        }
        return 1;
    }

    private boolean sawDeauth() {
        for (String line : repo.logs) {
            if (line.contains("deauth burst") || line.contains("deauth")) {
                return true;
            }
        }
        return false;
    }

    private int stageLabel(int step) {
        switch (step) {
            case 0:
                return R.string.hs_stage_usb;
            case 1:
                return R.string.hs_stage_monitor;
            case 2:
                return R.string.hs_stage_deauth;
            case 3:
                return R.string.hs_stage_extract;
            default:
                return R.string.hs_stage_save;
        }
    }

    private CharSequence detail(int step) {
        switch (step) {
            case 0:
                return getString(R.string.hs_detail_usb);
            case 1:
                return getString(R.string.hs_detail_monitor, ap.channel);
            case 2:
                return getString(R.string.hs_detail_deauth);
            case 3:
                return getString(R.string.hs_detail_extract);
            default:
                return repo.capturing
                        ? getString(R.string.hs_detail_saving)
                        : getString(R.string.hs_detail_done);
        }
    }

    private void updatePulse(boolean running) {
        if (running && pulse == null) {
            pulse = ValueAnimator.ofFloat(0.35f, 1f);
            pulse.setDuration(850L);
            pulse.setRepeatMode(ValueAnimator.REVERSE);
            pulse.setRepeatCount(ValueAnimator.INFINITE);
            pulse.addUpdateListener(animation -> {
                float value = (float) animation.getAnimatedValue();
                b.pulseIcon.setAlpha(value);
                float scale = 0.85f + value * 0.25f;
                b.pulseIcon.setScaleX(scale);
                b.pulseIcon.setScaleY(scale);
            });
            pulse.start();
        } else if (!running) {
            stopPulse();
        }
    }

    private void stopPulse() {
        if (pulse != null) {
            pulse.cancel();
            pulse = null;
        }
        if (b != null) {
            b.pulseIcon.setAlpha(1f);
            b.pulseIcon.setScaleX(1f);
            b.pulseIcon.setScaleY(1f);
        }
    }
}
