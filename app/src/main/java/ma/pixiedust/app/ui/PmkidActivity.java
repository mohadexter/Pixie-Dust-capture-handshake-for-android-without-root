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

import ma.pixiedust.app.PixieApp;
import ma.pixiedust.app.R;
import ma.pixiedust.app.core.Data;
import ma.pixiedust.app.core.Repo;
import ma.pixiedust.app.databinding.ActivityPmkidBinding;

/**
 * One PMKID harvest: the engine forges an association that forces AKM=PSK and
 * reads the PMKID the AP returns in its first EAPOL message. A single button
 * starts and stops the run; success is only announced when a file really exists.
 */
public class PmkidActivity extends AppCompatActivity implements Repo.Listener {

    private static final int HARVEST_SECONDS = 60;

    private ActivityPmkidBinding b;
    private Repo repo;
    private Data.AccessPoint ap;
    private ValueAnimator pulse;
    private String lastLog = "";

    public static void start(android.app.Activity from, Data.AccessPoint ap) {
        Intent intent = new Intent(from, PmkidActivity.class);
        Ui.putAp(intent, ap);
        from.startActivity(intent);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivityPmkidBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        repo = PixieApp.from(this).repo();
        ap = Ui.getAp(getIntent());
        if (ap == null) {
            finish();
            return;
        }
        // Every visit starts clean: a hash announced on a previous visit is not
        // shown again, and nothing pops up by itself.
        repo.resetPmkid();

        b.targetText.setText(getString(R.string.pmkid_target,
                ap.displayName(getString(R.string.scan_hidden)), ap.bssid));
        b.stepper.setStepCount(4);

        b.btnBack.setOnClickListener(v -> leave());
        b.btnStart.setOnClickListener(v -> primaryAction());

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                leave();
            }
        });

        render();

        // The disclaimer is the only step: agreeing starts the harvest at once.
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

    private void primaryAction() {
        if (repo.harvestingPmkid) {
            repo.cancelPmkidHarvest();
            return;
        }
        confirmAndStart();
    }

    private void confirmAndStart() {
        if (repo.harvestingPmkid) {
            return;
        }
        new MaterialAlertDialogBuilder(this)
                .setTitle(R.string.pmkid_consent_title)
                .setMessage(getString(R.string.pmkid_consent_body,
                        ap.displayName(getString(R.string.scan_hidden))))
                .setNegativeButton(R.string.generic_cancel, (d, w) -> render())
                .setPositiveButton(R.string.pmkid_consent_start, (d, w) -> begin())
                .show();
    }

    private void begin() {
        repo.note(getString(R.string.pmkid_log_1, ap.channel));
        repo.note(getString(R.string.pmkid_log_2));
        repo.note(getString(R.string.pmkid_log_3));
        repo.startPmkidAttack(ap, HARVEST_SECONDS);
        render();
    }

    private void leave() {
        if (repo.harvestingPmkid) {
            new MaterialAlertDialogBuilder(this)
                    .setTitle(R.string.attack_cancel_confirm)
                    .setMessage(R.string.pmkid_stop_body)
                    .setNegativeButton(R.string.attack_keep_open, null)
                    .setPositiveButton(R.string.pmkid_stop, (d, w) -> {
                        repo.cancelPmkidHarvest();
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
        Data.Pmkid pmkid = repo.pmkidResultFor(ap.bssid) ? repo.pmkid : null;
        boolean running = repo.harvestingPmkid;
        boolean finished = !running && pmkid != null;
        boolean harvested = pmkid != null && pmkid.harvested;

        int step = step();
        b.stepper.setStep(step, finished && !harvested, harvested);
        b.stageText.setText(stageLabel(step));
        b.detailText.setText(detail(step));
        b.progress.setVisibility(running ? View.VISIBLE : View.GONE);

        b.btnStart.setText(running ? R.string.pmkid_stop : R.string.pmkid_start);
        b.btnStart.setIconResource(running ? R.drawable.ic_close : R.drawable.ic_play);
        b.btnStart.setEnabled(true);
        updatePulse(running);

        b.successCard.setVisibility(pmkid == null ? View.GONE : View.VISIBLE);
        if (pmkid != null) {
            if (harvested) {
                b.successCard.setCardBackgroundColor(getColor(R.color.green_soft));
                b.successIcon.setImageResource(R.drawable.ic_check);
                b.successIcon.setImageTintList(ColorStateList.valueOf(getColor(R.color.green)));
                b.successText.setText(R.string.pmkid_success_title);
                b.successText.setTextColor(getColor(R.color.green));
                b.successSub.setTextColor(getColor(R.color.green));
                b.successSub.setText(getString(R.string.pmkid_success_sub,
                        pmkid.displayPath()));
            } else if (!pmkid.ok
                    || (!pmkid.error.isEmpty() && !isSoftFailure(pmkid.error))) {
                b.successCard.setCardBackgroundColor(getColor(R.color.red_soft));
                b.successIcon.setImageResource(R.drawable.ic_fail);
                b.successIcon.setImageTintList(ColorStateList.valueOf(getColor(R.color.red)));
                b.successText.setText(R.string.pmkid_failed_title);
                b.successText.setTextColor(getColor(R.color.red));
                b.successSub.setTextColor(getColor(R.color.red));
                b.successSub.setText(pmkid.error);
            } else {
                b.successCard.setCardBackgroundColor(getColor(R.color.red_soft));
                b.successIcon.setImageResource(R.drawable.ic_fail);
                b.successIcon.setImageTintList(ColorStateList.valueOf(getColor(R.color.red)));
                b.successText.setText(R.string.pmkid_no_pmkid_title);
                b.successText.setTextColor(getColor(R.color.red));
                b.successSub.setTextColor(getColor(R.color.red));
                b.successSub.setText(noPmkidReason(pmkid.error));
            }

            b.statsText.setText(getString(R.string.pmkid_stats,
                    pmkid.elapsedS, pmkid.attempts));
            b.statsText.setVisibility(View.VISIBLE);
        } else {
            b.statsText.setVisibility(View.GONE);
        }

        boolean showLog = running || pmkid != null;
        String plain = showLog ? TerminalLog.plain(repo.logs, running) : "";
        if (!plain.equals(lastLog)) {
            lastLog = plain;
            b.logText.setText(showLog ? TerminalLog.render(this, repo.logs, running) : "");
            b.logScroll.post(() -> b.logScroll.fullScroll(View.FOCUS_DOWN));
        }

        // One announcement per result, not per screen: reopening the same
        // network keeps the green banner but never pops the dialog again.
        if (harvested && !repo.pmkidAnnounced) {
            repo.pmkidAnnounced = true;
            Ui.vibrateSuccess(this);
            Ui.enter(b.successCard);
            showSuccessDialog(pmkid);
        }
    }

    private void showSuccessDialog(Data.Pmkid pmkid) {
        if (isFinishing()) {
            return;
        }
        List<SuccessSheet.Row> rows = new ArrayList<>();
        rows.add(new SuccessSheet.Row(getString(R.string.sheet_label_hc22000),
                pmkid.displayPath(), R.color.amber));

        List<SuccessSheet.Action> actions = new ArrayList<>();
        actions.add(new SuccessSheet.Action(getString(R.string.generic_close),
                R.color.ink_soft, null));
        actions.add(new SuccessSheet.Action(getString(R.string.success_crack),
                R.color.indigo,
                () -> openCracker(pmkid.publicUri, pmkid.path)));
        actions.add(new SuccessSheet.Action(getString(R.string.pmkid_copy_path),
                R.color.indigo,
                () -> Ui.copy(this, pmkid.displayPath(), R.string.pmkid_path_copied)));

        SuccessSheet.show(this, getString(R.string.pmkid_dialog_title),
                getString(R.string.sheet_sub_pmkid), rows, actions);
    }

    /** Opens the offline cracker with this hash file already selected. */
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

    private int step() {
        if (!repo.harvestingPmkid) {
            return repo.pmkidResultFor(ap.bssid) ? 3 : 0;
        }
        if (!repo.isSessionOpen()) {
            return 0;
        }
        return sawAssociation() ? 2 : 1;
    }

    private boolean sawAssociation() {
        for (String line : repo.logs) {
            if (line.contains("Auth")) {
                return true;
            }
        }
        return false;
    }

    /** An M1 without a PMKID KDE is a valid answer, not a broken run. */
    private static boolean isSoftFailure(String error) {
        return error != null
                && (error.contains("no_kde") || error.contains("no_response"));
    }

    /** Plain-language cause for a harvest that produced no PMKID. */
    private String noPmkidReason(String error) {
        if (error == null || error.isEmpty() || "no_kde".equals(error)) {
            return getString(R.string.pmkid_no_pmkid_reason);
        }
        if ("no_response".equals(error)) {
            return getString(R.string.pmkid_no_response_reason);
        }
        return error;
    }

    private int stageLabel(int step) {
        switch (step) {
            case 0:
                return R.string.pmkid_stage_usb;
            case 1:
                return R.string.pmkid_stage_assoc;
            case 2:
                return R.string.pmkid_stage_wait;
            default:
                return R.string.pmkid_stage_save;
        }
    }

    private CharSequence detail(int step) {
        switch (step) {
            case 0:
                return getString(R.string.pmkid_detail_usb);
            case 1:
                return getString(R.string.pmkid_detail_assoc, ap.channel);
            case 2:
                return getString(R.string.pmkid_detail_wait);
            default:
                return repo.harvestingPmkid
                        ? getString(R.string.pmkid_detail_saving)
                        : getString(R.string.pmkid_detail_done);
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
