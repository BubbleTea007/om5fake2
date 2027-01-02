/* SUPEROM5 feature: 1/320 s X-Sync, +-5.0 EV FEC, and Focus Stacking all-lens (E148 v1.1). */
#include "superom5.h"

/* Feature: 1/320 s Mechanical X-Sync (id=114) */
#define XSYNC_CEIL_ADDR         0x601837e8u
#define XSYNC_CEIL_STOCK        0x08002e0bu
#define XSYNC_CEIL_NEW          0x08552e0bu

#define XSYNC_PTR_ADDR          0x6050f680u
#define XSYNC_PTR_STOCK         0x6050c07au
#define XSYNC_SZ_ADDR           0x6050f688u
#define XSYNC_SZ_STOCK          0x0002000eu
#define XSYNC_SZ_NEW            0x00020010u

#define XSYNC_UI1_HDR_ADDR      0x6118a364u
#define XSYNC_UI1_HDR_STOCK     0x00070072u
#define XSYNC_UI1_HDR_NEW       0x00080072u
#define XSYNC_UI1_PTR_ADDR      0x6118a368u
#define XSYNC_UI1_PTR_STOCK     0x61188168u
#define XSYNC_UI1_STR_320       0x61187c84u

#define XSYNC_UI2_HDR_ADDR      0x611e95dcu
#define XSYNC_UI2_HDR_STOCK     0x00070072u
#define XSYNC_UI2_HDR_NEW       0x00080072u
#define XSYNC_UI2_PTR_ADDR      0x611e95e0u
#define XSYNC_UI2_PTR_STOCK     0x611e759cu
#define XSYNC_UI2_STR_320       0x611e70b8u

#define XSYNC_UI_FLAGS          0x00f70001u

/* Feature: +-5.0 EV Flash Exposure Compensation (id=17) */
#define FEC_CLAMP_ADDR          0x6019283cu
#define FEC_CLAMP_STOCK         0x030024fdu
#define FEC_CLAMP_NEW           0x050024fbu

#define FEC_THIRD_PTR_ADDR      0x6050ea8cu
#define FEC_THIRD_PTR_STOCK     0x6050b5d6u
#define FEC_THIRD_SZ_ADDR       0x6050ea94u
#define FEC_THIRD_SZ_STOCK      0x00020026u
#define FEC_THIRD_SZ_NEW        0x0002003eu

#define FEC_HALF_PTR_ADDR       0x6050eaa0u
#define FEC_HALF_PTR_STOCK      0x6050b5fcu
#define FEC_HALF_SZ_ADDR        0x6050eaa8u
#define FEC_HALF_SZ_STOCK       0x0002001au
#define FEC_HALF_SZ_NEW         0x0002002au

#define FEC_FULL_PTR_ADDR       0x6050eab4u
#define FEC_FULL_PTR_STOCK      0x6050b616u
#define FEC_FULL_SZ_ADDR        0x6050eabcu
#define FEC_FULL_SZ_STOCK       0x0002000eu
#define FEC_FULL_SZ_NEW         0x00020016u

#define FEC_UI_HDR_ADDR         0x611c525cu
#define FEC_UI_HDR_STOCK        0x00190011u
#define FEC_UI_HDR_NEW          0x00290011u
#define FEC_UI1_PTR_ADDR        0x611c5260u
#define FEC_UI1_PTR_STOCK       0x611c4974u
#define FEC_UI2_PTR_ADDR        0x611c5264u
#define FEC_UI2_PTR_STOCK       0x611c4aa0u
#define FEC_UI1_FLAGS           0x212a0003u
#define FEC_UI2_FLAGS           0x01630003u
#define FEC_UI_STR_EMPTY        0x611c2084u

/* Feature: Focus Stacking all-lens (id=1355) */
#define FS_LENS_SITE            0x60d07183u

/* Feature: Optional FL-LM3 hot-shoe power GPIO direction restore (default off; no hook claim) */
#define GIO_PWCNTEXFL_DAT       0x9b8010acu  /* pin 103 +0 */
#define GIO_PWCNTEXFL_CFG       0x9b8010b0u  /* pin 103 +4 (E144=0x1100, E148=0x0100) */
#define GIO_EXFLCH_DAT          0x9b8010ccu  /* pin 104 +0 */
#define GIO_EXFLCH_CFG          0x9b8010d0u  /* pin 104 +4 (E144=0x1100, E148=0x0100) */
#define GIO_CFG_PRESERVE        0x11070000u  /* mask preserved by PER_GIO_SetConfig */
#define GIO_CFG_OUT_ENABLE      0x00001000u  /* bit 12: output enable */
#define GIO_CFG_OUT_LOW         0x00001100u  /* bit 12 = output enable, bit 8 = GPIO */

