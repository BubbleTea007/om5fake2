/* SUPEROM5 feature: Wi-Fi 5 GHz / 802.11ac VHT80 unlock (E148 v1.1 on E144). */
#include "superom5.h"

#define WIFI_CCODE_LIT    0x615352c4u   /* "XZ\0\0" copied by 0x6142b6d4 to 0xa277bae5 */
#define WIFI_CCODE_STOCK  0x00005a58u
#define WIFI_CH_SITE      0x6142b606u   /* movhu d3, (0xa277bb94) */
#define WIFI_MODE_ADDR    0xa277bac8u   /* uncached wifi mode struct field (AP modes: 2, 5) */

static volatile u32 cfg_wifi_channel = 36u;

void superom5_wifi_ch_tramp(void);      /* feat_wifi.s */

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

/* Called from superom5_wifi_ch_tramp in the firmware Wi-Fi manager task (CPU 0).
 * Short, no card access, no sleep, no logging. */
u32 superom5_wifi_select_ch(u32 stock_ch)
{
    u32 ch = cfg_wifi_channel;
    u32 mode = *(const volatile u32 *)WIFI_MODE_ADDR;

    if (ch != 0u && (mode == 2u || mode == 5u || (stock_ch & 0xffffu) == 0u))
        return ch;
    return stock_ch;
}

void feat_wifi_parse(const omk_api *a, omk_mod *m, struct superom5_cfg *cfg)
{
    const char *cc_str;
    u8 c0, c1;
    int ch_in;

    cfg->wifi_5g = superom5_cfg_bool(a, m, "wifi_5ghz", 1);

    cc_str = a->cfg_str(m, "wifi_country", "JP");
    if (cc_str && cc_str[0] != '\0' && cc_str[1] != '\0' && cc_str[2] == '\0') {
        c0 = upper_ascii((u8)cc_str[0]);
        c1 = upper_ascii((u8)cc_str[1]);
        if (!is_upper_alpha(c0) || !is_upper_alpha(c1)) {
            a->log(m, OMK_LOG_WARN, "invalid wifi_country '%s', using JP", cc_str);
            c0 = 'J';
            c1 = 'P';
        }
    } else {
        a->log(m, OMK_LOG_WARN, "invalid wifi_country '%s', using JP", cc_str ? cc_str : "");
        c0 = 'J';
        c1 = 'P';
    }
    cfg->wifi_c0 = c0;
    cfg->wifi_c1 = c1;

    ch_in = a->cfg_int(m, "wifi_channel", 36);
    if (!valid_channel(ch_in)) {
        a->log(m, OMK_LOG_WARN, "invalid wifi_channel %d, using 36", ch_in);
        ch_in = 36;
    }
    cfg->wifi_channel = (u32)ch_in;
    cfg_wifi_channel = cfg->wifi_channel;
}

int feat_wifi_need_hooks(const struct superom5_cfg *cfg)
{
    return cfg->wifi_5g != 0;
}

int feat_wifi_install(const omk_api *a, omk_mod *m, const omk_ext_api *t,
                      int claim, const struct superom5_cfg *cfg)
{
    static const u8 ch_stock[6] = {0xfc, 0x8f, 0x94, 0xbb, 0x77, 0xa2};
    u32 cc_word;
    int rc;

    if (!cfg->wifi_5g)
        return 0;

    cc_word = (u32)cfg->wifi_c0 | ((u32)cfg->wifi_c1 << 8);
    rc = t->hook_word(claim, WIFI_CCODE_LIT, WIFI_CCODE_STOCK, cc_word);
    if (rc) {
        a->log(m, OMK_LOG_ERROR, "hook_word wifi ccode failed: %d", rc);
        return rc;
    }

    if (cfg->wifi_channel != 0u) {
        rc = t->hook_jump(claim, WIFI_CH_SITE, ch_stock, sizeof(ch_stock),
                          superom5_wifi_ch_tramp);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_jump wifi channel failed: %d", rc);
            return rc;
        }
    }

    return 0;
}
