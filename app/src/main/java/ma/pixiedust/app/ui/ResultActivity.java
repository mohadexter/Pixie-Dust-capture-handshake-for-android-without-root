package ma.pixiedust.app.ui;

import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.ContextCompat;
import androidx.core.widget.TextViewCompat;

import java.util.ArrayList;
import java.util.List;

import ma.pixiedust.app.PixieApp;
import ma.pixiedust.app.R;
import ma.pixiedust.app.core.Data;
import ma.pixiedust.app.core.PixieError;
import ma.pixiedust.app.core.Repo;
import ma.pixiedust.app.databinding.ActivityResultBinding;
import ma.pixiedust.app.service.AttackService;

/** PIN and PSK on one screen: what the run recovered, and what it could not. */
public class ResultActivity extends AppCompatActivity implements Repo.Listener {

    private ActivityResultBinding b;
    private Repo repo;
    private Data.AccessPoint ap;
    private boolean pskRevealed;
    private boolean pinRevealed;
    private String summaryKey = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivityResultBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);

        PixieApp app = PixieApp.from(this);
        repo = app.repo();
        ap = Ui.getAp(getIntent());
        if (ap == null) {
            ap = repo.target;
        }

        b.btnBack.setOnClickListener(v -> finish());
        b.btnRescan.setOnClickListener(v -> rescan());
        b.btnCopyPin.setOnClickListener(v -> Ui.copy(this, currentPin()));
        b.btnCopyPsk.setOnClickListener(v -> {
            Data.Verify verify = repo.verify;
            if (verify != null) {
                Ui.copy(this, verify.psk);
            }
        });
        b.btnVerify.setOnClickListener(v -> verifyNow());
        render();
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
    public void onState() {
        render();
    }

    private String currentPin() {
        Data.Crack crack = repo.crack;
        if (crack != null && crack.pin != null && !crack.pin.isEmpty()) {
            return crack.pin;
        }
        Data.Verify verify = repo.verify;
        if (verify != null && verify.pin != null) {
            return verify.pin;
        }
        return "";
    }

    private void verifyNow() {
        String pin = currentPin();
        if (pin.isEmpty() || ap == null || ap.channel < 1 || ap.channel > 14) {
            return;
        }
        b.btnVerify.setEnabled(false);
        AttackService.start(this);
        repo.verifyPin(ap, pin);
        render();
    }

    private void rescan() {
        Intent intent = new Intent(this, ScanActivity.class);
        intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        intent.putExtra("rescan", true);
        startActivity(intent);
        finish();
    }

    /**
     * The same centered result card every capture uses: what was recovered in a
     * monospace box, plus Close and Copy.
     */
    private void showSuccessDialog(String pin, String psk) {
        if (isFinishing() || isDestroyed()) {
            return;
        }
        List<SuccessSheet.Row> rows = new ArrayList<>();
        StringBuilder text = new StringBuilder();
        if (pin != null && !pin.isEmpty()) {
            rows.add(new SuccessSheet.Row(getString(R.string.sheet_label_pin),
                    Ui.pinGroups(pin), R.color.indigo));
            text.append(getString(R.string.result_pin_label)).append("  ")
                    .append(Ui.pinGroups(pin));
        }
        if (psk != null) {
            rows.add(new SuccessSheet.Row(getString(R.string.sheet_label_psk),
                    psk, R.color.green));
            if (text.length() > 0) {
                text.append('\n');
            }
            text.append(getString(R.string.result_psk_label)).append("  ").append(psk);
        }

        List<SuccessSheet.Action> actions = new ArrayList<>();
        actions.add(new SuccessSheet.Action(getString(R.string.generic_close),
                R.color.ink_soft, null));
        actions.add(new SuccessSheet.Action(getString(R.string.success_dialog_copy),
                R.color.indigo,
                () -> Ui.copy(this, text.toString(), R.string.result_copied)));

        String ssid = ap == null ? "" : ap.displayName(getString(R.string.scan_hidden));
        SuccessSheet.show(this, getString(R.string.sheet_pixie_title),
                ssid.isEmpty() ? getString(R.string.sheet_sub_pixie) : ssid,
                rows, actions);
    }

    private void render() {
        if (b == null) {
            return;
        }
        String pin = currentPin();
        boolean hasPin = !pin.isEmpty();

        Data.Verify verify = repo.verify;
        String psk = verify != null && verify.hasPsk() ? verify.psk : null;
        boolean hasPsk = psk != null;

        // PIN card
        b.pinCard.setVisibility(hasPin ? View.VISIBLE : View.GONE);
        if (hasPin) {
            String compactPin = Ui.pinGroups(pin);
            if (!pinRevealed) {
                pinRevealed = true;
                Ui.revealDecoding(b.pinText, compactPin);
                Ui.enter(b.pinCard);
            } else {
                b.pinText.setText(compactPin);
            }
        }

        // PSK card: never empty, always labelled with the real state.
        if (hasPsk) {
            b.pskText.setVisibility(View.VISIBLE);
            if (!pskRevealed) {
                pskRevealed = true;
                Ui.revealDecoding(b.pskText, psk);
                Ui.enter(b.pskCard);
            } else {
                b.pskText.setText(psk);
            }
            b.pskMessage.setVisibility(View.GONE);
            b.btnCopyPsk.setVisibility(View.VISIBLE);
        } else {
            b.pskText.setVisibility(View.GONE);
            b.pskMessage.setVisibility(View.VISIBLE);
            b.btnCopyPsk.setVisibility(View.GONE);
            boolean pinAccepted = hasPin && verify != null && verify.attempted;
            b.pskMessage.setText(pinAccepted
                    ? R.string.result_psk_pending
                    : R.string.result_psk_none);
        }

        // Status + the success banner, announced only for a value that exists,
        // and only once per run: reopening this screen never repeats the card.
        boolean recovered = hasPsk || hasPin;
        if (recovered) {
            b.successCard.setVisibility(View.VISIBLE);
            b.successText.setText(hasPsk ? R.string.success_psk : R.string.success_pin);
            b.successSub.setText(R.string.success_hint);
            if (!repo.attackAnnounced) {
                repo.attackAnnounced = true;
                Ui.vibrateSuccess(this);
                Ui.enter(b.successCard);
                showSuccessDialog(pin, psk);
            }
        } else {
            b.successCard.setVisibility(View.GONE);
        }

        if (hasPsk) {
            styleStatus(R.string.result_status_pin_psk, R.drawable.bg_pill_green, R.color.green);
        } else if (hasPin) {
            styleStatus(R.string.result_status_pin_only, R.drawable.bg_pill_amber, R.color.amber);
        } else {
            styleStatus(R.string.result_status_failed, R.drawable.bg_pill_red, R.color.red);
        }

        // Verify button: only useful with a PIN and no PSK.
        boolean canVerify = hasPin && !hasPsk
                && ap != null && ap.channel >= 1 && ap.channel <= 14;
        b.btnVerify.setVisibility(canVerify ? View.VISIBLE : View.GONE);
        b.btnVerify.setEnabled(canVerify && !repo.attacking);

        // Error
        PixieError error = repo.error;
        boolean failed = !recovered
                && (repo.stage == Data.Stage.FAILED || repo.stage == Data.Stage.DONE);
        boolean showError = error != null || failed;
        b.errorCard.setVisibility(showError ? View.VISIBLE : View.GONE);
        if (showError) {
            b.errorTitle.setText(error != null
                    ? R.string.err_title : R.string.result_failed_title);
            b.errorMessage.setText(error != null
                    ? (error.kind == PixieError.Kind.NO_BEACONS
                            ? getString(R.string.err_no_beacons, error.rxFrames)
                            : getString(error.messageRes()))
                    : getString(R.string.result_failed_reason));
            String details = error != null ? error.technicalDetail() : lastLogLine();
            b.errorDetails.setText(details);
            b.errorDetails.setVisibility(details.isEmpty() ? View.GONE : View.VISIBLE);
        }

        // Hero: network identity, so the values below always have a context.
        String ssid = ap == null ? "" : ap.displayName(getString(R.string.scan_hidden));
        b.heroSsid.setText(Ui.orDash(ssid));
        b.statusText.setText(Ui.orDash(ssid));
        String vendor = ap == null || ap.vendor.isEmpty()
                ? getString(R.string.result_vendor_unknown)
                : ap.vendor;
        String model = ap == null ? "" : ap.model;
        String device = model.isEmpty()
                ? vendor
                : getString(R.string.device_vendor_model, vendor, model);
        b.heroMeta.setText(Ui.orDash(ap == null ? "" : ap.bssid) + " \u00B7 " + device);

        renderSummary(psk, pin);
    }

    /** The newest non-empty engine log line, used as failure detail. */
    private String lastLogLine() {
        for (int i = repo.logs.size() - 1; i >= 0; i--) {
            String line = repo.logs.get(i);
            if (line != null && !line.trim().isEmpty()) {
                return line.trim();
            }
        }
        return "";
    }

    /**
     * One table with the four facts the user came for: network, MAC, password, PIN.
     * Rebuilt only when a value changes, so the reveal animation runs once.
     */
    private void renderSummary(String psk, String pin) {
        String ssid = ap == null ? "" : ap.displayName(getString(R.string.scan_hidden));
        String mac = ap == null ? "" : ap.bssid;
        int clients = ap == null ? 0 : ap.clients;
        String model = ap == null || ap.model.isEmpty()
                ? getString(R.string.result_model_unknown) : ap.model;
        String key = ssid + "|" + mac + "|" + clients + "|" + model + "|" + psk + "|" + pin;
        if (key.equals(summaryKey)) {
            return;
        }
        summaryKey = key;

        b.summaryContainer.removeAllViews();
        addSummaryRow(R.string.result_table_ssid, ssid, false);
        addSummaryRow(R.string.result_table_bssid, mac, true);
        addSummaryRow(R.string.result_table_vendor,
                ap == null || ap.vendor.isEmpty() ? getString(R.string.result_vendor_unknown) : ap.vendor,
                false);
        addSummaryRow(R.string.result_table_model, model, false);
        addSummaryRow(R.string.result_table_psk, psk, true);
        addSummaryRow(R.string.result_table_pin, pin.isEmpty() ? "" : Ui.pinGroups(pin), true);
        if (clients > 0) {
            addSummaryRow(R.string.result_table_clients, String.valueOf(clients), false);
        }
        Ui.enter(b.summaryContainer);
    }

    private void addSummaryRow(int labelRes, String value, boolean mono) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        int pad = (int) Ui.dp(this, 6f);
        row.setPadding(0, pad, 0, pad);

        TextView label = new TextView(this);
        label.setText(labelRes);
        TextViewCompat.setTextAppearance(label, R.style.TextAppearance_PixieDust_Caption);
        label.setLayoutParams(new LinearLayout.LayoutParams(
                (int) Ui.dp(this, 96f), LinearLayout.LayoutParams.WRAP_CONTENT));
        row.addView(label);

        TextView content = new TextView(this);
        content.setText(Ui.orDash(value));
        TextViewCompat.setTextAppearance(content,
                mono ? R.style.TextAppearance_PixieDust_Mono : R.style.TextAppearance_PixieDust_Body);
        content.setTextIsSelectable(true);
        content.setLayoutParams(new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        row.addView(content);

        b.summaryContainer.addView(row);
    }

    private void styleStatus(int textRes, int backgroundRes, int colorRes) {
        b.statusPill.setText(textRes);
        b.statusPill.setBackgroundResource(backgroundRes);
        b.statusPill.setTextColor(ContextCompat.getColor(this, colorRes));
        b.statusText.setText(ap == null
                ? ""
                : ap.displayName(getString(R.string.scan_hidden)));
    }
}