struct ui_entry {
    u32 val;
    u32 flags;
    u32 str_va;
};

static const u16 xsync_vals[8] = {
    2133, 2048, 1962, 1877, 1792, 1706, 1621, 1536
};

static const short fec_third_vals[31] = {
    -1280, -1194, -1109, -1024, -938, -853, -768, -682, -597, -512,
     -426,  -341,  -256,  -170,  -85,    0,   85,  170,  256,  341,
      426,   512,   597,   682,  768,  853,  938, 1024, 1109, 1194,
     1280
};

static const short fec_half_vals[21] = {
    -1280, -1152, -1024, -896, -768, -640, -512, -384, -256, -128,
        0,   128,   256,  384,  512,  640,  768,  896, 1024, 1152,
     1280
};

static const short fec_full_vals[11] = {
    -1280, -1024, -768, -512, -256, 0, 256, 512, 768, 1024, 1280
};

static const short fec_all_vals[41] = {
    -1280, -1194, -1152, -1109, -1024, -938, -896, -853, -768, -682,
     -640,  -597,  -512,  -426,  -384, -341, -256, -170, -128,  -85,
        0,    85,   128,   170,   256,  341,  384,  426,  512,  597,
      640,   682,   768,   853,   896,  938, 1024, 1109, 1152, 1194,
     1280
};

static struct ui_entry xsync_ui1[8];
static struct ui_entry xsync_ui2[8];
static struct ui_entry fec_ui1[41];
static struct ui_entry fec_ui2[41];

void superom5_fs_lens_tramp(void);   /* feat_flash.s */
void superom5_refresh_fs_lens(void); /* feat_flash.s */

void feat_flash_parse(const omk_api *a, omk_mod *m, struct superom5_cfg *cfg)
{
    cfg->xsync_320 = superom5_cfg_bool(a, m, "flash_xsync_320", 1);
    cfg->fec_5ev = superom5_cfg_bool(a, m, "flash_comp_5ev", 1);
    cfg->fs_all_lens = superom5_cfg_bool(a, m, "focus_stack_all_lenses", 1);
    cfg->fllm3 = superom5_cfg_bool(a, m, "flash_fllm3_power", 0);
}

int feat_flash_need_hooks(const struct superom5_cfg *cfg)
{
    return cfg->xsync_320 != 0 || cfg->fec_5ev != 0 || cfg->fs_all_lens != 0;
}

