package ma.pixiedust.app.ui;

import android.os.Bundle;
import android.view.View;
import android.view.ViewTreeObserver;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;

import ma.pixiedust.app.PixieApp;
import ma.pixiedust.app.R;
import ma.pixiedust.app.core.Prefs;
import ma.pixiedust.app.databinding.ActivityDisclaimerBinding;

/**
 * Single upfront consent: the full terms, gated behind a real scroll and a
 * checkbox. The checkbox stays disabled until the end of the text is on
 * screen, and Continue stays disabled until the box is ticked. Declining
 * quits the app.
 */
public class DisclaimerActivity extends AppCompatActivity {

    private static final String KEY_UNLOCKED = "unlocked";

    private ActivityDisclaimerBinding b;
    private boolean unlocked;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        b = ActivityDisclaimerBinding.inflate(getLayoutInflater());
        setContentView(b.getRoot());
        Ui.paintSystemBars(this);

        Prefs prefs = PixieApp.from(this).prefs();

        b.agreeCheck.setOnCheckedChangeListener((button, checked) -> refreshGate());

        if (savedInstanceState != null && savedInstanceState.getBoolean(KEY_UNLOCKED, false)) {
            unlocked = true;
            applyUnlocked(false);
        } else {
            b.agreeCheck.setEnabled(false);
            refreshGate();
        }

        b.scroll.setOnScrollChangeListener((v, x, y, oldX, oldY) -> unlockIfAtEnd());
        b.scroll.getViewTreeObserver().addOnGlobalLayoutListener(
                new ViewTreeObserver.OnGlobalLayoutListener() {
                    @Override
                    public void onGlobalLayout() {
                        ViewTreeObserver observer = b.scroll.getViewTreeObserver();
                        if (observer.isAlive()) {
                            observer.removeOnGlobalLayoutListener(this);
                        }
                        // A screen tall enough to show everything needs no gate.
                        unlockIfAtEnd();
                    }
                });

        b.btnAccept.setOnClickListener(v -> {
            if (!b.agreeCheck.isChecked()) {
                return;
            }
            prefs.setDisclaimerAccepted(true);
            finish();
        });
        b.btnDecline.setOnClickListener(v -> quit());
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                quit();
            }
        });
    }

    /** Unlocks the checkbox once the last line of the terms is visible. */
    private void unlockIfAtEnd() {
        if (unlocked || b == null) {
            return;
        }
        if (!b.scroll.canScrollVertically(1)) {
            unlocked = true;
            applyUnlocked(true);
        }
    }

    private void applyUnlocked(boolean animate) {
        b.agreeCheck.setEnabled(true);
        b.scrollHint.setVisibility(View.GONE);
        refreshGate();
        if (animate) {
            b.agreeCheck.animate().alpha(1f).setDuration(180).start();
        }
    }

    /** Continue is enabled only with the terms read and the box ticked. */
    private void refreshGate() {
        boolean ready = unlocked && b.agreeCheck.isChecked();
        b.btnAccept.setEnabled(ready);
        b.btnAccept.setAlpha(ready ? 1f : 0.45f);
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        outState.putBoolean(KEY_UNLOCKED, unlocked);
    }

    private void quit() {
        finishAffinity();
    }
}
