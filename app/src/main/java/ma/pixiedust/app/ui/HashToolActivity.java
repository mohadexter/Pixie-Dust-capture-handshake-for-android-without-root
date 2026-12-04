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
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import ma.pixiedust.app.PixieApp;
import ma.pixiedust.app.R;
import ma.pixiedust.app.databinding.ActivityHashToolBinding;

/**
 * The hash-file manager: merge several {@code .hc22000} files into one
 * de-duplicated set, see which networks it covers, and export the result as
 * either a hash file or a spreadsheet-ready CSV.
 *
 * <p>Like the converter, this is files only: the radio is never opened.
 */
public class HashToolActivity extends AppCompatActivity {

    private ActivityHashToolBinding b;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private ActivityResultLauncher<String[]> pickHashes;

    private final List<File> files = new ArrayList<>();
    private final List<String> names = new ArrayList<>();
    /** Never reused, so a queued import cannot overwrite the file before it. */
    private int nextIndex;

    private static final class NetworkRow {
        String ssid = "";
        String bssid = "";
        String pairs = "";
        int hashes;
        int pmkid;
        int eapol;
    }

    private static final class Merged {
        boolean ok;
        String error = "";
        String text = "";
        String csv = "";
        int files;
        int hashes;
        int invalid;
        final List<NetworkRow> networks = new ArrayList<>();
    }

