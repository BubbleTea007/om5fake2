/* WIFI5G: RAM-only Wi-Fi 5 GHz / 802.11ac VHT80 unlock for om5fake2 (E148 v1.1 on E144).
 *
 * Overrides two values in MN10300 memory through OMKit's hook broker (zero Flash changes):
 *   1. ccode literal at 0x615352c4 ("XZ\0\0") -> configured 2-letter country code (default "JP")
 *   2. AP channel store at 0x6142b606 -> configured channel (default 36, non-DFS VHT80)
 *
 * Setting channel >= 35 causes stock firmware at 0x6142a87c to raise the 5 GHz band flag
 * (0xa277bb99 = 1) and causes stock isc_olnet (channel != 0) to skip /usr/bin/wl_test ch_sel
 * entirely and generate an 802.11ac VHT80 (seg0=42) hostapd configuration natively.
 *
 * Settings in OMKIT.INI:
 *   [extensions]
 *   WIFI5G = on
 *
 *   [WIFI5G]
 *   ccode = JP       ; 2-letter ISO country code (default JP)
 *   channel = 36     ; 0 (stock auto), 1..13 (2.4 GHz), or 36/40/44/48 (5 GHz VHT80)
 */
#include "omk_ext.h"

#define WIFI_CCODE_LIT    0x615352c4u   /* "XZ\0\0" copied by 0x6142b6d4 to 0xa277bae5 */
#define WIFI_CCODE_STOCK  0x00005a58u
#define WIFI_CH_SITE      0x6142b606u   /* movhu d3, (0xa277bb94) */
#define WIFI_MODE_ADDR    0xa277bac8u   /* uncached wifi mode struct field (AP modes: 2, 5) */

static volatile u32 cfg_channel = 36u;

void wifi5g_ch_tramp(void);             /* wifi5g.s */

static u8 upper_ascii(u8 c)
{
    if (c >= 'a' && c <= 'z')
        return (u8)(c - ('a' - 'A'));
    return c;
}

static int is_upper_alpha(u8 c)
{
    return c >= 'A' && c <= 'Z';
}

static int valid_channel(int ch)
{
    if (ch == 0)
        return 1;
    if (ch >= 1 && ch <= 13)
        return 1;
    if (ch == 36 || ch == 40 || ch == 44 || ch == 48)
        return 1;
    return 0;
}

/* Called from wifi5g_ch_tramp in the firmware Wi-Fi manager task (CPU 0).
 * Short, no card access, no sleep, no logging. */
u32 wifi5g_select_ch(u32 stock_ch)
{
    u32 ch = cfg_channel;
    u32 mode = *(const volatile u32 *)WIFI_MODE_ADDR;

    if (ch != 0u && (mode == 2u || mode == 5u || (stock_ch & 0xffffu) == 0u))
        return ch;
    return stock_ch;
}

int ext_init(const omk_api *a, omk_mod *m, const omk_ext_api *t)
{
    static const u8 ch_stock[6] = {0xfc, 0x8f, 0x94, 0xbb, 0x77, 0xa2};
    const char *cc_str;
    u8 c0, c1;
    u32 cc_word;
    int ch_in;
    int claim;
    int rc;

    if (!a || !t || a->version < OMK_API_VERSION || a->size < sizeof(*a) ||
        t->version < 1 || t->size < sizeof(*t))
        return -1;
    OMK_MODULE_KIND(a, m);

    /* Parse [WIFI5G] ccode (default "JP") */
    cc_str = a->cfg_str(m, "ccode", "JP");
    if (cc_str && cc_str[0] != '\0' && cc_str[1] != '\0' && cc_str[2] == '\0') {
        c0 = upper_ascii((u8)cc_str[0]);
        c1 = upper_ascii((u8)cc_str[1]);
        if (!is_upper_alpha(c0) || !is_upper_alpha(c1)) {
            a->log(m, OMK_LOG_WARN, "invalid ccode '%s', using JP", cc_str);
            c0 = 'J';
            c1 = 'P';
        }
    } else {
        a->log(m, OMK_LOG_WARN, "invalid ccode '%s', using JP", cc_str ? cc_str : "");
        c0 = 'J';
        c1 = 'P';
    }
    cc_word = (u32)c0 | ((u32)c1 << 8);

    /* Parse [WIFI5G] channel (default 36) */
    ch_in = a->cfg_int(m, "channel", 36);
    if (!valid_channel(ch_in)) {
        a->log(m, OMK_LOG_WARN, "invalid channel %d, using 36", ch_in);
        ch_in = 36;
    }
    cfg_channel = (u32)ch_in;

    claim = t->hook_begin(m);
    if (claim < 0) {
        a->log(m, OMK_LOG_ERROR, "hook_begin failed: %d", claim);
        return -2;
    }

    rc = t->hook_word(claim, WIFI_CCODE_LIT, WIFI_CCODE_STOCK, cc_word);
    if (rc) {
        a->log(m, OMK_LOG_ERROR, "hook_word ccode failed: %d", rc);
        t->hook_release(claim);
        return -3;
    }

    if (cfg_channel != 0u) {
        rc = t->hook_jump(claim, WIFI_CH_SITE, ch_stock, sizeof(ch_stock), wifi5g_ch_tramp);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_jump channel failed: %d", rc);
            t->hook_release(claim);
            return -4;
        }
    }

    rc = t->hook_commit(claim);
    if (rc) {
        a->log(m, OMK_LOG_ERROR, "hook_commit failed: %d", rc);
        t->hook_release(claim);
        return -5;
    }

    if (cfg_channel >= 35u)
        a->log(m, OMK_LOG_INFO, "ccode=%c%c channel=%u (5GHz VHT80)", c0, c1, cfg_channel);
    else if (cfg_channel == 0u)
        a->log(m, OMK_LOG_INFO, "ccode=%c%c channel=0 (stock auto)", c0, c1);
    else
        a->log(m, OMK_LOG_INFO, "ccode=%c%c channel=%u (2.4GHz)", c0, c1, cfg_channel);
    return 0;
}
