/*
 * bench_android.c - times the native PMK core on the phone itself.
 *
 * Freestanding on purpose: no libc, no dynamic loader, so it can be pushed to
 * /data/local/tmp and executed by the adb shell on any Android without root.
 * Talks to the kernel with raw syscalls (write, clock_gettime, exit_group).
 *
 * Built with:
 *   zig cc -target aarch64-linux-android -O2 -nostdlib -static \
 *          -fno-stack-protector -o bench_android bench_android.c wpa_core.c
 */

#include <stdint.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;

int wpa_pmk_batch(const u8 *pw, const u32 *lens, u32 count,
                  const u8 *ssid, u32 ssid_len, u8 *out);

/* ------------------------------------------------------------------ syscall */

static long sys6(long n, long a, long b, long c, long d, long e, long f) {
    register long x8 __asm__("x8") = n;
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    register long x4 __asm__("x4") = e;
    register long x5 __asm__("x5") = f;
    __asm__ volatile("svc #0"
                     : "+r"(x0)
                     : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5)
                     : "memory");
    return x0;
}

#define SYS_write 64
#define SYS_exit_group 94
#define SYS_clock_gettime 113
#define CLOCK_MONOTONIC 1

static void write_str(const char *s) {
    long n = 0;
    while (s[n]) {
        n++;
    }
    sys6(SYS_write, 1, (long)s, n, 0, 0, 0);
}

static void write_u64(u64 value) {
    char buf[24];
    int i = 24;
    if (value == 0) {
        sys6(SYS_write, 1, (long)"0", 1, 0, 0, 0);
        return;
    }
    while (value > 0) {
        buf[--i] = (char)('0' + (value % 10));
        value /= 10;
    }
    sys6(SYS_write, 1, (long)(buf + i), 24 - i, 0, 0, 0);
}

static void write_tenths(u64 value) {
    write_u64(value / 10);
    sys6(SYS_write, 1, (long)".", 1, 0, 0, 0);
    write_u64(value % 10);
}

static u64 now_ms(void) {
    u64 ts[2];
    sys6(SYS_clock_gettime, CLOCK_MONOTONIC, (long)ts, 0, 0, 0, 0);
    return ts[0] * 1000u + ts[1] / 1000000u;
}

static void exit_now(int code) {
    sys6(SYS_exit_group, code, 0, 0, 0, 0, 0);
    for (;;) {
    }
}

/* ---------------------------------------------------------------- the bench */

static u8 pw[4][64];
static u32 lens[4];
static u8 out[128];
static const u8 ssid[] = "inwi Home 4G03B5CA";

/* Runs `count` lanes (4 = vector, 1 = scalar) for `millis`, returns guesses/s * 10. */
static u64 measure(u32 count, u64 millis, u64 *guesses) {
    u64 started = now_ms();
    u64 done = 0;
    u64 limit = started + millis;
    u32 lane;

    for (lane = 0; lane < 4; lane++) {
        /* Eight-character candidates, all plausible passphrases. */
        pw[lane][0] = (u8)('a' + lane);
        pw[lane][1] = (u8)('0' + lane);
        pw[lane][2] = 'x';
        pw[lane][3] = (u8)('A' + lane);
        pw[lane][4] = '9';
        pw[lane][5] = 'z';
        pw[lane][6] = (u8)('m' + lane);
        pw[lane][7] = '7';
        lens[lane] = 8;
    }

    while (now_ms() < limit) {
        wpa_pmk_batch(pw[0], lens, count, ssid, sizeof(ssid) - 1, out);
        done += count;
    }
    *guesses = done;
    return done * 10000u / (now_ms() - started); /* per second, x10 */
}

void _start(void) {
    u64 guesses;
    u64 rate;

#ifdef LONG_RUN
    {
        int window;
        write_str("sustained:\n");
        for (window = 0; window < 6; window++) {
            rate = measure(4, 10000, &guesses);
            write_str("  ");
            write_u64((u64)(window + 1) * 10);
            write_str("s ");
            write_tenths(rate);
            write_str(" pmk/s\n");
        }
        exit_now(0);
    }
#endif

    write_str("wpa core on this phone\n");

    measure(4, 250, &guesses); /* warm up: caches, cpu governor */

    rate = measure(4, 2000, &guesses);
    write_str("4-lane vector : ");
    write_tenths(rate);
    write_str(" pmk/s   (");
    write_u64(guesses);
    write_str(" computed)\n");

#ifndef ONLY_VECTOR
    rate = measure(1, 1200, &guesses);
    write_str("1-lane scalar : ");
    write_tenths(rate);
    write_str(" pmk/s   (");
    write_u64(guesses);
    write_str(" computed)\n");
#endif

    exit_now(0);
}
