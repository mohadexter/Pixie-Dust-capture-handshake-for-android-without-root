/* Test harness: reads "pw1 pw2 pw3 pw4 ssid" as hex strings per line and
 * prints the four derived PMKs as hex. Used to check the vectorised core
 * against Python's hashlib on the build machine. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

int wpa_pmk_batch(const unsigned char *pw, const unsigned int *lens,
                  unsigned int count, const unsigned char *ssid,
                  unsigned int ssid_len, unsigned char *out);
void test_sha1(const unsigned char *p, unsigned int n, unsigned char out[20]);
void test_hmac(const unsigned char *key, unsigned int klen,
               const unsigned char *msg, unsigned int mlen, unsigned char out[20]);
void test_sha1_4(const unsigned char *m, unsigned int len, unsigned char out[80]);

static int hexval(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int unhex(const char *s, unsigned char *out, int max) {
    int n = 0;
    if (!s || strcmp(s, "-") == 0) {
        return 0;
    }
    while (s[0] && s[1]) {
        int hi = hexval((unsigned char)s[0]);
        int lo = hexval((unsigned char)s[1]);
        if (hi < 0 || lo < 0 || n >= max) {
            return -1;
        }
        out[n++] = (unsigned char)((hi << 4) | lo);
        s += 2;
    }
    return n;
}

int main(int argc, char **argv) {
    int want = argc > 1 ? atoi(argv[1]) : 4;
    char line[1024];
    unsigned char pw[4][64];
    unsigned int lens[4];
    unsigned char ssid[64];
    unsigned char out[128];
    int i;

    if (argc > 1 && strcmp(argv[1], "sha1") == 0) {
        unsigned char buf[64];
        unsigned char d[20];
        int n;
        while (fgets(line, sizeof line, stdin)) {
            line[strcspn(line, "\r\n")] = 0;
            n = unhex(line, buf, 64);
            if (n < 0) { printf("bad\n"); continue; }
            test_sha1(buf, (unsigned int)n, d);
            for (i = 0; i < 20; i++) printf("%02x", d[i]);
            printf("\n");
        }
        return 0;
    }
    if (argc > 1 && strcmp(argv[1], "sha14") == 0) {
        unsigned char buf[256];
        unsigned char d[80];
        int n;
        while (fgets(line, sizeof line, stdin)) {
            line[strcspn(line, "\r\n")] = 0;
            n = unhex(line, buf, 256);
            if (n < 0 || n != 256) { printf("bad\n"); continue; }
            test_sha1_4(buf, (unsigned int)(argc > 2 ? atoi(argv[2]) : 20), d);
            for (i = 0; i < 80; i++) printf("%02x", d[i]);
            printf("\n");
        }
        return 0;
    }
    if (argc > 1 && strcmp(argv[1], "hmac") == 0) {
        unsigned char key[64];
        unsigned char msg[64];
        unsigned char d[20];
        int nk, nm;
        while (fgets(line, sizeof line, stdin)) {
            char *sp;
            line[strcspn(line, "\r\n")] = 0;
            sp = strchr(line, ' ');
            if (!sp) { printf("bad\n"); continue; }
            *sp = 0;
            nk = unhex(line, key, 64);
            nm = unhex(sp + 1, msg, 64);
            if (nk < 0 || nm < 0) { printf("bad\n"); continue; }
            test_hmac(key, (unsigned int)nk, msg, (unsigned int)nm, d);
            for (i = 0; i < 20; i++) printf("%02x", d[i]);
            printf("\n");
        }
        return 0;
    }
    while (fgets(line, sizeof line, stdin)) {
        char *tok[5];
        int n = 0;
        char *p = line;
        while (n < 5 && *p) {
            while (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r') p++;
            if (!*p) break;
            tok[n++] = p;
            while (*p && *p != ' ' && *p != '\t' && *p != '\n' && *p != '\r') p++;
            if (*p) *p++ = 0;
        }
        if (n < 5) {
            printf("bad\n");
            continue;
        }
        for (i = 0; i < 4; i++) {
            int len = unhex(tok[i], pw[i], 64);
            if (len < 0) {
                printf("bad\n");
                goto next;
            }
            lens[i] = (unsigned int)len;
        }
        {
            int len = unhex(tok[4], ssid, 32);
            if (len < 0) {
                printf("bad\n");
                goto next;
            }
            ssid[len] = 0;
            if (wpa_pmk_batch(pw[0], lens, (unsigned int)want, ssid, (unsigned int)len, out) != 0) {
                printf("err\n");
                goto next;
            }
            for (i = 0; i < want; i++) {
                int k;
                for (k = 0; k < 32; k++) {
                    printf("%02x", out[32 * i + k]);
                }
                printf(i + 1 == want ? "\n" : " ");
            }
        }
next:
        ;
    }
    return 0;
}
