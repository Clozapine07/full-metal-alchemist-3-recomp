/* CFC.DIG decoder + Shift-JIS scanner.
 * Build: gcc -O2 -o cfc_dump.exe tools/cfc_dump.c
 * Usage: cfc_dump <CFC.DIG> [--tsv out.tsv] [--dump-dir dir] [--only-text]
 *                  [--entry N] [--min-len 4] [--list] [--dump-entry N]
 * Decodes the 9-bit-token LZ variant used by FUN_00131180 (EE 0x131180) and
 * scans each unpacked resource for Shift-JIS runs. Read-only on the archive.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <windows.h>

#define TOC_OFFSET 0x10
#define TOC_COUNT  1787
#define DATA_OFFSET 0x7000
#define CHUNK 0x9000

typedef struct { uint32_t sector, stored, flags, unpacked; } Entry;
typedef struct { int strong, weak; long chars; } Stat;

static uint32_t rd32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static size_t decompress(const uint8_t *blob, size_t blob_len, uint8_t *out, size_t out_size) {
    static uint8_t  counts[256];
    static uint32_t table[256][32];
    memset(counts, 0, sizeof(counts));
    memset(table, 0, sizeof(table));
    uint8_t prev = 0;
    size_t outlen = 0;
    for (size_t base = 0; base < blob_len && outlen < out_size; base += CHUNK) {
        size_t n = blob_len - base;
        if (n > CHUNK) n = CHUNK;
        const uint8_t *chunk = blob + base;
        unsigned bitpos = 0;
        size_t pos = 0;
        while (outlen < out_size && pos < n) {
            uint32_t word = chunk[pos] | ((pos + 1 < n ? chunk[pos + 1] : 0u) << 8);
            uint32_t tok = (word >> bitpos) & 0x1FFu;
            bitpos++;
            size_t next;
            if (bitpos > 7) { next = pos + 2; bitpos = 0; } else next = pos + 1;
            size_t start = outlen;
            if (tok & 0x100) {
                out[outlen++] = (uint8_t)(tok & 0xFF);
            } else {
                unsigned len = (tok & 7u) + 1u;
                uint32_t ref = table[prev][(tok >> 3) & 0x1Fu];
                for (unsigned k = 0; k < len && outlen < out_size; k++) {
                    out[outlen] = (ref + k < outlen) ? out[ref + k] : 0;
                    outlen++;
                }
            }
            unsigned slot = counts[prev] & 0x1Fu;
            table[prev][slot] = (uint32_t)start;
            counts[prev] = (uint8_t)((slot + 1) & 0x1Fu);
            prev = out[outlen - 1];
            pos = next;
        }
    }
    return outlen;
}

static void to_utf8(const uint8_t *sjis, int len, char *dst, int dstsz) {
    wchar_t wbuf[8192];
    char tmp[16384];
    int wn = MultiByteToWideChar(932, 0, (const char *)sjis, len, wbuf, 8191);
    if (wn <= 0) wn = 0;
    int tn = WideCharToMultiByte(CP_UTF8, 0, wbuf, wn, tmp, sizeof(tmp) - 1, NULL, NULL);
    if (tn < 0) tn = 0;
    for (int i = 0; i < tn && dstsz > 2; i++) {
        unsigned char c = (unsigned char)tmp[i];
        if (c == '\t') { *dst++ = ' '; dstsz--; }
        else if (c == '\n' || c == '\r') { *dst++ = ' '; dstsz--; }
        else { *dst++ = (char)c; dstsz--; }
    }
    *dst = 0;
}

static int kind_of(uint16_t c);
static int is_pair(uint8_t a, uint8_t b) {
    int lead = (a >= 0x81 && a <= 0x9F) || (a >= 0xE0 && a <= 0xFC);
    int trail = (b >= 0x40 && b <= 0x7E) || (b >= 0x80 && b <= 0xFC);
    return lead && trail;
}
static int is_swap_pair(uint8_t a, uint8_t b) {
    return is_pair(b, a);
}
/* byte-swapped SJIS: file bytes are (trail, lead) = LE u16 of SJIS code */
static int scan_swapped(const uint8_t *buf, size_t len, int entry, FILE *tsv) {
    int strong = 0;
    size_t i = 0;
    while (i + 1 < len) {
        if (!is_swap_pair(buf[i], buf[i + 1])) { i++; continue; }
        size_t start = i;
        int hira = 0, kata = 0, punct = 0, k1 = 0, k2 = 0, other = 0, n = 0;
        while (i + 1 < len && is_swap_pair(buf[i], buf[i + 1])) {
            uint16_t c = (uint16_t)((buf[i + 1] << 8) | buf[i]);
            switch (kind_of(c)) {
                case 1: hira++; break; case 2: kata++; break; case 3: punct++; break;
                case 5: k1++; break; case 6: k2++; break;
                default: other++; break;
            }
            n++; i += 2;
        }
        if (n < 4) continue;
        if (other > (n / 6 > 1 ? n / 6 : 1)) continue;
        if (hira + kata + punct < 2) continue;
        if (hira + kata < 1) continue;
        /* require at least 2 consecutive kana-ish or enough kana ratio to skip
           repeated filler patterns */
        int kana = hira + kata;
        if (kana * 2 < n) continue;
        strong++;
        if (tsv) {
            /* swap pairs into temp buffer for decoding */
            uint8_t tmp[8192];
            int m = 0;
            for (size_t k = start; k + 1 < i && m + 2 < (int)sizeof(tmp); k += 2) {
                tmp[m++] = buf[k + 1]; tmp[m++] = buf[k];
            }
            char txt[12000];
            to_utf8(tmp, m, txt, sizeof(txt));
            fprintf(tsv, "%d\t%zu\tX\t%d\t%s\n", entry, start, n, txt);
        }
    }
    return strong;
}
static int kind_of(uint16_t c) {
    if (c >= 0x829F && c <= 0x82F1) return 1;
    if (c >= 0x8340 && c <= 0x8396) return 2;
    if (c >= 0x8140 && c <= 0x81AC) return 3;
    if (c >= 0x824F && c <= 0x82B8) return 4;
    if (c >= 0x889F && c <= 0x9872) return 5;
    if (c >= 0x989F && c <= 0xEAA4) return 6;
    return 0;
}

