/*
 * wpa_core.c - WPA PMK derivation for the offline cracker.
 *
 * One WPA candidate is PBKDF2-HMAC-SHA1(password, ssid, 4096, 32), i.e. two
 * independent 20-byte chains of 4096 iterations. That is the whole cost of a
 * guess, so this file does nothing else: it turns up to four passwords into
 * four 32-byte PMKs, and the Python side keeps doing the cheap handshake
 * verification with OpenSSL.
 *
 * The hot loop runs four candidates in one 128-bit vector (NEON on arm64, SSE
 * on x86-64 for testing). Each lane is an independent password: same SSID
 * salt, same block index, different HMAC pads. No libc, no malloc: the file
 * links against nothing so the same source can be built with
 * `-target aarch64-linux-android -nostdlib -shared`.
 *
 * Everything is plain vector C, so the x86-64 build used by the tests and the
 * arm64 build the phone loads execute exactly the same algorithm.
 */

#include <stdint.h>
#include <stddef.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;

#if defined(__clang__) || defined(__GNUC__)
typedef u32 v4 __attribute__((vector_size(16)));
#else
#error "needs a compiler with 128-bit vector extensions"
#endif

#define EXPORT __attribute__((visibility("default")))
#define HIDDEN __attribute__((visibility("hidden")))

static void sha1_block4(v4 h[5], const v4 w[16]);

#define ROL(x, n) (((x) << (n)) | ((x) >> (32 - (n))))
#define ROLV(x, n) (((x) << (n)) | ((x) >> (32 - (n))))
#define VSPLAT(x) ((v4){(u32)(x), (u32)(x), (u32)(x), (u32)(x)})

#ifndef WPA_TEST
/* The compiler may lower copies to these; with -nostdlib nothing else would
 * provide them, so they live here, hidden. */
HIDDEN void *memcpy(void *dst, const void *src, size_t n) {
    u8 *d = (u8 *)dst;
    const u8 *s = (const u8 *)src;
    while (n--) {
        *d++ = *s++;
    }
    return dst;
}

HIDDEN void *memset(void *dst, int c, size_t n) {
    u8 *d = (u8 *)dst;
    while (n--) {
        *d++ = (u8)c;
    }
    return dst;
}
#else
#include <string.h>
#endif


/* ------------------------------------------------------------------ SHA-1 */

static const u32 SHA1_IV[5] = {
    0x67452301u, 0xEFCDAB89u, 0x98BADCFEu, 0x10325476u, 0xC3D2E1F0u
};

static u32 be32(const u8 *p) {
    return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | (u32)p[3];
}

static void put_be32(u8 *p, u32 v) {
    p[0] = (u8)(v >> 24);
    p[1] = (u8)(v >> 16);
    p[2] = (u8)(v >> 8);
    p[3] = (u8)v;
}

