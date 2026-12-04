/*
 * selftest_android.c - prints PMKs derived on the phone, as hex, so the
 * ARMv8 crypto build and the portable build can be diffed against each other
 * and against Python's hashlib on the build machine.
 *
 * Freestanding (no libc, no loader) so it can be pushed to /data/local/tmp and
 * run by the adb shell without root.  Build it twice with and without
 * -DWPA_CRYPTO_EXT and diff the two outputs.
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

static void write_buf(const char *s, long n) {
    sys6(SYS_write, 1, (long)s, n, 0, 0, 0);
}

static void write_str(const char *s) {
    long n = 0;
    while (s[n]) {
        n++;
    }
    write_buf(s, n);
}

static void write_hex(const u8 *p, u32 n) {
    static const char digits[] = "0123456789abcdef";
    char pair[2];
    u32 i;
    for (i = 0; i < n; i++) {
        pair[0] = digits[p[i] >> 4];
        pair[1] = digits[p[i] & 15u];
        write_buf(pair, 2);
    }
}

static void exit_now(int code) {
    sys6(SYS_exit_group, code, 0, 0, 0, 0, 0);
    for (;;) {
    }
}

/* ------------------------------------------------------------------- probes */

static u32 slen(const char *s) {
    u32 n = 0;
    while (s[n]) {
        n++;
    }
    return n;
}

/* Fixed-size char arrays on purpose: a -nostdlib static binary gets no
 * relocation pass, so a table of pointers would hold unrelocated addresses. */
struct probe {
    char pw[4][65];
    char ssid[33];
};

static const struct probe PROBES[] = {
    {{"password", "12345678", "letmein!", "qwertyui"}, "IEEE802.11"},
    {{"1", "22", "333", "4444"}, "home"},
    {{"inwi Home 4G03B5CA", "a", "",
      "012345678901234567890123456789012345678901234567890123456789012"},
     "inwi Home 4G03B5CA"},
    {{"un deux trois", "x y z", "0123456789abcdef", "short"}, ""},
    {{"MiFi_1234", "Orange-2.4G", "TP-LINK_4ADED2", "inwi fibro"},
     "TP-LINK_4ADED2"},
    {{"0123456789012345678901234567890123456789012345678901234567890123",
      "012345678901234567890123456789012345678901234567890123456789012",
      "z", ""},
     "0123456789abcdef0123456789abcdef"},
};

static u8 pwslots[4][64];
static u32 lens[4];
static u8 out[128];

static void write_u32(u32 v) {
    char buf[12];
    int i = 12;
    if (v == 0) {
        write_buf("0", 1);
        return;
    }
    while (v > 0) {
        buf[--i] = (char)('0' + (v % 10));
        v /= 10;
    }
    write_buf(buf + i, 12 - i);
}

void _start(void) {
    u32 n;
    u32 lane;
    u32 i;

#ifdef EXIT_ONLY
    exit_now(0);
#endif
#ifdef HELLO
    write_str("hello\n");
    exit_now(0);
#endif

    for (n = 0; n < (u32)(sizeof(PROBES) / sizeof(PROBES[0])); n++) {
#ifdef FIRST_ONLY
        if (n > 0) {
            break;
        }
#endif
        for (lane = 0; lane < 4; lane++) {
            u32 len = slen(PROBES[n].pw[lane]);
            for (i = 0; i < len; i++) {
                pwslots[lane][i] = (u8)PROBES[n].pw[lane][i];
            }
            lens[lane] = len;
        }
        if (wpa_pmk_batch(pwslots[0], lens, 4,
                          (const u8 *)PROBES[n].ssid, slen(PROBES[n].ssid),
                          out) != 0) {
            write_str("err\n");
            continue;
        }
        for (lane = 0; lane < 4; lane++) {
            write_str("case ");
            write_u32(n);
            write_str(" lane ");
            write_u32(lane);
            write_str(" ");
            write_hex(out + 32 * lane, 32);
            write_str("\n");
        }
    }
    exit_now(0);
}