static Stat scan_buffer(const uint8_t *buf, size_t len, int entry, FILE *tsv, int min_len) {
    Stat st = {0, 0, 0};
    size_t i = 0;
    while (i + 1 < len) {
        if (!is_pair(buf[i], buf[i + 1])) { i++; continue; }
        size_t start = i;
        int hira = 0, kata = 0, punct = 0, fwa = 0, k1 = 0, k2 = 0, other = 0, n = 0;
        while (i + 1 < len && is_pair(buf[i], buf[i + 1])) {
            uint16_t c = (uint16_t)((buf[i] << 8) | buf[i + 1]);
            switch (kind_of(c)) {
                case 1: hira++; break; case 2: kata++; break; case 3: punct++; break;
                case 4: fwa++; break; case 5: k1++; break; case 6: k2++; break;
                default: other++; break;
            }
            n++; i += 2;
        }
        if (n < min_len) continue;
        if (other > (n / 6 > 1 ? n / 6 : 1)) continue;
        int signal = hira + kata + punct;
        int kind;
        if (signal >= 1) kind = 1;
        else {
            if (n < (min_len > 6 ? min_len : 6)) continue;
            if (k1 + k2 == 0) continue;
            kind = 2;
        }
        st.chars += n;
        if (kind == 1) st.strong++; else st.weak++;
        if (tsv) {
            char txt[12000];
            to_utf8(buf + start, (int)(i - start), txt, sizeof(txt));
            fprintf(tsv, "%d\t%zu\t%s\t%d\t%s\n", entry, start, kind == 1 ? "S" : "W", n, txt);
        }
    }
    return st;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: cfc_dump CFC.DIG [--tsv f] [--dump-dir d] [--only-text] [--entry N] [--dump-entry N]\n"); return 2; }
    const char *path = argv[1];
    const char *tsv_path = NULL, *dump_dir = NULL;
    int min_len = 4, only_text = 0, list_only = 0, one_entry = -1, dump_entry = -1, quiet = 0;
    for (int a = 2; a < argc; a++) {
        if (!strcmp(argv[a], "--tsv") && a + 1 < argc) tsv_path = argv[++a];
        else if (!strcmp(argv[a], "--dump-dir") && a + 1 < argc) dump_dir = argv[++a];
        else if (!strcmp(argv[a], "--min-len") && a + 1 < argc) min_len = atoi(argv[++a]);
        else if (!strcmp(argv[a], "--only-text")) only_text = 1;
        else if (!strcmp(argv[a], "--list")) list_only = 1;
        else if (!strcmp(argv[a], "--quiet")) quiet = 1;
        else if (!strcmp(argv[a], "--entry") && a + 1 < argc) one_entry = atoi(argv[++a]);
        else if (!strcmp(argv[a], "--dump-entry") && a + 1 < argc) dump_entry = atoi(argv[++a]);
    }
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return 1; }
    fseek(f, 0, SEEK_END); long fsize = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *file = malloc(fsize);
    if (fread(file, 1, fsize, f) != (size_t)fsize) { fprintf(stderr, "read fail\n"); return 1; }
    fclose(f);

    if (dump_dir) CreateDirectoryA(dump_dir, NULL);
    FILE *tsv = tsv_path ? fopen(tsv_path, "wb") : NULL;
    if (tsv) fprintf(tsv, "entry\toffset\tkind\tchars\ttext\n");

    uint8_t *out = NULL;
    size_t out_cap = 0;
    int text_entries = 0, strong_total = 0, weak_total = 0;
    long chars_total = 0;
    if (!quiet && !list_only) printf("entry  sector   stored   unpack  comp  hdr16                 strong  weak   chars\n");
    for (int e = 0; e < TOC_COUNT; e++) {
        const uint8_t *rec = file + TOC_OFFSET + e * 16;
        Entry ent = { rd32(rec), rd32(rec + 4), rd32(rec + 8), rd32(rec + 12) };
        if (ent.sector == 0 && ent.stored == 0) break;
        if (one_entry >= 0 && e != one_entry) continue;
        size_t off = (size_t)ent.sector * 2048u;
        if (off + ent.stored > (size_t)fsize) { if (!quiet) printf("entry %d out of range\n", e); continue; }
        int comp = (ent.flags >> 16) != 0;
        size_t need = ent.unpacked > 0 ? ent.unpacked : (size_t)ent.stored * 32 + 65536;
        if (need > out_cap) { out = realloc(out, need + 64); out_cap = need + 64; }
        size_t got;
        if (comp) got = decompress(file + off, ent.stored, out, ent.unpacked);
        else { got = ent.unpacked; if (got > ent.stored) got = ent.stored; memcpy(out, file + off, got); }

        if (e == dump_entry) {
            char p[1024];
            snprintf(p, sizeof(p), "%s\\cfc_%04d.bin", dump_dir ? dump_dir : ".", e);
            FILE *df = fopen(p, "wb"); if (df) { fwrite(out, 1, got, df); fclose(df); }
            printf("dumped entry %d -> %s (%zu bytes, saved=%u stored=%u flags=%08x)\n", e, p, got, ent.unpacked, ent.stored, ent.flags);
        }
        if (list_only) {
            char hx[33];
            for (int k = 0; k < 16 && k < (int)got; k++) sprintf(hx + k * 2, "%02x", out[k]);
            hx[32] = 0;
            printf("%5d  %7u  %8u  %7u  %c     %s\n", e, ent.sector, ent.stored, ent.unpacked, comp ? 'Y' : 'N', hx);
            continue;
        }
        Stat st = scan_buffer(out, got, e, tsv, min_len);
        int sw = scan_swapped(out, got, e, tsv);
        if (one_entry < 0 && (st.strong + st.weak > 0 || sw > 0)) {
            if (sw > 0) { text_entries++; strong_total += sw; chars_total += sw * 10; }
            if (!quiet) {
                char hx[33];
                for (int k = 0; k < 16 && k < (int)got; k++) sprintf(hx + k * 2, "%02x", out[k]);
                hx[32] = 0;
                printf("%5d  %7u  %8u  %7u  %c     %-20s  %6d  %4d  %6ld  sw=%d\n",
                       e, ent.sector, ent.stored, ent.unpacked, comp ? 'Y' : 'N', hx,
                       st.strong, st.weak, st.chars, sw);
            }
        }
        if (dump_dir && (!only_text || st.strong > 0 || (one_entry >= 0 && e == one_entry))) {
            char p[1024];
            snprintf(p, sizeof(p), "%s\\cfc_%04d.bin", dump_dir, e);
            FILE *df = fopen(p, "wb"); if (df) { fwrite(out, 1, got, df); fclose(df); }
        }
        if (one_entry >= 0) {
            printf("entry %d: got=%zu unpacked=%u stored=%u flags=%08x strong=%d weak=%d chars=%ld\n",
                   e, got, ent.unpacked, ent.stored, ent.flags, st.strong, st.weak, st.chars);
            break;
        }
    }
    if (tsv) fclose(tsv);
    if (one_entry < 0 && !list_only) {
        printf("\nTOTAL: %d entries with SJIS text, strong=%d weak=%d chars=%ld\n",
               text_entries, strong_total, weak_total, chars_total);
    }
    return 0;
}