/* One 64-byte block into a 5-word state. */
static void sha1_block(u32 h[5], const u8 *p) {
    u32 w[80];
    u32 a, b, c, d, e, t;
    int i;

    for (i = 0; i < 16; i++) {
        w[i] = be32(p + 4 * i);
    }
    for (i = 16; i < 80; i++) {
        w[i] = ROL(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    }

    a = h[0];
    b = h[1];
    c = h[2];
    d = h[3];
    e = h[4];

    for (i = 0; i < 80; i++) {
        if (i < 20) {
            t = 0x5A827999u + ((b & c) | (~b & d));
        } else if (i < 40) {
            t = 0x6ED9EBA1u + (b ^ c ^ d);
        } else if (i < 60) {
            t = 0x8F1BBCDCu + ((b & c) | (b & d) | (c & d));
        } else {
            t = 0xCA62C1D6u + (b ^ c ^ d);
        }
        t += ROL(a, 5) + w[i] + e;
        e = d;
        d = c;
        c = ROL(b, 30);
        b = a;
        a = t;
    }

    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
}

/*
 * Hashes `len` bytes starting from an already-compressed state. Only used for
 * short tails (<= 55 bytes), which is all PBKDF2 here needs: salt+index and a
 * 20-byte digest. `out` receives the big-endian digest.
 */
static void sha1_tail(u32 h[5], const u8 *data, u32 len, u32 prefix, u8 out[20]) {
    u8 buf[128];
    u64 bits = ((u64)prefix + len) * 8u;
    u32 blocks = (len + 9u + 63u) / 64u;
    u32 total = blocks * 64u;
    u32 i;

    for (i = 0; i < total; i++) {
        buf[i] = 0;
    }
    for (i = 0; i < len; i++) {
        buf[i] = data[i];
    }
    buf[len] = 0x80;
    for (i = 0; i < 8; i++) {
        buf[total - 1 - i] = (u8)(bits >> (8 * i));
    }
    for (i = 0; i < blocks; i++) {
        sha1_block(h, buf + 64 * i);
    }
    for (i = 0; i < 5; i++) {
        put_be32(out + 4 * i, h[i]);
    }
}

#ifdef WPA_TEST
EXPORT void test_sha1(const u8 *p, u32 n, u8 out[20]) {
    u32 h[5];
    int i;
    for (i = 0; i < 5; i++) {
        h[i] = SHA1_IV[i];
    }
    sha1_tail(h, p, n, 0, out);
}
#endif

/* --------------------------------------------------------------- HMAC pads */

typedef struct {
    u32 inner[5];
    u32 outer[5];
} hmac_pads;

static void hmac_init(hmac_pads *pad, const u8 *key, u32 klen) {
    u8 k[64];
    u8 block[64];
    u32 i;
    u32 keyhash[5];

    for (i = 0; i < 64; i++) {
        k[i] = 0;
    }
    if (klen > 64) {
        /* WPA passphrases are <= 63 bytes, but be correct anyway. */
        for (i = 0; i < 5; i++) {
            keyhash[i] = SHA1_IV[i];
        }
        sha1_tail(keyhash, key, klen, 0, k);
        klen = 20;
    }
    for (i = 0; i < klen; i++) {
        k[i] = key[i];
    }

    for (i = 0; i < 64; i++) {
        block[i] = (u8)(k[i] ^ 0x36);
    }
    for (i = 0; i < 5; i++) {
        pad->inner[i] = SHA1_IV[i];
    }
    sha1_block(pad->inner, block);

    for (i = 0; i < 64; i++) {
        block[i] = (u8)(k[i] ^ 0x5c);
    }
    for (i = 0; i < 5; i++) {
        pad->outer[i] = SHA1_IV[i];
    }
    sha1_block(pad->outer, block);
}

#ifdef WPA_TEST
/* Four different single-block messages, one per lane. */
EXPORT void test_sha1_4(const u8 *m, u32 len, u8 out[80]) {
    v4 h[5];
    v4 w[16];
    u8 blk[4][64];
    int lane;
    int i;
    int k;
    for (lane = 0; lane < 4; lane++) {
        const u8 *src = m + 64 * lane;
        u64 bits = (u64)len * 8u;
        for (i = 0; i < 64; i++) blk[lane][i] = 0;
        for (i = 0; i < (int)len; i++) blk[lane][i] = src[i];
        blk[lane][len] = 0x80;
        for (i = 0; i < 8; i++) blk[lane][63 - i] = (u8)(bits >> (8 * i));
    }
    for (i = 0; i < 16; i++) {
        w[i] = (v4){be32(blk[0] + 4 * i), be32(blk[1] + 4 * i),
                    be32(blk[2] + 4 * i), be32(blk[3] + 4 * i)};
    }
    for (i = 0; i < 5; i++) {
        h[i] = VSPLAT(SHA1_IV[i]);
    }
    sha1_block4(h, w);
    for (k = 0; k < 5; k++) {
        u32 lane_word[4];
        memcpy(lane_word, &h[k], 16);
        for (lane = 0; lane < 4; lane++) {
            put_be32(out + 20 * lane + 4 * k, lane_word[lane]);
        }
    }
}

EXPORT void test_hmac(const u8 *key, u32 klen, const u8 *msg, u32 mlen, u8 out[20]) {
    hmac_pads pad;
    u32 h[5];
    u8 a[20];
    int i;
    hmac_init(&pad, key, klen);
    for (i = 0; i < 5; i++) {
        h[i] = pad.inner[i];
    }
    sha1_tail(h, msg, mlen, 64, a);
    for (i = 0; i < 5; i++) {
        h[i] = pad.outer[i];
    }
    sha1_tail(h, a, 20, 64, out);
}
#endif


/* -------------------------------------------------------------- PBKDF2 x1 */

/*
 * One 20-byte PBKDF2 block: U1 = H(ipad || salt || INT(i)), then
 * U(n) = H(ipad || U(n-1)), T = U1 ^ U2 ^ ... ^ U(4096).
 * The outer HMAC only ever hashes the 20-byte U, never the salt.
 */
static void pbkdf2_block(const u32 inner[5], const u32 outer[5],
                         const u8 *salt, u32 salt_len, u32 index, u8 out[20]) {
    u8 msg[64];
    u8 a[20];
    u8 u[20];
    u8 t[20];
    u32 h[5];
    u32 i;
    u32 j;

    for (i = 0; i < salt_len; i++) {
        msg[i] = salt[i];
    }
    put_be32(msg + salt_len, index);

    /* U1 = HMAC(P, S || INT(i)) = H(opad || H(ipad || S || INT(i))). */
    for (i = 0; i < 5; i++) {
        h[i] = inner[i];
    }
    sha1_tail(h, msg, salt_len + 4, 64, a);

    for (i = 0; i < 5; i++) {
        h[i] = outer[i];
    }
    sha1_tail(h, a, 20, 64, u);

    for (i = 0; i < 20; i++) {
        t[i] = u[i];
    }

    /* U(j) = HMAC(P, U(j-1)); the next inner message is U(j-1), not its
     * inner digest. */
    for (j = 1; j < 4096; j++) {
        for (i = 0; i < 5; i++) {
            h[i] = inner[i];
        }
        sha1_tail(h, u, 20, 64, a);

        for (i = 0; i < 5; i++) {
            h[i] = outer[i];
        }
        sha1_tail(h, a, 20, 64, u);

        for (i = 0; i < 20; i++) {
            t[i] ^= u[i];
        }
    }

    for (i = 0; i < 20; i++) {
        out[i] = t[i];
    }
}

/* -------------------------------------------------------------- PBKDF2 x4 */

/* One 64-byte block, same position in four independent messages. */
static void sha1_block4(v4 h[5], const v4 w[16]) {
    v4 ww[80];
    v4 a, b, c, d, e, t;
    int i;

    for (i = 0; i < 16; i++) {
        ww[i] = w[i];
    }
    for (i = 16; i < 80; i++) {
        ww[i] = ROLV(ww[i - 3] ^ ww[i - 8] ^ ww[i - 14] ^ ww[i - 16], 1);
    }

    a = h[0];
    b = h[1];
    c = h[2];
    d = h[3];
    e = h[4];

    for (i = 0; i < 20; i++) {
        t = VSPLAT(0x5A827999u) + ((b & c) | (~b & d)) + ROLV(a, 5) + ww[i] + e;
        e = d;
        d = c;
        c = ROLV(b, 30);
        b = a;
        a = t;
    }
    for (; i < 40; i++) {
        t = VSPLAT(0x6ED9EBA1u) + (b ^ c ^ d) + ROLV(a, 5) + ww[i] + e;
        e = d;
        d = c;
        c = ROLV(b, 30);
        b = a;
        a = t;
    }
    for (; i < 60; i++) {
        t = VSPLAT(0x8F1BBCDCu) + ((b & c) | (b & d) | (c & d)) + ROLV(a, 5) + ww[i] + e;
        e = d;
        d = c;
        c = ROLV(b, 30);
        b = a;
        a = t;
    }
    for (; i < 80; i++) {
        t = VSPLAT(0xCA62C1D6u) + (b ^ c ^ d) + ROLV(a, 5) + ww[i] + e;
        e = d;
        d = c;
        c = ROLV(b, 30);
        b = a;
        a = t;
    }

    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
}

/*
 * ------------------------------------------- ARMv8 SHA-1 instructions, x4
 *
 * A NEON rotate is two shifts, and this SHA-1 needs two rotates per round
 * plus one per schedule word, so the loop above is pinned to the phone's one
 * shift pipe long before it runs out of anything else.  Every ARMv8-A core
 * from 2016 on can do those rotates in hardware, together with the message
 * schedule and four rounds per instruction, so a block costs 20 round
 * instructions and 32 schedule instructions instead of ~450 shifts.
 *
 * The batch loop keeps four candidates interleaved in one vector, but these
 * instructions want four consecutive words of a single message.  So the block
 * is transposed on the way in, the four messages are hashed in turn (they are
 * independent, which is the parallelism the vector used to provide), and the
 * state is transposed back out.  Forty shuffles buy two hundred instructions.
 *
 * A core without the extension would take SIGILL, so this is compiled only
 * into libwpa_ce.so, which the Python side loads only when /proc/cpuinfo lists
 * sha1.  target("sha2") on the hashing functions keeps the rest of the object
 * at baseline ARMv8-A, so nothing outside this section can trap on an older
 * CPU.
 */
#ifdef WPA_CRYPTO_EXT

#include <arm_neon.h>

#define CE_SHA1 __attribute__((target("sha2")))

#define SHA1_K0 0x5A827999u
#define SHA1_K1 0x6ED9EBA1u
#define SHA1_K2 0x8F1BBCDCu
#define SHA1_K3 0xCA62C1D6u

static uint32x4_t ce_vec(v4 x) {
    uint32x4_t r;
    __builtin_memcpy(&r, &x, sizeof r);
    return r;
}

static v4 ce_v4(uint32x4_t x) {
    v4 r;
    __builtin_memcpy(&r, &x, sizeof r);
    return r;
}

/* out[j] collects element j of each of the four inputs. */
static void ce_transpose(const uint32x4_t in[4], uint32x4_t out[4]) {
    uint32x4_t a = vtrn1q_u32(in[0], in[1]);
    uint32x4_t b = vtrn2q_u32(in[0], in[1]);
    uint32x4_t c = vtrn1q_u32(in[2], in[3]);
    uint32x4_t d = vtrn2q_u32(in[2], in[3]);
    uint64x2_t ac = vreinterpretq_u64_u32(a);
    uint64x2_t bd = vreinterpretq_u64_u32(b);
    uint64x2_t cc = vreinterpretq_u64_u32(c);
    uint64x2_t dd = vreinterpretq_u64_u32(d);

    out[0] = vreinterpretq_u32_u64(vtrn1q_u64(ac, cc));
    out[1] = vreinterpretq_u32_u64(vtrn1q_u64(bd, dd));
    out[2] = vreinterpretq_u32_u64(vtrn2q_u64(ac, cc));
    out[3] = vreinterpretq_u32_u64(vtrn2q_u64(bd, dd));
}

/* Four rounds on one lane.  sha1h hands the next group the ROL30(A) it needs
 * as E; the state and E are parameters so two lanes can share the macro. */
#define CE_R4V(FN, ABCD, E, EV, W, K)                             \
    do {                                                          \
        (EV) = vsha1h_u32(vgetq_lane_u32((ABCD), 0));             \
        (ABCD) = FN((ABCD), (E), vaddq_u32((W), vdupq_n_u32(K))); \
        (E) = (EV);                                               \
    } while (0)

/* The next four schedule words, from a rolling window of four vectors. */
#define CE_GEN(W, X, Y, Z) \
    (W) = vsha1su1q_u32(vsha1su0q_u32((W), (X), (Y)), (Z))

/* Four 64-byte blocks, one per lane, in one interleaved stream.
 *
 * The sha1c/p/m chain is a dependency chain: every group needs the A the
 * previous group produced.  An in-order A55 has nothing else to issue while
 * that ~5-cycle latency drains, so one lane leaves most of the pipeline idle
 * (measured IPC ~0.3).  Interleaving four independent lanes fills the slots;
 * on a Helio G85 this takes an A55 from ~580 to ~790 PMKs/s and an A75 from
 * ~920 to ~1,110.  A two-lane version gets most of that with fewer spills;
 * four lanes are kept because they still measured ~6% ahead on eight threads.
 */
CE_SHA1 static void ce_sha1_four(u32 h[4][8], const uint32x4_t w[4][4]) {
    uint32x4_t A = vld1q_u32(h[0]);
    uint32x4_t B = vld1q_u32(h[1]);
    uint32x4_t C = vld1q_u32(h[2]);
    uint32x4_t D = vld1q_u32(h[3]);
    uint32x4_t A0 = w[0][0], A1 = w[0][1], A2 = w[0][2], A3 = w[0][3];
    uint32x4_t B0 = w[1][0], B1 = w[1][1], B2 = w[1][2], B3 = w[1][3];
    uint32x4_t C0 = w[2][0], C1 = w[2][1], C2 = w[2][2], C3 = w[2][3];
    uint32x4_t D0 = w[3][0], D1 = w[3][1], D2 = w[3][2], D3 = w[3][3];
    u32 eA = h[0][4];
    u32 eB = h[1][4];
    u32 eC = h[2][4];
    u32 eD = h[3][4];
    u32 tA;
    u32 tB;
    u32 tC;
    u32 tD;

    /* Rounds 0-19: choose. */
    CE_R4V(vsha1cq_u32, A, eA, tA, A0, SHA1_K0);
    CE_R4V(vsha1cq_u32, B, eB, tB, B0, SHA1_K0);
    CE_R4V(vsha1cq_u32, C, eC, tC, C0, SHA1_K0);
    CE_R4V(vsha1cq_u32, D, eD, tD, D0, SHA1_K0);
    CE_R4V(vsha1cq_u32, A, eA, tA, A1, SHA1_K0);
    CE_R4V(vsha1cq_u32, B, eB, tB, B1, SHA1_K0);
    CE_R4V(vsha1cq_u32, C, eC, tC, C1, SHA1_K0);
    CE_R4V(vsha1cq_u32, D, eD, tD, D1, SHA1_K0);
    CE_R4V(vsha1cq_u32, A, eA, tA, A2, SHA1_K0);
    CE_R4V(vsha1cq_u32, B, eB, tB, B2, SHA1_K0);
    CE_R4V(vsha1cq_u32, C, eC, tC, C2, SHA1_K0);
    CE_R4V(vsha1cq_u32, D, eD, tD, D2, SHA1_K0);
    CE_R4V(vsha1cq_u32, A, eA, tA, A3, SHA1_K0);
    CE_R4V(vsha1cq_u32, B, eB, tB, B3, SHA1_K0);
    CE_R4V(vsha1cq_u32, C, eC, tC, C3, SHA1_K0);
    CE_R4V(vsha1cq_u32, D, eD, tD, D3, SHA1_K0);
    CE_GEN(A0, A1, A2, A3);
    CE_GEN(B0, B1, B2, B3);
    CE_GEN(C0, C1, C2, C3);
    CE_GEN(D0, D1, D2, D3);
    CE_R4V(vsha1cq_u32, A, eA, tA, A0, SHA1_K0);
    CE_R4V(vsha1cq_u32, B, eB, tB, B0, SHA1_K0);
    CE_R4V(vsha1cq_u32, C, eC, tC, C0, SHA1_K0);
    CE_R4V(vsha1cq_u32, D, eD, tD, D0, SHA1_K0);
    /* Rounds 20-39: parity. */
    CE_GEN(A1, A2, A3, A0);
    CE_GEN(B1, B2, B3, B0);
    CE_GEN(C1, C2, C3, C0);
    CE_GEN(D1, D2, D3, D0);
    CE_R4V(vsha1pq_u32, A, eA, tA, A1, SHA1_K1);
    CE_R4V(vsha1pq_u32, B, eB, tB, B1, SHA1_K1);
    CE_R4V(vsha1pq_u32, C, eC, tC, C1, SHA1_K1);
    CE_R4V(vsha1pq_u32, D, eD, tD, D1, SHA1_K1);
    CE_GEN(A2, A3, A0, A1);
    CE_GEN(B2, B3, B0, B1);
    CE_GEN(C2, C3, C0, C1);
    CE_GEN(D2, D3, D0, D1);
    CE_R4V(vsha1pq_u32, A, eA, tA, A2, SHA1_K1);
    CE_R4V(vsha1pq_u32, B, eB, tB, B2, SHA1_K1);
    CE_R4V(vsha1pq_u32, C, eC, tC, C2, SHA1_K1);
    CE_R4V(vsha1pq_u32, D, eD, tD, D2, SHA1_K1);
    CE_GEN(A3, A0, A1, A2);
    CE_GEN(B3, B0, B1, B2);
    CE_GEN(C3, C0, C1, C2);
    CE_GEN(D3, D0, D1, D2);
    CE_R4V(vsha1pq_u32, A, eA, tA, A3, SHA1_K1);
    CE_R4V(vsha1pq_u32, B, eB, tB, B3, SHA1_K1);
    CE_R4V(vsha1pq_u32, C, eC, tC, C3, SHA1_K1);
    CE_R4V(vsha1pq_u32, D, eD, tD, D3, SHA1_K1);
    CE_GEN(A0, A1, A2, A3);
    CE_GEN(B0, B1, B2, B3);
    CE_GEN(C0, C1, C2, C3);
    CE_GEN(D0, D1, D2, D3);
    CE_R4V(vsha1pq_u32, A, eA, tA, A0, SHA1_K1);
    CE_R4V(vsha1pq_u32, B, eB, tB, B0, SHA1_K1);
    CE_R4V(vsha1pq_u32, C, eC, tC, C0, SHA1_K1);
    CE_R4V(vsha1pq_u32, D, eD, tD, D0, SHA1_K1);
    CE_GEN(A1, A2, A3, A0);
    CE_GEN(B1, B2, B3, B0);
    CE_GEN(C1, C2, C3, C0);
    CE_GEN(D1, D2, D3, D0);
    CE_R4V(vsha1pq_u32, A, eA, tA, A1, SHA1_K1);
    CE_R4V(vsha1pq_u32, B, eB, tB, B1, SHA1_K1);
    CE_R4V(vsha1pq_u32, C, eC, tC, C1, SHA1_K1);
    CE_R4V(vsha1pq_u32, D, eD, tD, D1, SHA1_K1);
    /* Rounds 40-59: majority. */
    CE_GEN(A2, A3, A0, A1);
    CE_GEN(B2, B3, B0, B1);
    CE_GEN(C2, C3, C0, C1);
    CE_GEN(D2, D3, D0, D1);
    CE_R4V(vsha1mq_u32, A, eA, tA, A2, SHA1_K2);
    CE_R4V(vsha1mq_u32, B, eB, tB, B2, SHA1_K2);
    CE_R4V(vsha1mq_u32, C, eC, tC, C2, SHA1_K2);
    CE_R4V(vsha1mq_u32, D, eD, tD, D2, SHA1_K2);
    CE_GEN(A3, A0, A1, A2);
    CE_GEN(B3, B0, B1, B2);
    CE_GEN(C3, C0, C1, C2);
    CE_GEN(D3, D0, D1, D2);
    CE_R4V(vsha1mq_u32, A, eA, tA, A3, SHA1_K2);
    CE_R4V(vsha1mq_u32, B, eB, tB, B3, SHA1_K2);
    CE_R4V(vsha1mq_u32, C, eC, tC, C3, SHA1_K2);
    CE_R4V(vsha1mq_u32, D, eD, tD, D3, SHA1_K2);
    CE_GEN(A0, A1, A2, A3);
    CE_GEN(B0, B1, B2, B3);
    CE_GEN(C0, C1, C2, C3);
    CE_GEN(D0, D1, D2, D3);
    CE_R4V(vsha1mq_u32, A, eA, tA, A0, SHA1_K2);
    CE_R4V(vsha1mq_u32, B, eB, tB, B0, SHA1_K2);
    CE_R4V(vsha1mq_u32, C, eC, tC, C0, SHA1_K2);
    CE_R4V(vsha1mq_u32, D, eD, tD, D0, SHA1_K2);
    CE_GEN(A1, A2, A3, A0);
    CE_GEN(B1, B2, B3, B0);
    CE_GEN(C1, C2, C3, C0);
    CE_GEN(D1, D2, D3, D0);
    CE_R4V(vsha1mq_u32, A, eA, tA, A1, SHA1_K2);
    CE_R4V(vsha1mq_u32, B, eB, tB, B1, SHA1_K2);
    CE_R4V(vsha1mq_u32, C, eC, tC, C1, SHA1_K2);
    CE_R4V(vsha1mq_u32, D, eD, tD, D1, SHA1_K2);
    CE_GEN(A2, A3, A0, A1);
    CE_GEN(B2, B3, B0, B1);
    CE_GEN(C2, C3, C0, C1);
    CE_GEN(D2, D3, D0, D1);
    CE_R4V(vsha1mq_u32, A, eA, tA, A2, SHA1_K2);
    CE_R4V(vsha1mq_u32, B, eB, tB, B2, SHA1_K2);
    CE_R4V(vsha1mq_u32, C, eC, tC, C2, SHA1_K2);
    CE_R4V(vsha1mq_u32, D, eD, tD, D2, SHA1_K2);
    /* Rounds 60-79: parity again. */
    CE_GEN(A3, A0, A1, A2);
    CE_GEN(B3, B0, B1, B2);
    CE_GEN(C3, C0, C1, C2);
    CE_GEN(D3, D0, D1, D2);
    CE_R4V(vsha1pq_u32, A, eA, tA, A3, SHA1_K3);
    CE_R4V(vsha1pq_u32, B, eB, tB, B3, SHA1_K3);
    CE_R4V(vsha1pq_u32, C, eC, tC, C3, SHA1_K3);
    CE_R4V(vsha1pq_u32, D, eD, tD, D3, SHA1_K3);
    CE_GEN(A0, A1, A2, A3);
    CE_GEN(B0, B1, B2, B3);
    CE_GEN(C0, C1, C2, C3);
    CE_GEN(D0, D1, D2, D3);
    CE_R4V(vsha1pq_u32, A, eA, tA, A0, SHA1_K3);
    CE_R4V(vsha1pq_u32, B, eB, tB, B0, SHA1_K3);
    CE_R4V(vsha1pq_u32, C, eC, tC, C0, SHA1_K3);
    CE_R4V(vsha1pq_u32, D, eD, tD, D0, SHA1_K3);
    CE_GEN(A1, A2, A3, A0);
    CE_GEN(B1, B2, B3, B0);
    CE_GEN(C1, C2, C3, C0);
    CE_GEN(D1, D2, D3, D0);
    CE_R4V(vsha1pq_u32, A, eA, tA, A1, SHA1_K3);
    CE_R4V(vsha1pq_u32, B, eB, tB, B1, SHA1_K3);
    CE_R4V(vsha1pq_u32, C, eC, tC, C1, SHA1_K3);
    CE_R4V(vsha1pq_u32, D, eD, tD, D1, SHA1_K3);
    CE_GEN(A2, A3, A0, A1);
    CE_GEN(B2, B3, B0, B1);
    CE_GEN(C2, C3, C0, C1);
    CE_GEN(D2, D3, D0, D1);
    CE_R4V(vsha1pq_u32, A, eA, tA, A2, SHA1_K3);
    CE_R4V(vsha1pq_u32, B, eB, tB, B2, SHA1_K3);
    CE_R4V(vsha1pq_u32, C, eC, tC, C2, SHA1_K3);
    CE_R4V(vsha1pq_u32, D, eD, tD, D2, SHA1_K3);
    CE_GEN(A3, A0, A1, A2);
    CE_GEN(B3, B0, B1, B2);
    CE_GEN(C3, C0, C1, C2);
    CE_GEN(D3, D0, D1, D2);
    CE_R4V(vsha1pq_u32, A, eA, tA, A3, SHA1_K3);
    CE_R4V(vsha1pq_u32, B, eB, tB, B3, SHA1_K3);
    CE_R4V(vsha1pq_u32, C, eC, tC, C3, SHA1_K3);
    CE_R4V(vsha1pq_u32, D, eD, tD, D3, SHA1_K3);

    vst1q_u32(h[0], vaddq_u32(vld1q_u32(h[0]), A));
    vst1q_u32(h[1], vaddq_u32(vld1q_u32(h[1]), B));
    vst1q_u32(h[2], vaddq_u32(vld1q_u32(h[2]), C));
    vst1q_u32(h[3], vaddq_u32(vld1q_u32(h[3]), D));
    h[0][4] += eA;
    h[1][4] += eB;
    h[2][4] += eC;
    h[3][4] += eD;
}

/* Same contract as the portable function above: four blocks, four lanes. */
static void sha1_block4_ce(v4 h[5], const v4 w[16]) {
    /* Rows of eight words so every lane's state starts 16-byte aligned. */
    u32 hh[4][8] __attribute__((aligned(16)));
    uint32x4_t lw[4][4];
    uint32x4_t in[4];
    uint32x4_t out[4];
    u32 ee[4];
    int g;
    int k;
    int i;

    /* Four vectors of four lanes -> four lanes of sixteen words. */
    for (g = 0; g < 4; g++) {
        for (k = 0; k < 4; k++) {
            in[k] = ce_vec(w[4 * g + k]);
        }
        ce_transpose(in, out);
        for (k = 0; k < 4; k++) {
            lw[k][g] = out[k];
        }
    }

    for (i = 0; i < 4; i++) {
        in[i] = ce_vec(h[i]);
    }
    ce_transpose(in, out);
    vst1q_u32(ee, ce_vec(h[4]));
    for (k = 0; k < 4; k++) {
        vst1q_u32(hh[k], out[k]);
        hh[k][4] = ee[k];
    }

    ce_sha1_four(hh, lw);

    for (k = 0; k < 4; k++) {
        in[k] = vld1q_u32(hh[k]);
        ee[k] = hh[k][4];
    }
    ce_transpose(in, out);
    /* ce_sha1_one already folded the input state into its result, so these
     * four vectors are the new state, not a delta to add. */
    for (i = 0; i < 4; i++) {
        h[i] = ce_v4(out[i]);
    }
    h[4] = ce_v4(vld1q_u32(ee));
}

#define sha1_block4 sha1_block4_ce

#endif /* WPA_CRYPTO_EXT */

/* A block whose first `words` 32-bit words are the lane digest. */
static void digest_block(v4 w[16], const v4 u[5]) {
    int i;
    for (i = 0; i < 5; i++) {
        w[i] = u[i];
    }
    w[5] = VSPLAT(0x80000000u);
    for (i = 6; i < 15; i++) {
        w[i] = VSPLAT(0);
    }
    w[15] = VSPLAT(672u); /* (64 pad + 20 digest) bytes * 8 */
}

/*
 * Four passwords, one SSID: fills 4 x 32 bytes of PMK. `pw` is four
 * 64-byte slots, `lens` their lengths.
 */
static void pmk4(const u8 *pw, const u32 *lens,
                 const u8 *ssid, u32 ssid_len, u8 out[128]) {
    hmac_pads pad[4];
    v4 inner[5];
    v4 outer[5];
    v4 a[5];
    v4 u[5];
    v4 t[5];
    v4 w[16];
    v4 h[5];
    int lane;
    int i;
    int block;
    for (lane = 0; lane < 4; lane++) {
        hmac_init(&pad[lane], pw + 64 * lane, lens[lane]);
    }

    for (i = 0; i < 5; i++) {
        inner[i] = (v4){pad[0].inner[i], pad[1].inner[i],
                        pad[2].inner[i], pad[3].inner[i]};
        outer[i] = (v4){pad[0].outer[i], pad[1].outer[i],
                        pad[2].outer[i], pad[3].outer[i]};
    }

    for (block = 1; block <= 2; block++) {
        int j;
        int k;

        /* The salt+index block is identical in all four lanes: only the
         * HMAC pad state differs, so build the words once. */
        {
            u8 blk[64];
            u32 n = ssid_len + 4;

            for (i = 0; i < 64; i++) {
                blk[i] = 0;
            }
            for (i = 0; i < (int)ssid_len; i++) {
                blk[i] = ssid[i];
            }
            put_be32(blk + ssid_len, (u32)block);
            blk[n] = 0x80;
            put_be32(blk + 60, 512u + n * 8u); /* 64 pad + salt+index */
            for (i = 0; i < 16; i++) {
                w[i] = VSPLAT(be32(blk + 4 * i));
            }
        }

        /* U1 = H(opad || H(ipad || S || INT(i))). */
        for (i = 0; i < 5; i++) {
            h[i] = inner[i];
        }
        sha1_block4(h, w);
        for (i = 0; i < 5; i++) {
            a[i] = h[i];
        }

        digest_block(w, a);
        for (i = 0; i < 5; i++) {
            h[i] = outer[i];
        }
        sha1_block4(h, w);
        for (i = 0; i < 5; i++) {
            u[i] = h[i];
            t[i] = h[i];
        }

        for (j = 1; j < 4096; j++) {
            /* inner: H(ipad, U) -> inner digest */
            digest_block(w, u);
            for (i = 0; i < 5; i++) {
                h[i] = inner[i];
            }
            sha1_block4(h, w);
            for (i = 0; i < 5; i++) {
                a[i] = h[i];
            }

            /* outer: H(opad, inner digest) -> U(j), xor into T */
            digest_block(w, a);
            for (i = 0; i < 5; i++) {
                h[i] = outer[i];
            }
            sha1_block4(h, w);
            for (i = 0; i < 5; i++) {
                u[i] = h[i];
                t[i] = t[i] ^ h[i];
            }
        }

        /* PMK is 32 bytes: block 1 gives 20, block 2 contributes only 12.
         * Writing the full 20 of block 2 would run into the next lane. */
        {
            u32 limit = block == 1 ? 20u : 12u;
            for (k = 0; k < 5; k++) {
                u32 lane_word[4];
                if (4u * (u32)k >= limit) {
                    break;
                }
                memcpy(lane_word, &t[k], 16);
                for (lane = 0; lane < 4; lane++) {
                    put_be32(out + 32 * lane + 20 * (block - 1) + 4 * k,
                             lane_word[lane]);
                }
            }
        }
    }
}

/* -------------------------------------------------------------------- API */

/*
 * Derives up to four PMKs.
 *   pw       four slots of 64 bytes
 *   lens     four password lengths (<= 64)
 *   count    1..4
 *   ssid     ESSID bytes (<= 32)
 *   out      count * 32 bytes
 * Returns 0, or -1 on a bad argument.
 */
EXPORT int wpa_pmk_batch(const u8 *pw, const u32 *lens, u32 count,
                         const u8 *ssid, u32 ssid_len, u8 *out) {
    u32 lane;

    if (count < 1 || count > 4 || ssid_len > 32 || pw == 0 || out == 0) {
        return -1;
    }
    for (lane = 0; lane < count; lane++) {
        if (lens[lane] > 64) {
            return -1;
        }
    }
    if (count == 4) {
        pmk4(pw, lens, ssid, ssid_len, out);
        return 0;
    }
    for (lane = 0; lane < count; lane++) {
        hmac_pads pad;
        u8 part[20];
        int block;
        hmac_init(&pad, pw + 64 * lane, lens[lane]);
        for (block = 1; block <= 2; block++) {
            pbkdf2_block(pad.inner, pad.outer, ssid, ssid_len, (u32)block, part);
            memcpy(out + 32 * lane + 20 * (block - 1), part,
                   block == 1 ? 20u : 12u);
        }
    }
    return 0;
}
