package ma.pixiedust.app.ui;

import android.content.Context;
import android.graphics.Typeface;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.text.style.RelativeSizeSpan;
import android.text.style.StyleSpan;

import androidx.core.content.ContextCompat;

import java.util.List;
import java.util.regex.Pattern;

import ma.pixiedust.app.R;

/**
 * Renders the engine's plain operation log as one terminal transcript, in the
 * classic reaver / pixiewps style: every line starts with a coloured tag and the
 * line itself is coloured by its meaning.
 *
 * <p>The Python bridge labels each line with {@code [INFO]}, {@code [OK]},
 * {@code [WARN]}, {@code [ERROR]} or {@code [PARAM]}; those labels become the
 * terminal tags {@code [*]}, {@code [+]}, {@code [!]}, {@code [-]} and
 * {@code [P]}. Lines without a level (notes from the screen) are INFO.
 */
public final class TerminalLog {

    /** Tags used in front of every line. */
    private static final String TAG_INFO = "[*]";
    private static final String TAG_OK = "[+]";
    private static final String TAG_WARN = "[!]";
    private static final String TAG_ERROR = "[-]";
    private static final String TAG_PARAM = "[P]";

    private static final int INFO = 0;
    private static final int OK = 1;
    private static final int WARN = 2;
    private static final int ERROR = 3;
    private static final int PARAM = 4;
    /** Untagged lines: the aircrack-style blocks the cracker prints itself. */
    private static final int PLAIN = 5;
    private static final int DIM = 6;
    private static final int KEY = 7;

    /**
     * Prefixes for untagged lines. Aircrack prints its progress block without
     * the {@code [*]} style tag, so the cracker marks those lines with one of
     * these control characters instead of a level.
     */
    private static final char P_PLAIN = '\u0001';
    private static final char P_DIM = '\u0002';
    private static final char P_KEY = '\u0003';

    /** A line printed as-is, in the normal terminal colour. */
    public static String plain(String text) {
        return P_PLAIN + (text == null ? "" : text);
    }

    /** A line printed as-is, dimmed: progress and timings. */
    public static String dim(String text) {
        return P_DIM + (text == null ? "" : text);
    }

    /** A line printed as-is, in green and bold: the moment a key is found. */
    public static String key(String text) {
        return P_KEY + (text == null ? "" : text);
    }

    /** Block cursor drawn after the last line while a run is live. */
    private static final String CURSOR = "\u258C";

    /**
     * Rich markup the engine's human strings may still carry, e.g.
     * {@code [bold]M1[/bold]}. Only known style names are removed, so real
     * prefixes such as {@code [WPS]} or {@code [PMKID]} survive.
     */
    private static final Pattern STYLE = Pattern.compile(
            "\\[/?(?:bold|dim|italic|underline|cyan|green|red|yellow|blue|magenta"
                    + "|white|orange1|bright_[a-z_]+)(?:\\s+[a-z_0-9]+)?\\]"
                    + "|\\[/\\]");

    private TerminalLog() {
    }

    /**
     * Plain text of the transcript, used to detect a real change before paying
     * for a new spannable. Mirrors {@link #render} exactly.
     */
    public static String plain(List<String> lines, boolean live) {
        StringBuilder out = new StringBuilder();
        if (lines != null) {
            for (String raw : lines) {
                String body = clean(raw);
                if (body.isEmpty()) {
                    continue;
                }
                int kind = kindOf(raw);
                if (kind >= PLAIN) {
                    out.append(body).append('\n');
                } else {
                    out.append(tagOf(kind)).append(' ').append(body).append('\n');
                }
            }
        }
        if (live) {
            out.append(CURSOR);
        }
        return out.toString();
    }

