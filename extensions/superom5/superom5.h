/* Shared configuration and per-feature interfaces for SUPEROM5.OMX (E148 v1.1 on E144). */
#ifndef SUPEROM5_H
#define SUPEROM5_H

#include "omk_ext.h"

struct superom5_cfg {
    /* Wi-Fi 5 GHz / 802.11ac VHT80 */
    int wifi_5g;
    u8 wifi_c0;
    u8 wifi_c1;
    u32 wifi_channel;

    /* Mechanical shutter & ProCap */
    int mech_fps;
    int procap_all_lens;
    int procap_pre;

    /* Flash & Focus Stacking */
    int xsync_320;
    int fec_5ev;
    int fs_all_lens;
    int fllm3;
};

/* Shared INI helpers (superom5.c) */
int superom5_cfg_bool(const omk_api *a, omk_mod *m, const char *key, int def);
int superom5_cfg_range(const omk_api *a, omk_mod *m, const char *key, int def, int lo, int hi);

/* Wi-Fi 5 GHz (feat_wifi.c / feat_wifi.s) */
void feat_wifi_parse(const omk_api *a, omk_mod *m, struct superom5_cfg *cfg);
int feat_wifi_need_hooks(const struct superom5_cfg *cfg);
int feat_wifi_install(const omk_api *a, omk_mod *m, const omk_ext_api *t,
                      int claim, const struct superom5_cfg *cfg);

/* Shutter & ProCap (feat_shutter.c / feat_shutter.s) */
void feat_shutter_parse(const omk_api *a, omk_mod *m, struct superom5_cfg *cfg);
int feat_shutter_need_hooks(const struct superom5_cfg *cfg);
int feat_shutter_install(const omk_api *a, omk_mod *m, const omk_ext_api *t,
                         int claim, const struct superom5_cfg *cfg);
void feat_shutter_post(const struct superom5_cfg *cfg);

/* Flash & Focus Stacking (feat_flash.c / feat_flash.s) */
void feat_flash_parse(const omk_api *a, omk_mod *m, struct superom5_cfg *cfg);
int feat_flash_need_hooks(const struct superom5_cfg *cfg);
int feat_flash_install(const omk_api *a, omk_mod *m, const omk_ext_api *t,
                       int claim, const struct superom5_cfg *cfg);
void feat_flash_post(const struct superom5_cfg *cfg);
void feat_flash_apply_fllm3(const omk_api *a, omk_mod *m, const struct superom5_cfg *cfg);

#endif
