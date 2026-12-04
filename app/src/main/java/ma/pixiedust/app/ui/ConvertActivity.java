package ma.pixiedust.app.ui;

import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.view.View;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import ma.pixiedust.app.PixieApp;
import ma.pixiedust.app.R;
import ma.pixiedust.app.core.WpaCracker;
import ma.pixiedust.app.databinding.ActivityConvertBinding;

/**
 * The capture-file converter: a {@code .pcap}, {@code .pcapng} or {@code .cap}
 * recorded by any sniffer turned into hashcat {@code -m 22000} lines, offline.
 *
 * <p>The format is detected from the file's magic bytes, never its name, and
 * the conversion feeds the very same sink the live scanner uses, so its output
 * can never disagree with a handshake the app captured itself.
 */
public class ConvertActivity extends AppCompatActivity {

    private ActivityConvertBinding b;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private ActivityResultLauncher<String[]> pickCapture;

    /** One network that had at least a PMKID or an EAPOL attempt. */
    private static final class NetworkRow {
        String ssid = "";
        String bssid = "";
        String encryption = "";
        String pairs = "";
        String note = "";
        int channel;
        int hashes;
    }

    private static final class Result {
        boolean ok;
        String error = "";
        String text = "";
        int packets;
        int eapol;
        int beacons;
        int hashes;
        int skipped;
        double seconds;
        final List<NetworkRow> networks = new ArrayList<>();
    }