int feat_flash_install(const omk_api *a, omk_mod *m, const omk_ext_api *t,
                       int claim, const struct superom5_cfg *cfg)
{
    static const u8 fs_lens_stock[6] = {0xfa, 0x25, 0x14, 0x03, 0xf0, 0xf1};
    int rc;
    int i;

    if (cfg->xsync_320) {
        const struct ui_entry *src1 = (const struct ui_entry *)XSYNC_UI1_PTR_STOCK;
        const struct ui_entry *src2 = (const struct ui_entry *)XSYNC_UI2_PTR_STOCK;

        xsync_ui1[0].val = 2133u;
        xsync_ui1[0].flags = XSYNC_UI_FLAGS;
        xsync_ui1[0].str_va = XSYNC_UI1_STR_320;
        xsync_ui2[0].val = 2133u;
        xsync_ui2[0].flags = XSYNC_UI_FLAGS;
        xsync_ui2[0].str_va = XSYNC_UI2_STR_320;
        for (i = 0; i < 7; i++) {
            xsync_ui1[i + 1] = src1[i];
            xsync_ui2[i + 1] = src2[i];
        }

        rc = t->hook_word(claim, XSYNC_CEIL_ADDR, XSYNC_CEIL_STOCK, XSYNC_CEIL_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word xsync ceil failed: %d", rc); return rc; }
        rc = t->hook_word(claim, XSYNC_PTR_ADDR, XSYNC_PTR_STOCK, (u32)xsync_vals);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=114 ptr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, XSYNC_SZ_ADDR, XSYNC_SZ_STOCK, XSYNC_SZ_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=114 sz failed: %d", rc); return rc; }
        rc = t->hook_word(claim, XSYNC_UI1_HDR_ADDR, XSYNC_UI1_HDR_STOCK, XSYNC_UI1_HDR_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word xsync ui1 hdr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, XSYNC_UI1_PTR_ADDR, XSYNC_UI1_PTR_STOCK, (u32)xsync_ui1);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word xsync ui1 ptr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, XSYNC_UI2_HDR_ADDR, XSYNC_UI2_HDR_STOCK, XSYNC_UI2_HDR_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word xsync ui2 hdr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, XSYNC_UI2_PTR_ADDR, XSYNC_UI2_PTR_STOCK, (u32)xsync_ui2);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word xsync ui2 ptr failed: %d", rc); return rc; }
    }

    if (cfg->fec_5ev) {
        for (i = 0; i < 41; i++) {
            u32 sv = (u32)(int)fec_all_vals[i];

            fec_ui1[i].val = sv;
            fec_ui1[i].flags = FEC_UI1_FLAGS;
            fec_ui1[i].str_va = FEC_UI_STR_EMPTY;
            fec_ui2[i].val = sv;
            fec_ui2[i].flags = FEC_UI2_FLAGS;
            fec_ui2[i].str_va = FEC_UI_STR_EMPTY;
        }

        rc = t->hook_word(claim, FEC_CLAMP_ADDR, FEC_CLAMP_STOCK, FEC_CLAMP_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word fec clamp failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_THIRD_PTR_ADDR, FEC_THIRD_PTR_STOCK, (u32)fec_third_vals);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=17 1/3 ptr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_THIRD_SZ_ADDR, FEC_THIRD_SZ_STOCK, FEC_THIRD_SZ_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=17 1/3 sz failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_HALF_PTR_ADDR, FEC_HALF_PTR_STOCK, (u32)fec_half_vals);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=17 1/2 ptr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_HALF_SZ_ADDR, FEC_HALF_SZ_STOCK, FEC_HALF_SZ_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=17 1/2 sz failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_FULL_PTR_ADDR, FEC_FULL_PTR_STOCK, (u32)fec_full_vals);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=17 1 ptr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_FULL_SZ_ADDR, FEC_FULL_SZ_STOCK, FEC_FULL_SZ_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word id=17 1 sz failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_UI_HDR_ADDR, FEC_UI_HDR_STOCK, FEC_UI_HDR_NEW);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word fec ui hdr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_UI1_PTR_ADDR, FEC_UI1_PTR_STOCK, (u32)fec_ui1);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word fec ui1 ptr failed: %d", rc); return rc; }
        rc = t->hook_word(claim, FEC_UI2_PTR_ADDR, FEC_UI2_PTR_STOCK, (u32)fec_ui2);
        if (rc) { a->log(m, OMK_LOG_ERROR, "hook_word fec ui2 ptr failed: %d", rc); return rc; }
    }

    if (cfg->fs_all_lens) {
        rc = t->hook_jump(claim, FS_LENS_SITE, fs_lens_stock, sizeof(fs_lens_stock),
                          superom5_fs_lens_tramp);
        if (rc) {
            a->log(m, OMK_LOG_ERROR, "hook_jump fs lens failed: %d", rc);
            return rc;
        }
    }

    return 0;
}

void feat_flash_post(const struct superom5_cfg *cfg)
{
    if (cfg->fs_all_lens)
        superom5_refresh_fs_lens();
}

void feat_flash_apply_fllm3(const omk_api *a, omk_mod *m, const struct superom5_cfg *cfg)
{
    u32 old103, old104;
    u32 want103, want104;
    u32 new103, new104;

    if (!cfg->fllm3)
        return;

    old103 = *(volatile u32 *)GIO_PWCNTEXFL_CFG;
    old104 = *(volatile u32 *)GIO_EXFLCH_CFG;
    want103 = (old103 & GIO_CFG_PRESERVE) | GIO_CFG_OUT_LOW;
    want104 = (old104 & GIO_CFG_PRESERVE) | GIO_CFG_OUT_LOW;

    if (old103 == want103 && old104 == want104) {
        a->log(m, OMK_LOG_INFO, "fllm3: pin103=%08x pin104=%08x already configured; skipped",
               old103, old104);
        return;
    }

    if (old103 != want103) {
        if ((old103 & GIO_CFG_OUT_ENABLE) == 0u)
            *(volatile u32 *)GIO_PWCNTEXFL_DAT = 0u;
        *(volatile u32 *)GIO_PWCNTEXFL_CFG = want103;
    }
    if (old104 != want104) {
        if ((old104 & GIO_CFG_OUT_ENABLE) == 0u)
            *(volatile u32 *)GIO_EXFLCH_DAT = 0u;
        *(volatile u32 *)GIO_EXFLCH_CFG = want104;
    }

    new103 = *(volatile u32 *)GIO_PWCNTEXFL_CFG;
    new104 = *(volatile u32 *)GIO_EXFLCH_CFG;
    a->log(m, OMK_LOG_INFO, "fllm3: pin103=%08x->%08x pin104=%08x->%08x",
           old103, new103, old104, new104);
}
