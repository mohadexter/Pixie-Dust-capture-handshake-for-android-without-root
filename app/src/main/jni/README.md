# Native PMK core

Two prebuilt libraries live in `app/src/main/jniLibs/arm64-v8a/`:

| file | what it is | loaded when |
| --- | --- | --- |
| `libwpa.so` | portable NEON core | always (fallback) |
| `libwpa_ce.so` | same source + ARMv8 SHA-1 instructions | `/proc/cpuinfo` lists `sha1` on every core |

Neither is compiled by Gradle: there is no `externalNativeBuild` here, so the
APK simply packages whatever is in `jniLibs`. `pixie_android/wpa_native.py`
loads `libwpa_ce.so` first when the CPU can run it, otherwise `libwpa.so`,
checks whichever it got against `hashlib`, and falls back to `hashlib` if
anything is off.

## What it does

One guess is `PBKDF2-HMAC-SHA1(password, ssid, 4096, 32)` -- 8192 SHA-1
compressions of a 64-byte block. `wpa_pmk_batch` derives **four** candidates in
one 128-bit vector because the salt block is identical in every lane and only
the HMAC pads differ. That is where the speed comes from.

The portable loop is bounded by the NEON shift pipe: every SHA-1 round needs
`ROL5(A)` and `ROL30(B)`, and a NEON rotate is two shifts. The crypto build
does the same work with `sha1c`/`sha1p`/`sha1m` (four rounds per instruction)
and `sha1su0`/`sha1su1` (the message schedule), and it runs the four vector
lanes **interleaved** in one instruction stream: the SHA-1 chain is serial, so
an in-order A55 would otherwise idle between dependent groups. Measured on a
Helio G85, one lane costs ~580 PMKs/s and four interleaved lanes reach ~790 on
an A55 and ~1,110 on an A75, which is ~5,950/s across eight threads in the app.

The instructions are reached through `target("sha2")` on the two hashing
functions, so the rest of the object stays baseline ARMv8-A: nothing outside
that section can trap on an older core. They are *not* safe on a CPU without
the extension, which is exactly why this is a separate library and why the
loader refuses it unless `/proc/cpuinfo` mentions `sha1` for every core (a
big.LITTLE part with the extension only on its big cores is rejected, since a
worker thread cannot pick its core).

Both libraries depend on nothing: no libc, no libm, no `DT_NEEDED` entries at
all, so they load on any arm64 Android and cannot clash with the platform's own
libraries.

## Rebuilding (no NDK needed)

Zig (~75 MB) carries clang and lld, so the Android toolchain is not required:

```
zig cc -target aarch64-linux-android -O3 -fPIC -shared -nostdlib \
       -fvisibility=hidden -Wl,--no-undefined \
       -o app/src/main/jniLibs/arm64-v8a/libwpa.so app/src/main/jni/wpa_core.c

zig cc -target aarch64-linux-android -O3 -fPIC -shared -nostdlib \
       -fvisibility=hidden -Wl,--no-undefined -DWPA_CRYPTO_EXT \
       -o app/src/main/jniLibs/arm64-v8a/libwpa_ce.so app/src/main/jni/wpa_core.c
```

`armeabi-v7a` is deliberately left without either library: those phones are
slow enough that the Python fallback is not the bottleneck, a 32-bit NEON build
would need a separate code path, and no v7 CPU has the SHA-1 extension.

## Checking it on a desktop before trusting it

The same source builds for the host, where it can be diffed against
`hashlib.pbkdf2_hmac` case by case:

```
zig cc -O2 -DWPA_TEST -o coretest wpa_core.c test_main.c
```

`test_main.c` reads one line per case -- four passwords and an SSID, hex, `-`
for empty -- and prints the four PMKs it derives; `coretest 1`..`coretest 4`
select how many lanes are filled. `-DWPA_TEST` swaps the local `memcpy`/`memset`
for the system ones and adds `sha1`/`sha4`/`hmac` self test entry points.

The x64 build of the same file (`zig cc -O3 -shared -o wpa_core.dll wpa_core.c`)
is what `PIXIEDUST_WPA_LIB=...` points `wpa_native.py` at when running the
cracker and the speed test on a computer instead of a phone.

## Checking the crypto path on the phone

`selftest_android.c` prints PMKs derived on the device, so the two builds can be
diffed against each other and against `hashlib` -- the only way to test code
that x86 cannot run:

```
zig cc -target aarch64-linux-android -O2 -nostdlib -static \
       -fno-stack-protector -fno-builtin -o st_ce selftest_android.c wpa_core.c -DWPA_CRYPTO_EXT
adb push st_ce /data/local/tmp/ && adb shell chmod 755 /data/local/tmp/st_ce
adb shell /data/local/tmp/st_ce
```

Build it once more without `-DWPA_CRYPTO_EXT` and diff the two outputs. (A
`-nostdlib` static binary gets no relocation pass, which is why the probe table
holds char arrays rather than pointers.)

`bench_android.c` is the speed rig: `-DONLY_VECTOR` times the 4-lane core only,
`-DLONG_RUN` prints six 10-second windows for spotting thermal throttling. Run
several copies at once to see how it scales across cores.