    private Result result;
    private String loadedName = "";
    private boolean converting;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivityConvertBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);

        pickCapture = registerForActivityResult(new ActivityResultContracts.OpenDocument(),
                uri -> {
                    if (uri != null) {
                        importFile(uri);
                    }
                });

        b.btnBack.setOnClickListener(v -> finish());
        b.rowCapture.setOnClickListener(v -> {
            if (!converting) {
                pickCapture.launch(new String[]{"*/*"});
            }
        });
        b.btnSave.setOnClickListener(v -> saveHashes());
        b.btnCrack.setOnClickListener(v -> crackNow());

        render();
    }

    @Override
    protected void onDestroy() {
        io.shutdownNow();
        super.onDestroy();
    }

    // ------------------------------------------------------------------- file

    private void importFile(Uri uri) {
        if (converting) {
            return;
        }
        converting = true;
        result = null;
        loadedName = displayName(uri);
        render();

        io.submit(() -> {
            File dir = new File(getCacheDir(), "convert");
            //noinspection ResultOfMethodCallIgnored
            dir.mkdirs();
            File dest = new File(dir, "capture.bin");
            boolean copied = copy(uri, dest);
            Result converted = copied ? convert(dest.getAbsolutePath()) : null;
            runOnUiThread(() -> {
                converting = false;
                if (!copied) {
                    Ui.toast(this, R.string.convert_err_unreadable);
                    result = null;
                } else {
                    result = converted;
                    if (converted != null && converted.ok && converted.hashes == 0) {
                        Ui.toast(this, R.string.convert_no_hashes);
                    } else if (converted != null && !converted.ok) {
                        Ui.toast(this, errorText(converted.error));
                    }
                }
                render();
            });
        });
    }

    private boolean copy(Uri uri, File dest) {
        try (InputStream in = getContentResolver().openInputStream(uri);
             FileOutputStream out = new FileOutputStream(dest)) {
            if (in == null) {
                return false;
            }
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = in.read(buffer)) > 0) {
                out.write(buffer, 0, read);
            }
            return true;
        } catch (Exception e) {
            //noinspection ResultOfMethodCallIgnored
            dest.delete();
            return false;
        }
    }

    private String displayName(Uri uri) {
        try (Cursor c = getContentResolver().query(uri,
                new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int index = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) {
                    String name = c.getString(index);
                    if (name != null && !name.trim().isEmpty()) {
                        return name;
                    }
                }
            }
        } catch (Exception ignored) {
            // Fall back to the last path segment.
        }
        String last = uri.getLastPathSegment();
        return last == null ? "capture" : last;
    }

    // ------------------------------------------------------------- conversion

    private Result convert(String path) {
        Result out = new Result();
        try {
            PyObject res = Python.getInstance()
                    .getModule("pixie_android.capture_convert")
                    .callAttr("convert", path);
            out.ok = bool(res.callAttr("get", "ok"));
            out.error = str(res.callAttr("get", "error"));
            out.text = str(res.callAttr("get", "text"));
            out.packets = intOf(res.callAttr("get", "packets"));
            out.eapol = intOf(res.callAttr("get", "eapol"));
            out.beacons = intOf(res.callAttr("get", "beacons"));
            out.hashes = intOf(res.callAttr("get", "hashes"));
            out.skipped = intOf(res.callAttr("get", "skipped_linktypes"));
            out.seconds = doubleOf(res.callAttr("get", "seconds"));
            for (PyObject py : res.callAttr("get", "networks").asList()) {
                NetworkRow row = new NetworkRow();
                row.ssid = str(py.callAttr("get", "ssid"));
                row.bssid = str(py.callAttr("get", "bssid"));
                row.encryption = str(py.callAttr("get", "encryption"));
                row.note = str(py.callAttr("get", "note"));
                row.channel = intOf(py.callAttr("get", "channel"));
                row.hashes = intOf(py.callAttr("get", "hashlines"));
                StringBuilder pairs = new StringBuilder();
                for (PyObject pair : py.callAttr("get", "pairs").asList()) {
                    if (pairs.length() > 0) {
                        pairs.append(", ");
                    }
                    pairs.append(pair.toString());
                }
                row.pairs = pairs.toString();
                out.networks.add(row);
            }
        } catch (Throwable t) {
            out.ok = false;
            out.error = t.getMessage() == null ? "parse_error" : t.getMessage();
        }
        return out;
    }

    private String errorText(String code) {
        if (code == null || code.isEmpty()) {
            return getString(R.string.convert_failed);
        }
        switch (code) {
            case "too_short":
            case "bad_magic":
            case "pcapng_bad_bom":
            case "pcapng_no_section":
            case "pcapng_corrupt_section":
            case "pcapng_corrupt_block":
            case "corrupt_record":
                return getString(R.string.convert_err_not_capture);
            case "no_80211_frames":
                return getString(R.string.convert_err_no_frames);
            case "unreadable":
                return getString(R.string.convert_err_unreadable);
            default:
                return getString(R.string.convert_err_corrupt);
        }
    }

    // ------------------------------------------------------------------ saving

    private void saveHashes() {
        if (result == null || !result.ok || result.text.isEmpty()) {
            return;
        }
        String name = outputName(".hc22000");
        String path = PixieApp.from(this).repo()
                .publishText(name, result.text, "application/octet-stream", "hc22000");
        if (path.isEmpty()) {
            Ui.toast(this, R.string.convert_save_failed);
        } else {
            Ui.toast(this, getString(R.string.convert_saved, path));
        }
    }

    private void crackNow() {
        if (result == null || !result.ok || result.text.isEmpty()) {
            return;
        }
        File dir = new File(getCacheDir(), "crack");
        //noinspection ResultOfMethodCallIgnored
        dir.mkdirs();
        File dest = new File(dir, "hashes.hc22000");
        try (FileOutputStream out = new FileOutputStream(dest)) {
            out.write(result.text.getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) {
            Ui.toast(this, R.string.convert_save_failed);
            return;
        }
        WpaCracker cracker = PixieApp.from(this).cracker();
        cracker.clearResult();
        cracker.hashPath = dest.getAbsolutePath();
        cracker.hashLabel = loadedName.isEmpty() ? "capture.hc22000" : loadedName;
        startActivity(new android.content.Intent(this, CrackActivity.class));
    }

    private String outputName(String extension) {
        String base = loadedName;
        int dot = base.lastIndexOf('.');
        if (dot > 0) {
            base = base.substring(0, dot);
        }
        if (base.isEmpty()) {
            base = "converted";
        }
        return base + extension;
    }

    // ---------------------------------------------------------------- render

    private void render() {
        if (b == null) {
            return;
        }
        b.rowCapture.setEnabled(!converting);
        b.captureName.setText(loadedName.isEmpty()
                ? getString(R.string.convert_pick_none) : loadedName);
        if (converting) {
            b.captureMeta.setText(R.string.convert_reading);
        } else if (loadedName.isEmpty()) {
            b.captureMeta.setText(R.string.convert_pick_hint);
        } else if (result == null) {
            b.captureMeta.setText(R.string.convert_pick_hint);
        } else if (!result.ok) {
            b.captureMeta.setText(errorText(result.error));
        } else {
            b.captureMeta.setText(getString(R.string.convert_summary,
                    num(result.packets), num(result.eapol),
                    num(result.networks.size()), num(result.hashes)));
        }

        boolean show = result != null && result.ok && !converting;
        b.resultCard.setVisibility(show ? View.VISIBLE : View.GONE);
        if (!show) {
            return;
        }
        b.resultSummary.setText(getString(R.string.convert_result_summary,
                num(result.hashes), seconds(result.seconds)));
        b.skippedText.setVisibility(result.skipped > 0 ? View.VISIBLE : View.GONE);
        if (result.skipped > 0) {
            b.skippedText.setText(getString(R.string.convert_skipped, num(result.skipped)));
        }

        b.networksBox.removeAllViews();
        boolean hasRows = !result.networks.isEmpty();
        b.networksTitle.setVisibility(hasRows ? View.VISIBLE : View.GONE);
        for (NetworkRow row : result.networks) {
            b.networksBox.addView(networkView(row));
        }
        b.btnSave.setEnabled(result.hashes > 0);
        b.btnCrack.setEnabled(result.hashes > 0);
    }

    private View networkView(NetworkRow row) {
        android.widget.TextView view = new android.widget.TextView(this);
        android.widget.LinearLayout.LayoutParams params = new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = (int) Ui.dp(this, 10);
        view.setLayoutParams(params);

        String ssid = row.ssid.isEmpty() ? getString(R.string.scan_hidden) : row.ssid;
        StringBuilder head = new StringBuilder(ssid).append("  ").append(row.bssid);
        StringBuilder detail = new StringBuilder();
        if (row.channel > 0) {
            detail.append(getString(R.string.scan_ch, row.channel)).append("  ");
        }
        if (!row.encryption.isEmpty()) {
            detail.append(row.encryption).append("  ");
        }
        detail.append(getString(R.string.convert_hash_count, num(row.hashes)));
        if (!row.pairs.isEmpty()) {
            detail.append("  ").append(row.pairs);
        }
        if (!row.note.isEmpty()) {
            detail.append("  ").append(noteText(row.note));
        }
        view.setText(head.toString() + "\n" + detail);
        view.setTextSize(13f);
        view.setTextColor(getColor(R.color.ink));
        return view;
    }

    private String noteText(String note) {
        if ("hidden_ssid".equals(note)) {
            return getString(R.string.convert_note_hidden);
        }
        if ("not_crackable".equals(note)) {
            return getString(R.string.convert_note_not_crackable);
        }
        return note;
    }

    // ---------------------------------------------------------------- helpers

    private static String num(long value) {
        return String.format(Locale.US, "%,d", value);
    }

    private static String seconds(double value) {
        return String.format(Locale.US, "%.1fs", value);
    }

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
}
