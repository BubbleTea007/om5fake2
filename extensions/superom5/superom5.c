/* SUPEROM5: Unified configurable RAM-only extension for om5fake2 (E148 v1.1 on E144).
 *
 * Consolidates all RAM-only om5fake2 unlocks under one OMKit extension and one [SUPEROM5]
 * section in OMKIT.INI (zero Flash changes; every feature can be toggled individually):
 *   - Wi-Fi 5 GHz / 802.11ac VHT80: wifi_5ghz, wifi_country, wifi_channel
 *   - Shutter & ProCap:             shutter_mech_fps, procap_all_lenses, procap_pre_frames
 *   - Flash & Focus Stacking:       flash_xsync_320, flash_comp_5ev, focus_stack_all_lenses,
 *                                   flash_fllm3_power (default off; built into base firmware)
 *
 * Note: Focus Stacking 15 shots (id=1495) is intentionally NOT unlocked because E148 compiled
 * 8-slot BSS tables (0x62151fc4/0x62151fcc) right before total_shots (0x62151fdc).
 */
#include "superom5.h"

int superom5_cfg_bool(const omk_api *a, omk_mod *m, const char *key, int def)
{
    return a->cfg_bool(m, key, def) ? 1 : 0;
}

int superom5_cfg_range(const omk_api *a, omk_mod *m, const char *key, int def, int lo, int hi)
{
    int v = a->cfg_int(m, key, def);
    if (v < lo) {
        a->log(m, OMK_LOG_WARN, "%s %d below %d, clamping to %d", key, v, lo, lo);
        return lo;
    }
    if (v > hi) {
        a->log(m, OMK_LOG_WARN, "%s %d exceeds %d, clamping to %d", key, v, hi, hi);
        return hi;
    }
    return v;
}

int ext_init(const omk_api *a, omk_mod *m, const omk_ext_api *t)
{
    struct superom5_cfg cfg;
    int claim;
    int rc;

    if (!a || !t || a->version < OMK_API_VERSION || a->size < sizeof(*a) ||
        t->version < 1 || t->size < sizeof(*t))
        return -1;
    OMK_MODULE_KIND(a, m);

    feat_wifi_parse(a, m, &cfg);
    feat_shutter_parse(a, m, &cfg);
    feat_flash_parse(a, m, &cfg);

    int need_hooks = feat_wifi_need_hooks(&cfg) ||
                     feat_shutter_need_hooks(&cfg) ||
                     feat_flash_need_hooks(&cfg);

    if (!need_hooks) {
        if (cfg.fllm3) {
            feat_flash_apply_fllm3(a, m, &cfg);
            a->log(m, OMK_LOG_INFO, "flash_fllm3_power=1 (no firmware hooks installed)");
        } else {
            a->log(m, OMK_LOG_INFO, "all features at stock values; no hooks installed");
        }
        return 0;
    }

    claim = t->hook_begin(m);
    if (claim < 0) {
        a->log(m, OMK_LOG_ERROR, "hook_begin failed: %d", claim);
        return -2;
    }

    rc = feat_wifi_install(a, m, t, claim, &cfg);
    if (rc)
        goto fail;

    rc = feat_shutter_install(a, m, t, claim, &cfg);
    if (rc)
        goto fail;

    rc = feat_flash_install(a, m, t, claim, &cfg);
    if (rc)
        goto fail;

    rc = t->hook_commit(claim);
    if (rc) {
        a->log(m, OMK_LOG_ERROR, "hook_commit failed: %d", rc);
        goto fail;
    }

    feat_shutter_post(&cfg);
    feat_flash_post(&cfg);
    feat_flash_apply_fllm3(a, m, &cfg);

    a->log(m, OMK_LOG_INFO,
           "wifi_5ghz=%d(%c%c/%u) shutter_mech_fps=%d procap_all_lenses=%d procap_pre_frames=%d "
           "flash_xsync_320=%d flash_comp_5ev=%d flash_fllm3_power=%d focus_stack_all_lenses=%d",
           cfg.wifi_5g, cfg.wifi_c0, cfg.wifi_c1, cfg.wifi_channel,
           cfg.mech_fps, cfg.procap_all_lens, cfg.procap_pre,
           cfg.xsync_320, cfg.fec_5ev, cfg.fllm3, cfg.fs_all_lens);
    return 0;

fail:
    t->hook_release(claim);
    return -3;
}
