package ma.pixiedust.app.core;

import android.app.DownloadManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentSender;
import android.content.pm.PackageInstaller;
import android.database.Cursor;

import java.io.File;

/**
 * Receives DownloadManager's completion broadcast, verifies the APK against the
 * published SHA-256 and the installed signing certificate, then says it is ready.
 * A bad download is discarded; the installed app is never touched.
 */
public class UpdateReceiver extends BroadcastReceiver {

    /** The in-app installer's session callback, sent back to this receiver. */
    public static final String ACTION_INSTALL_COMMIT = "ma.pixiedust.app.action.INSTALL_COMMIT";
    public static final String EXTRA_SESSION_ID = "install_session_id";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null) {
            return;
        }
        if (ACTION_INSTALL_COMMIT.equals(intent.getAction())) {
            onInstallStatus(context, intent);
            return;
        }
        if (!DownloadManager.ACTION_DOWNLOAD_COMPLETE.equals(intent.getAction())) {
            return;
        }
        long id = intent.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID, -1L);
        if (id < 0) {
            return;
        }
        Prefs prefs = new Prefs(context);
        String path = prefs.pendingUpdatePath();
        if (path == null || path.isEmpty() || prefs.pendingUpdateId() != id) {
            return;
        }

        DownloadManager manager =
                (DownloadManager) context.getSystemService(Context.DOWNLOAD_SERVICE);
        if (manager == null) {
            return;
        }
        int status = -1;
        try (Cursor cursor = manager.query(new DownloadManager.Query().setFilterById(id))) {
            if (cursor != null && cursor.moveToFirst()) {
                status = cursor.getInt(cursor.getColumnIndexOrThrow(
                        DownloadManager.COLUMN_STATUS));
            }
        } catch (Exception ignored) {
            status = -1;
        }

        if (status != DownloadManager.STATUS_SUCCESSFUL) {
            prefs.clearPendingUpdate();
            UpdateNotifier.failed(context);
            return;
        }

        File apk = new File(path);
        ApkVerifier.Result result = ApkVerifier.verify(context, apk, prefs.pendingUpdateSha());
        if (result == ApkVerifier.Result.OK) {
            UpdateNotifier.ready(context);
            return;
        }

        prefs.clearPendingUpdate();
        // Do not leave an unverified installer on disk.
        //noinspection ResultOfMethodCallIgnored
        apk.delete();
        UpdateNotifier.failed(context);
    }

    /**
     * PackageInstaller's answer: either the user still has to confirm (we open
     * the system sheet ourselves) or the session ended.
     */
    private void onInstallStatus(Context context, Intent intent) {
        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS,
                PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            IntentSender sender = intent.getParcelableExtra(Intent.EXTRA_INTENT);
            if (sender == null) {
                return;
            }
            Intent confirm = new Intent();
            confirm.putExtra(Intent.EXTRA_INTENT, sender);
            confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            try {
                context.startActivity(confirm);
            } catch (Exception ignored) {
                UpdateNotifier.failed(context);
            }
            return;
        }
        if (status == PackageInstaller.STATUS_SUCCESS) {
            // The package manager replaces this process; nothing else to do.
            return;
        }
        UpdateNotifier.failed(context);
    }
}
