/* SHUTTER: 3-in-1 RAM-only shutter & ProCap unlock for om5fake2 (E148 v1.1 on E144).
 *
 * Overrides range descriptors and one lens-whitelist check in MN10300 memory through
 * OMKit's hook broker (zero Flash changes):
 *   1. Mechanical Sequential 10 fps (id=428): extends allowed values from [10..60] (1-6 fps)
 *      up to [10..100] (1-10 fps, E144 factory-rated mechanical shutter limit).
 *   2. ProCap L all-lens (id=1432): bypasses the PRO-lens whitelist check at 0x60d07227
 *      while keeping the stock lens query call, then refreshes id=1432 once at boot.
 *   3. ProCap L/H pre-shutter buffer (id=1191, id=1192): extends allowed values from [0..14]
 *      up to [0..32] (matching the 33-slot zero_time_buffering_queue at 0x620d0d80).
 *
 * Settings in OMKIT.INI:
 *   [extensions]
 *   SHUTTER = on
 *
 *   [SHUTTER]
 *   mech_fps = 10          ; 6 (stock)..10 (max E144 mechanical rating)
 *   procap_all_lens = 1    ; 0 (stock PRO whitelist) or 1 (all MFT lenses)
 *   procap_pre = 32        ; 14 (stock)..32 (queue has 33 slots)
 */
#include "omk_ext.h"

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

void shutter_procap_lens_tramp(void);   /* shutter.s */
void shutter_refresh_procap_lens(void); /* shutter.s */

int ext_init(const omk_api *a, omk_mod *m, const omk_ext_api *t)
{
    static const u8 lens_stock[7] = {0x08, 0xfa, 0x25, 0xd8, 0x02, 0xf0, 0xf1};
    int mech_fps;
    int procap_all_lens;
    int procap_pre;
    int claim;
    int rc;

    if (!a || !t || a->version < OMK_API_VERSION || a->size < sizeof(*a) ||
        t->version < 1 || t->size < sizeof(*t))
        return -1;
    OMK_MODULE_KIND(a, m);

    /* Parse [SHUTTER] mech_fps (valid 6..10, default 10) */
    mech_fps = a->cfg_int(m, "mech_fps", 10);
    if (mech_fps < 6) {
        a->log(m, OMK_LOG_WARN, "mech_fps %d below 6, clamping to 6", mech_fps);
        mech_fps = 6;
    } else if (mech_fps > 10) {
        a->log(m, OMK_LOG_WARN, "mech_fps %d exceeds 10, clamping to 10", mech_fps);
        mech_fps = 10;
    }

    /* Parse [SHUTTER] procap_all_lens (valid 0..1, default 1) */
    procap_all_lens = a->cfg_int(m, "procap_all_lens", 1);
    if (procap_all_lens < 0 || procap_all_lens > 1) {
        a->log(m, OMK_LOG_WARN, "invalid procap_all_lens %d, using 1", procap_all_lens);
        procap_all_lens = 1;
    }

    /* Parse [SHUTTER] procap_pre (valid 14..32, default 32) */
    procap_pre = a->cfg_int(m, "procap_pre", 32);
    if (procap_pre < 14) {
        a->log(m, OMK_LOG_WARN, "procap_pre %d below 14, clamping to 14", procap_pre);
        procap_pre = 14;
    } else if (procap_pre > 32) {
        a->log(m, OMK_LOG_WARN, "procap_pre %d exceeds 32, clamping to 32", procap_pre);
        procap_pre = 32;
    }

    if (mech_fps == 6 && !procap_all_lens && procap_pre == 14) {
        a->log(m, OMK_LOG_INFO, "all features at stock values; no hooks installed");
        return 0;
    }

    claim = t->hook_begin(m);
    if (claim < 0) {
        a->log(m, OMK_LOG_ERROR, "hook_begin failed: %d", claim);
        return -2;
    }

    if (mech_fps > 6) {
        u32 mech_sz = 0x00020000u | ((u32)mech_fps * 2u);
        rc = t->hook_word(claim, MECH_FPS_PTR_ADDR, MECH_FPS_PTR_STOCK, (u32)mech_fps_vals);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=428 ptr failed: %d", rc);
            t->hook_release(claim);
            return -3;
        }
        rc = t->hook_word(claim, MECH_FPS_SZ_ADDR, MECH_FPS_SZ_STOCK, mech_sz);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=428 size failed: %d", rc);
            t->hook_release(claim);
            return -4;
        }
    }

    if (procap_pre > 14) {
        u32 pre_sz = 0x00020000u | (((u32)procap_pre + 1u) * 2u);
        rc = t->hook_word(claim, PROCAP_L_PTR_ADDR, PROCAP_L_PTR_STOCK, (u32)procap_pre_vals);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1191 ptr failed: %d", rc);
            t->hook_release(claim);
            return -5;
        }
        rc = t->hook_word(claim, PROCAP_L_SZ_ADDR, PROCAP_L_SZ_STOCK, pre_sz);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1191 size failed: %d", rc);
            t->hook_release(claim);
            return -6;
        }
        rc = t->hook_word(claim, PROCAP_H_PTR_ADDR, PROCAP_H_PTR_STOCK, (u32)procap_pre_vals);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1192 ptr failed: %d", rc);
            t->hook_release(claim);
            return -7;
        }
        rc = t->hook_word(claim, PROCAP_H_SZ_ADDR, PROCAP_H_SZ_STOCK, pre_sz);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_word id=1192 size failed: %d", rc);
            t->hook_release(claim);
            return -8;
        }
    }

    if (procap_all_lens) {
        rc = t->hook_jump(claim, PROCAP_LENS_SITE, lens_stock, sizeof(lens_stock),
                          shutter_procap_lens_tramp);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_jump procap lens failed: %d", rc);
            t->hook_release(claim);
            return -9;
        }
    }

    rc = t->hook_commit(claim);
    if (rc) {
        a->log(m, OMK_LOG_ERROR, "hook_commit failed: %d", rc);
        t->hook_release(claim);
        return -10;
    }

    if (procap_all_lens)
        shutter_refresh_procap_lens();

    a->log(m, OMK_LOG_INFO, "mech_fps=%d procap_all_lens=%d procap_pre=%d",
           mech_fps, procap_all_lens, procap_pre);
    return 0;
}