    /** The coloured transcript for the terminal {@code TextView}. */
    public static CharSequence render(Context context, List<String> lines, boolean live) {
        SpannableStringBuilder out = new SpannableStringBuilder();
        if (lines != null) {
            for (String raw : lines) {
                String body = clean(raw);
                if (body.isEmpty()) {
                    continue;
                }
                int kind = kindOf(raw);
                if (kind >= PLAIN) {
                    appendRaw(out, body, rawColor(context, kind), kind == KEY);
                    continue;
                }
                appendLine(out, tagOf(kind), body, tagColor(context, kind), bodyColor(context, kind));
            }
        }
        if (live) {
            int start = out.length();
            out.append(CURSOR);
            out.setSpan(new ForegroundColorSpan(color(context, R.color.terminal_dim)),
                    start, out.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        return out;
    }

    private static void appendLine(SpannableStringBuilder out, String tag, String body,
                                   int tagColor, int bodyColor) {
        int tagStart = out.length();
        out.append(tag).append(' ');
        out.setSpan(new StyleSpan(Typeface.BOLD), tagStart, out.length(),
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        out.setSpan(new ForegroundColorSpan(tagColor), tagStart, out.length(),
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);

        int bodyStart = out.length();
        out.append(body).append('\n');
        out.setSpan(new ForegroundColorSpan(bodyColor), bodyStart, out.length(),
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    }

    /** An untagged aircrack-style line, optionally in green bold. */
    private static void appendRaw(SpannableStringBuilder out, String body, int color,
                                  boolean key) {
        int start = out.length();
        out.append(body).append('\n');
        out.setSpan(new ForegroundColorSpan(color), start, out.length(),
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        if (key) {
            out.setSpan(new StyleSpan(Typeface.BOLD), start, out.length(),
                    Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            out.setSpan(new RelativeSizeSpan(1.2f), start, out.length(),
                    Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
    }

    /** Drops the bridge level prefix and any leftover rich-text markup. */
    private static String clean(String raw) {
        if (raw == null) {
            return "";
        }
        String text = raw;
        if (!text.isEmpty()) {
            char first = text.charAt(0);
            if (first == P_PLAIN || first == P_DIM || first == P_KEY) {
                text = text.substring(1);
            }
        }
        boolean level = true;
        if (text.startsWith("[INFO]")) {
            text = text.substring(6);
        } else if (text.startsWith("[OK]")) {
            text = text.substring(4);
        } else if (text.startsWith("[WARN]")) {
            text = text.substring(6);
        } else if (text.startsWith("[ERROR]")) {
            text = text.substring(7);
        } else if (text.startsWith("[PARAM]")) {
            text = text.substring(7);
        } else {
            level = false;
        }
        text = STYLE.matcher(text).replaceAll("");
        if (level && text.startsWith(" ")) {
            // Exactly the one space the bridge puts after the level; any extra
            // space is the engine aligning its own columns and is kept.
            text = text.substring(1);
        }
        int end = text.length();
        while (end > 0 && Character.isWhitespace(text.charAt(end - 1))) {
            end--;
        }
        return text.substring(0, end);
    }

    private static int kindOf(String raw) {
        if (raw == null || raw.isEmpty()) {
            return INFO;
        }
        switch (raw.charAt(0)) {
            case P_PLAIN:
                return PLAIN;
            case P_DIM:
                return DIM;
            case P_KEY:
                return KEY;
            default:
                break;
        }
        if (raw.startsWith("[ERROR]")) {
            return ERROR;
        }
        if (raw.startsWith("[WARN]")) {
            return WARN;
        }
        if (raw.startsWith("[OK]")) {
            return OK;
        }
        if (raw.startsWith("[PARAM]")) {
            return PARAM;
        }
        return INFO;
    }

    private static String tagOf(int kind) {
        switch (kind) {
            case OK:
                return TAG_OK;
            case WARN:
                return TAG_WARN;
            case ERROR:
                return TAG_ERROR;
            case PARAM:
                return TAG_PARAM;
            case INFO:
            default:
                return TAG_INFO;
        }
    }

    private static int tagColor(Context context, int kind) {
        switch (kind) {
            case OK:
                return color(context, R.color.terminal_ok);
            case WARN:
                return color(context, R.color.terminal_warn);
            case ERROR:
                return color(context, R.color.terminal_err);
            case PARAM:
                return color(context, R.color.terminal_param);
            case INFO:
            default:
                return color(context, R.color.terminal_info);
        }
    }

    private static int bodyColor(Context context, int kind) {
        switch (kind) {
            case OK:
                return color(context, R.color.terminal_ok);
            case WARN:
                return color(context, R.color.terminal_warn);
            case ERROR:
                return color(context, R.color.terminal_err);
            case PARAM:
            case INFO:
            default:
                return color(context, R.color.terminal_text);
        }
    }

    /** Colour of an untagged line: dim for progress, green for the key. */
    private static int rawColor(Context context, int kind) {
        switch (kind) {
            case DIM:
                return color(context, R.color.terminal_dim);
            case KEY:
                return color(context, R.color.terminal_ok);
            case PLAIN:
            default:
                return color(context, R.color.terminal_text);
        }
    }

    private static int color(Context context, int res) {
        return ContextCompat.getColor(context, res);
    }
}