    private Merged merged;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivityHashToolBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);

        pickHashes = registerForActivityResult(
                new ActivityResultContracts.OpenMultipleDocuments(),
                uris -> {
                    if (uris != null && !uris.isEmpty()) {
                        importFiles(uris);
                    }
                });

        b.btnBack.setOnClickListener(v -> finish());
        b.rowFiles.setOnClickListener(v -> pickHashes.launch(new String[]{"*/*"}));
        b.btnMerge.setOnClickListener(v -> merge());
        b.btnSaveHashes.setOnClickListener(v -> saveMerged(
                "merged.hc22000", merged.text, "application/octet-stream", "hc22000"));
        b.btnSaveCsv.setOnClickListener(v -> saveMerged(
                "merged.csv", merged.csv, "text/csv", "csv"));

        render();
    }

    @Override
    protected void onDestroy() {
        io.shutdownNow();
        super.onDestroy();
    }

    // ------------------------------------------------------------------- files

    private void importFiles(List<Uri> uris) {
        io.submit(() -> {
            File dir = new File(getCacheDir(), "hashtool");
            //noinspection ResultOfMethodCallIgnored
            dir.mkdirs();
            List<File> added = new ArrayList<>();
            List<String> addedNames = new ArrayList<>();
            for (Uri uri : uris) {
                File dest = new File(dir, "hash-" + nextIndex + ".hc22000");
                nextIndex++;
                if (copy(uri, dest)) {
                    added.add(dest);
                    addedNames.add(displayName(uri));
                }
            }
            runOnUiThread(() -> {
                files.addAll(added);
                names.addAll(addedNames);
                merged = null;
                if (added.isEmpty()) {
                    Ui.toast(this, R.string.hashtool_import_failed);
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
        return last == null ? "hash.hc22000" : last;
    }

    // ------------------------------------------------------------------- merge

    private void merge() {
        if (files.isEmpty()) {
            return;
        }
        b.btnMerge.setEnabled(false);
        b.btnMerge.setText(R.string.hashtool_merging);
        merged = null;
        renderResult();

        List<File> snapshot = new ArrayList<>(files);
        io.submit(() -> {
            Merged out = new Merged();
            try {
                StringBuilder joined = new StringBuilder();
                for (File file : snapshot) {
                    if (joined.length() > 0) {
                        joined.append('\n');
                    }
                    joined.append(file.getAbsolutePath());
                }
                PyObject res = Python.getInstance()
                        .getModule("pixie_android.hashtool")
                        .callAttr("merge", joined.toString());
                out.ok = bool(res.callAttr("get", "ok"));
                out.error = str(res.callAttr("get", "error"));
                out.text = str(res.callAttr("get", "text"));
                out.csv = str(res.callAttr("get", "csv"));
                out.files = intOf(res.callAttr("get", "files"));
                out.hashes = intOf(res.callAttr("get", "hashes"));
                out.invalid = intOf(res.callAttr("get", "invalid"));
                for (PyObject py : res.callAttr("get", "networks").asList()) {
                    NetworkRow row = new NetworkRow();
                    row.ssid = str(py.callAttr("get", "ssid"));
                    row.bssid = str(py.callAttr("get", "bssid"));
                    row.hashes = intOf(py.callAttr("get", "hashes"));
                    row.pmkid = intOf(py.callAttr("get", "pmkid"));
                    row.eapol = intOf(py.callAttr("get", "eapol"));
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
                out.error = t.getMessage() == null ? "merge_error" : t.getMessage();
            }
            Merged done = out;
            runOnUiThread(() -> {
                merged = done;
                if (!done.ok) {
                    Ui.toast(this, R.string.hashtool_none);
                }
                render();
            });
        });
    }

    private void saveMerged(String name, String text, String mime, String subfolder) {
        if (merged == null || !merged.ok || text == null || text.isEmpty()) {
            return;
        }
        String path = PixieApp.from(this).repo().publishText(name, text, mime, subfolder);
        if (path.isEmpty()) {
            Ui.toast(this, R.string.hashtool_save_failed);
        } else {
            Ui.toast(this, getString(R.string.hashtool_saved, path));
        }
    }

    // ---------------------------------------------------------------- render

    private void render() {
        if (b == null) {
            return;
        }
        b.fileName.setText(files.isEmpty()
                ? getString(R.string.hashtool_pick_none)
                : getString(R.string.hashtool_files_count, files.size()));
        if (files.isEmpty()) {
            b.fileMeta.setText(R.string.hashtool_pick_hint);
        } else {
            StringBuilder meta = new StringBuilder();
            for (String name : names) {
                if (meta.length() > 90) {
                    meta.append("…");
                    break;
                }
                if (meta.length() > 0) {
                    meta.append(", ");
                }
                meta.append(name);
            }
            b.fileMeta.setText(meta);
        }
        b.rowFiles.setEnabled(true);
        b.btnMerge.setEnabled(!files.isEmpty());
        b.btnMerge.setText(R.string.hashtool_merge);

        renderResult();
    }

    private void renderResult() {
        boolean show = merged != null && merged.ok;
        b.resultCard.setVisibility(show ? View.VISIBLE : View.GONE);
        if (!show) {
            return;
        }
        b.mergeSummary.setText(getString(R.string.hashtool_summary,
                num(merged.files), num(merged.hashes), num(merged.networks.size())));
        b.invalidText.setVisibility(merged.invalid > 0 ? View.VISIBLE : View.GONE);
        if (merged.invalid > 0) {
            b.invalidText.setText(getString(R.string.hashtool_invalid, num(merged.invalid)));
        }

        b.networksBox.removeAllViews();
        b.networksTitle.setVisibility(merged.networks.isEmpty() ? View.GONE : View.VISIBLE);
        for (NetworkRow row : merged.networks) {
            b.networksBox.addView(networkView(row));
        }
    }

    private View networkView(NetworkRow row) {
        android.widget.TextView view = new android.widget.TextView(this);
        android.widget.LinearLayout.LayoutParams params = new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = (int) Ui.dp(this, 10);
        view.setLayoutParams(params);

        String ssid = row.ssid.isEmpty() ? getString(R.string.scan_hidden) : row.ssid;
        StringBuilder detail = new StringBuilder();
        detail.append(getString(R.string.hashtool_network_counts,
                num(row.hashes), num(row.pmkid), num(row.eapol)));
        if (!row.pairs.isEmpty()) {
            detail.append("  ").append(row.pairs);
        }
        view.setText(ssid + "  " + row.bssid + "\n" + detail);
        view.setTextSize(13f);
        view.setTextColor(getColor(R.color.ink));
        return view;
    }

    private static String num(long value) {
        return String.format(Locale.US, "%,d", value);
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
}
