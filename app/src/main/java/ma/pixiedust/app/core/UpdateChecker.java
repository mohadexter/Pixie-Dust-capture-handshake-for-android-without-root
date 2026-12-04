package ma.pixiedust.app.core;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Reads the release manifest published by the PixieCoreX project.
 *
 * <p>The manifest lives at {@code docs/update.json} on the default branch. It is
 * written for every GitHub release, so the app always follows the newest one.
 * When that file is not reachable the checker asks the GitHub Releases API for
 * the newest release and downloads the {@code update.json} asset attached to
 * it, so a release that only ships the APK still gets picked up.
 *
 * <p>Everything is optional: a failed request leaves the app untouched, and the
 * last good answer stays cached on disk as an offline fallback.
 */
public final class UpdateChecker {

    /** Manifest on the default branch: no rate limit, always the release data. */
    public static final String MANIFEST_URL = "https://raw.githubusercontent.com/"
            + "mohadexter/PixieCoreX/main/docs/update.json";

    /** Newest published release, used only when the manifest above is missing. */
    public static final String LATEST_RELEASE_URL =
            "https://api.github.com/repos/mohadexter/PixieCoreX/releases/latest";

    private static final long DAY_MS = 24L * 60L * 60L * 1000L;
    private static final int TIMEOUT_MS = 6000;

    public interface Callback {
        void onResult(UpdateManifest manifest);
    }

    private UpdateChecker() {
    }

    /** Last successful answer, without touching the network. May be null. */
    public static UpdateManifest cached(Context context) {
        return UpdateManifest.parse(new Prefs(context).cachedUpdate());
    }

    public static void checkAsync(Context context, boolean force, Callback callback) {
        Context app = context.getApplicationContext();
        Prefs prefs = new Prefs(app);
        UpdateManifest cached = UpdateManifest.parse(prefs.cachedUpdate());
        long age = System.currentTimeMillis() - prefs.updateCheckedAt();
        if (!force && cached != null && age < DAY_MS) {
            deliver(callback, cached);
            return;
        }
        new Thread(() -> {
            String body = null;
            try {
                body = downloadManifest();
            } catch (Exception ignored) {
                // Offline, DNS failure, GitHub down: keep the cached answer.
            }
            UpdateManifest fresh = UpdateManifest.parse(body);
            if (fresh != null) {
                prefs.setCachedUpdate(body);
                prefs.setUpdateCheckedAt(System.currentTimeMillis());
            }
            deliver(callback, fresh != null ? fresh : cached);
        }, "pixie-update").start();
    }

    /** Default-branch manifest first, then the newest release's own manifest asset. */
    private static String downloadManifest() throws Exception {
        try {
            return get(MANIFEST_URL, "application/json");
        } catch (Exception ignored) {
            // The branch file may not exist yet: fall through to the release API.
        }
        String asset = manifestAssetOfLatestRelease();
        if (asset == null || asset.isEmpty()) {
            return null;
        }
        return get(asset, "application/json");
    }

    /** URL of the {@code update.json} asset attached to the newest release. */
    private static String manifestAssetOfLatestRelease() {
        try {
            JSONObject release = new JSONObject(get(LATEST_RELEASE_URL, "application/vnd.github+json"));
            JSONArray assets = release.optJSONArray("assets");
            if (assets == null) {
                return null;
            }
            for (int i = 0; i < assets.length(); i++) {
                JSONObject asset = assets.optJSONObject(i);
                if (asset == null) {
                    continue;
                }
                String name = asset.optString("name", "");
                if ("update.json".equalsIgnoreCase(name)) {
                    return asset.optString("browser_download_url", "");
                }
            }
        } catch (Exception ignored) {
            // No network, rate limit or an unexpected payload: stay on the cache.
        }
        return null;
    }

    private static String get(String url, String accept) throws Exception {
        HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
        connection.setConnectTimeout(TIMEOUT_MS);
        connection.setReadTimeout(TIMEOUT_MS);
        connection.setInstanceFollowRedirects(true);
        connection.setRequestProperty("Accept", accept);
        connection.setRequestProperty("User-Agent", "PixieCoreX");
        try (InputStream in = connection.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            int read;
            while ((read = in.read(buffer)) > 0) {
                out.write(buffer, 0, read);
            }
            return new String(out.toByteArray(), StandardCharsets.UTF_8);
        } finally {
            connection.disconnect();
        }
    }

    private static void deliver(Callback callback, UpdateManifest manifest) {
        if (callback == null) {
            return;
        }
        new Handler(Looper.getMainLooper()).post(() -> callback.onResult(manifest));
    }
}
