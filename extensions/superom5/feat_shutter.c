/* SUPEROM5 feature: mechanical shutter 10 fps & ProCap unlocks (E148 v1.1 on E144). */
#include "superom5.h"

#define MECH_FPS_PTR_ADDR       0x6050fc0cu
#define MECH_FPS_PTR_STOCK      0x6050c22au
#define MECH_FPS_SZ_ADDR        0x6050fc14u
#define MECH_FPS_SZ_STOCK       0x0002000cu

#define PROCAP_L_PTR_ADDR       0x60515508u
#define PROCAP_L_PTR_STOCK      0x6050d9fcu
#define PROCAP_L_SZ_ADDR        0x60515510u
#define PROCAP_L_SZ_STOCK       0x0002001eu

#define PROCAP_H_PTR_ADDR       0x6051551cu
#define PROCAP_H_PTR_STOCK      0x6050da1au
#define PROCAP_H_SZ_ADDR        0x60515524u
#define PROCAP_H_SZ_STOCK       0x0002001eu

#define PROCAP_LENS_SITE        0x60d07227u

static const u16 mech_fps_vals[10] = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100};
static const u16 procap_pre_vals[33] = {
    0,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10,
   11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21,
   22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32
};

void superom5_procap_lens_tramp(void);   /* feat_shutter.s */
void superom5_refresh_procap_lens(void); /* feat_shutter.s */

void feat_shutter_parse(const omk_api *a, omk_mod *m, struct superom5_cfg *cfg)
{
    cfg->mech_fps = superom5_cfg_range(a, m, "shutter_mech_fps", 10, 6, 10);
    cfg->procap_all_lens = superom5_cfg_bool(a, m, "procap_all_lenses", 1);
    cfg->procap_pre = superom5_cfg_range(a, m, "procap_pre_frames", 32, 14, 32);
}

int feat_shutter_need_hooks(const struct superom5_cfg *cfg)
{
    return cfg->mech_fps > 6 || cfg->procap_all_lens != 0 || cfg->procap_pre > 14;
}

int feat_shutter_install(const omk_api *a, omk_mod *m, const omk_ext_api *t,
                         int claim, const struct superom5_cfg *cfg)
{
    static const u8 lens_stock[7] = {0x08, 0xfa, 0x25, 0xd8, 0x02, 0xf0, 0xf1};
    int rc;

    if (cfg->mech_fps > 6) {
        u32 mech_sz = 0x00020000u | ((u32)cfg->mech_fps * 2u);
        rc = t->hook_word(claim, MECH_FPS_PTR_ADDR, MECH_FPS_PTR_STOCK, (u32)mech_fps_vals);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=428 ptr failed: %d", rc);
            return rc;
        }
        rc = t->hook_word(claim, MECH_FPS_SZ_ADDR, MECH_FPS_SZ_STOCK, mech_sz);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=428 size failed: %d", rc);
            return rc;
        }
    }

    if (cfg->procap_pre > 14) {
        u32 pre_sz = 0x00020000u | (((u32)cfg->procap_pre + 1u) * 2u);
        rc = t->hook_word(claim, PROCAP_L_PTR_ADDR, PROCAP_L_PTR_STOCK, (u32)procap_pre_vals);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1191 ptr failed: %d", rc);
            return rc;
        }
        rc = t->hook_word(claim, PROCAP_L_SZ_ADDR, PROCAP_L_SZ_STOCK, pre_sz);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1191 size failed: %d", rc);
            return rc;
        }
        rc = t->hook_word(claim, PROCAP_H_PTR_ADDR, PROCAP_H_PTR_STOCK, (u32)procap_pre_vals);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1192 ptr failed: %d", rc);
            return rc;
        }
        rc = t->hook_word(claim, PROCAP_H_SZ_ADDR, PROCAP_H_SZ_STOCK, pre_sz);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1192 size failed: %d", rc);
            return rc;
        }
    }

    if (cfg->procap_all_lens) {
        rc = t->hook_jump(claim, PROCAP_LENS_SITE, lens_stock, sizeof(lens_stock),
                          superom5_procap_lens_tramp);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_jump procap lens failed: %d", rc);
            return rc;
        }
    }

    return 0;
}

void feat_shutter_post(const struct superom5_cfg *cfg)
{
    if (cfg->procap_all_lens)
        superom5_refresh_procap_lens();
}
