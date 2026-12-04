# Keep the Python/Android bridge entry points reachable.
-keep class com.chaquo.python.** { *; }
-keep class ma.pixiedust.app.core.Bridge { *; }

# Chaquopy reflects on Java objects handed to Python (log callbacks).
-keep interface ma.pixiedust.app.core.Bridge$LogSink { *; }
-keep class * implements ma.pixiedust.app.core.Bridge$LogSink { *; }

# The cracker hands this object to Python, which calls onProgress/onWord by
# name. R8 cannot see those calls, so without this rule it deletes them and the
# screen never leaves 0% even though the run is working.
-keep class ma.pixiedust.app.core.WpaCracker { *; }
# Same for the stop flag, which Python polls through shouldStop().
-keep class ma.pixiedust.app.core.WpaCracker$StopFlag { *; }

# AndroidX/Material reflect on these.
-keep class androidx.appcompat.widget.** { *; }
-dontwarn org.conscrypt.**
