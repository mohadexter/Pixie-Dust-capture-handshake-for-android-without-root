package ma.pixiedust.app.ui;

import android.app.Activity;
import android.app.Dialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.core.content.ContextCompat;

import java.util.List;
import java.util.Locale;

import ma.pixiedust.app.R;

/**
 * Centered result card shown when a capture really produced a value: a check
 * badge, the result title, one monospace box of labelled values and the actions
 * that matter. Shared by PMKID, handshake capture and the PixieDust attack
 * result so every success looks the same.
 */
public final class SuccessSheet {

    /** One labelled value inside the monospace box. */
    public static final class Row {
        final String label;
        final String value;
        final int colorRes;

        public Row(String label, String value, int colorRes) {
            this.label = label == null ? "" : label;
            this.value = value == null ? "" : value;
            this.colorRes = colorRes;
        }
    }

    /** One text action in the bottom-right corner. */
    public static final class Action {
        final String label;
        final int colorRes;
        final Runnable run;

        public Action(String label, int colorRes, Runnable run) {
            this.label = label == null ? "" : label;
            this.colorRes = colorRes;
            this.run = run;
        }
    }

    private SuccessSheet() {
    }

    public static void show(Activity activity, String title, String subtitle,
                            List<Row> rows, List<Action> actions) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) {
            return;
        }
        Dialog dialog = new Dialog(activity);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        View content = activity.getLayoutInflater().inflate(R.layout.sheet_result, null);
        dialog.setContentView(content);
        dialog.setCanceledOnTouchOutside(true);

        TextView titleView = content.findViewById(R.id.sheetTitle);
        TextView subtitleView = content.findViewById(R.id.sheetSubtitle);
        titleView.setText(title);

        if (subtitle == null || subtitle.trim().isEmpty()) {
            subtitleView.setVisibility(View.GONE);
        } else {
            subtitleView.setText(subtitle);
        }

        LinearLayout box = content.findViewById(R.id.sheetRows);
        if (rows == null || rows.isEmpty()) {
            box.setVisibility(View.GONE);
        } else {
            for (int i = 0; i < rows.size(); i++) {
                if (i > 0) {
                    box.addView(dividerView(activity));
                }
                box.addView(rowView(activity, rows.get(i)));
            }
        }

        LinearLayout actionRow = content.findViewById(R.id.sheetActions);
        if (actions != null) {
            for (Action action : actions) {
                actionRow.addView(actionView(activity, dialog, action));
            }
        }

        // A transparent window so the card's own rounded background is the
        // only thing visible, centered like the approved mockup.
        Window window = dialog.getWindow();
        if (window != null) {
            window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            window.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            WindowManager.LayoutParams params = window.getAttributes();
            params.gravity = Gravity.CENTER;
            params.dimAmount = 0.38f;
            window.setAttributes(params);
        }

        int screen = activity.getResources().getDisplayMetrics().widthPixels;
        int width = Math.max(dp(activity, 280f),
                Math.min(screen - dp(activity, 48f), dp(activity, 420f)));
        dialog.setOnShowListener(d -> {
            Window shown = dialog.getWindow();
            if (shown != null) {
                shown.setLayout(width, ViewGroup.LayoutParams.WRAP_CONTENT);
            }
        });
        dialog.show();
    }

    /**
     * One value: a small coloured label on top, the value itself in large
     * monospace right under it. Centred so PIN and password always line up,
     * left aligned only when a long path has to wrap.
     */
    private static View rowView(Activity activity, Row row) {
        boolean wide = row.value.length() > 34;
        LinearLayout block = new LinearLayout(activity);
        block.setOrientation(LinearLayout.VERTICAL);
        block.setGravity(wide ? Gravity.START : Gravity.CENTER_HORIZONTAL);

        if (!row.label.isEmpty()) {
            TextView label = new TextView(activity);
            label.setText(row.label.toUpperCase(Locale.US));
            label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11f);
            label.setTypeface(Typeface.DEFAULT_BOLD);
            label.setLetterSpacing(0.14f);
            label.setGravity(wide ? Gravity.START : Gravity.CENTER);
            label.setTextColor(ContextCompat.getColor(activity,
                    row.colorRes == 0 ? R.color.indigo : row.colorRes));
            block.addView(label);
        }

        TextView value = new TextView(activity);
        value.setText(row.value);
        value.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        value.setTextSize(TypedValue.COMPLEX_UNIT_SP, valueSize(row.value));
        value.setTextColor(ContextCompat.getColor(activity, R.color.ink));
        value.setTextIsSelectable(true);
        value.setGravity(wide ? Gravity.START : Gravity.CENTER);
        value.setLetterSpacing(0.03f);
        value.setLineSpacing(dp(activity, 5f), 1f);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(activity, 5f);
        value.setLayoutParams(params);
        block.addView(value);
        return block;
    }

    /** Big for a PIN, smaller as the value grows so nothing gets clipped. */
    private static float valueSize(String value) {
        int n = value == null ? 0 : value.length();
        if (n <= 12) {
            return 26f;
        }
        if (n <= 20) {
            return 23f;
        }
        if (n <= 34) {
            return 19f;
        }
        return 14.5f;
    }

    private static View dividerView(Activity activity) {
        View line = new View(activity);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(activity, 1f));
        params.topMargin = dp(activity, 14f);
        params.bottomMargin = dp(activity, 14f);
        line.setLayoutParams(params);
        line.setBackgroundColor(ContextCompat.getColor(activity, R.color.line));
        return line;
    }

    private static View actionView(Activity activity, Dialog dialog, Action action) {
        TextView button = new TextView(activity);
        button.setText(action.label);
        button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
        button.setTypeface(Typeface.DEFAULT_BOLD);
        button.setGravity(Gravity.CENTER);
        button.setTextColor(ContextCompat.getColor(activity,
                action.colorRes == 0 ? R.color.indigo : action.colorRes));
        button.setPadding(dp(activity, 12f), dp(activity, 10f),
                dp(activity, 12f), dp(activity, 10f));
        TypedValue ripple = new TypedValue();
        activity.getTheme().resolveAttribute(
                android.R.attr.selectableItemBackground, ripple, true);
        if (ripple.resourceId != 0) {
            button.setBackgroundResource(ripple.resourceId);
        }
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMarginStart(dp(activity, 4f));
        button.setLayoutParams(params);
        button.setOnClickListener(v -> {
            dialog.dismiss();
            if (action.run != null) {
                action.run.run();
            }
        });
        return button;
    }

    private static int dp(Activity activity, float value) {
        return Math.round(Ui.dp(activity, value));
    }
}
