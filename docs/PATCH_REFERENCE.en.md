# Patch Reference: Exact Details & Parameters

[中文](PATCH_REFERENCE.md) | **English**

Exact addresses, offsets, patch bytes, container/SquashFS parameters, and SHA-256 checksums for the descrambled payload of official **`OLY_E_148_1100_0000_0000.BIN`** (SHA-256 `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637`).  
For motivation and rationale, see [TECHNICAL_SUMMARY.en.md](TECHNICAL_SUMMARY.en.md).

---

## 1. Flash Partition Layout & Container Header

| Flags | `E148 v1.1` Load Range (Length) | `E144 v1.2` Load Range (Length) | `om5fake2` Output |
|---|---|---|---|
| `0x0100` | `0x40780000..0x41f40000` (`0x17bffc0`) | `0x40780000..0x41f40000` (`0x17bffc0`) | `E148` + 39 MN10300 patches (`ver=0x1100` locked; `--enhanced` adds §2.6) |
| `0x0101` | `0x42140000..0x42d40000` (`0xbfffc0`) | `0x42140000..0x42ea0000` (`0xd5ffc0`) | Unmodified `E148` |
| `0x0106` | `0x42d40000..0x455e0000` (`0x289ffc0`) | `0x42ea0000..0x45a40000` (`0x2b9ffc0`) | `E148` + repacked `part[9]` SquashFS (clean, no 5 GHz patches) |
| `0x0102` | `0x45c20000..0x46620000` (`0x9fffc0`) | `0x45cc0000..0x463c0000` (`0x6fffc0`) | `E148` trimmed to `0x45c20000..0x46360000` (`0x73ffc0`) |
| `0x010e` | `load=0x00000000` (`0x3ffc0`) | `load=0x00000000` (`0x3ffc0`) | **Always omitted** |

- End addresses equal `load + len + 64` (32 B header + 32 B trailer).
- Default container header values: `model=0x1440` (`--model 1480` for `OL_SALES/`), `--file-ver 9999`, `0x0100 ver=0x1100`.

---

## 2. `0x0100` MN10300 Main Firmware Patches (39 sites)

RAM base: `BASE_RAM = 0x60021020`, file offset: `offset = va - BASE_RAM`.  
Compressed ranges (never touched): `[0x825fe0, 0xc87000)`, `[0xc9d7e0, 0x1284000)`.

### 2.1 Accelerometer (4 sites)

Anchors: `ACC_MAIN = 0x60064deb`, `ACC_PROBE = 0x60064f1a` (I2C ch 10, device `0x6b`, reads `reg 0x0f` `WHO_AM_I`, writes `reg 0x10` `CTRL1_XL`).

| Name | VA | Offset | Before | After | Operation |
|---|---:|---:|---|---|---|
| `acc_who_am_i_0x6a` | `0x60064f35` | `0x43f15` | `70` | `6a` | `WHO_AM_I` expected value |
| `acc_ctrl1_xl_0x10` | `0x60064f5c` | `0x43f3c` | `03` | `10` | `CTRL1_XL` init value |
| `acc_cycle_ms_80_a` | `0x60064e7b` | `0x43e5b` | `1e` | `50` | Polling cycle 30 ms → 80 ms |
| `acc_cycle_ms_80_b` | `0x60064e9c` | `0x43e7c` | `1e` | `50` | Polling cycle 30 ms → 80 ms |

### 2.2 Flash Sound Window & Guard Relocations (18 sites)

| Name | VA | Offset | Before | After |
|---|---:|---:|---|---|
| `guard_sound_lo_1` | `0x6002175f` | `0x73f` | `00006246` | `00003c46` |
| `guard_sound_lo_2` | `0x600218d2` | `0x8b2` | `00006246` | `00003c46` |
| `res_loader_sound_lo` | `0x60178d58` | `0x157d38` | `00006246` | `00003c46` |
| `sound_fn_lo_1` | `0x60179dd5` | `0x158db5` | `00006246` | `00003c46` |
| `sound_fn_lo_2` | `0x60179de9` | `0x158dc9` | `00006246` | `00003c46` |
| `guard_sound_hi_1` | `0x60021769` | `0x749` | `0000c446` | `00009e46` |
| `guard_sound_hi_2` | `0x6002178c` | `0x76c` | `0000c446` | `00009e46` |
| `guard_sound_hi_3` | `0x600217eb` | `0x7cb` | `0000c446` | `00009e46` |
| `guard_sound_hi_4` | `0x600218da` | `0x8ba` | `0000c446` | `00009e46` |
| `guard_sound_hi_5` | `0x6002191e` | `0x8fe` | `0000c446` | `00009e46` |
| `nand_scan_hi` | `0x6005b7ed` | `0x3a7cd` | `0000c446` | `00009e46` |
| `guard_sound_lo_uc_1` | `0x60021774` | `0x754` | `00006286` | `00003c86` |
| `guard_sound_lo_uc_2` | `0x600218e5` | `0x8c5` | `00006286` | `00003c86` |
| `guard_sound_hi_uc_1` | `0x6002177e` | `0x75e` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_2` | `0x6002179a` | `0x77a` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_3` | `0x60021800` | `0x7e0` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_4` | `0x600218ed` | `0x8cd` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_5` | `0x6002192e` | `0x90e` | `0000c486` | `00009e86` |

### 2.3 Wi-Fi/BT Power Sequence (6 sites)

Anchors: `SDIF2` pinmux registers `0x9b8018d0..0x9b801970`; pull-down registers `0x9b8018cc..0x9b80196c`.

| Name | VA | Offset | Length | Operation |
|---|---:|---:|---:|---|
| `wifi_clk7_noop` | `0x61429def` | `0x1408dcf` | 24 B | Skip `clk7` control; pad remaining bytes with `0xcb` NOP |
| `wifi_pwr_on` | `0x61429e1b` | `0x1408dfb` | 150 B | Power on `V38W(3) → V18W(4) → BT(LPO)(2) → WL_REG_ON`; retain `E148` `SDIF2` clk 68 / rst 10 / pinmux 168..173 |
| `wifi_pwr_off` | `0x61429edb` | `0x1408ebb` | 161 B | Reverse power-off; clear `SDIF2` pinmux (`0x9b8018d0..1970`) & pull-down (`0x9b8018cc..196c`); disable rst 10 / clk 68 |
| `bt_on_skip_v18w` | `0x61429fef` | `0x1408fcf` | 13 B | `0xcb` NOPs; skip asserting `V18W` |
| `bt_off_skip_v18w` | `0x6142a02c` | `0x140900c` | 12 B | `0xcb` NOPs; skip deasserting `V18W` |
| `bt_off_rev_cmp2` | `0x6142a04d` | `0x140902d` | 2 B | `a003` → `a002` |

### 2.4 `PER_IOEXP` IO Expander (9 sites)

I2C ch 12 (400 kHz): `TCA6408A` (8-bit `0x40`, `0x00..0x03`) → `BU18508` (8-bit `0x1C`, `0x04=RESET`, `0x08=INTEN`, `0x10=GPI`, `0x11=GPO`, `0x12=WRSEL(0x1C)`, `0x13=XPD(0xFF)`).

| Name | VA | Offset | Length | Operation |
|---|---:|---:|---:|---|
| `ioexp_addr_0x1c` | `0x6006f9ce` | `0x4e9ae` | 2 B | `8040` → `801c` |
| `ioexp_check_reg_0x12` | `0x6006e9c8` | `0x4d9a8` | 2 B | `8003` → `8012` (read `WRSEL`) |
| `ioexp_check_cmp_0x1c` | `0x6006ea6d` | `0x4da4d` | 2 B | `a503` → `a51c` (compare `WRSEL == 0x1c`) |
| `ioexp_hw_init` | `0x6006ea86` | `0x4da66` | 51 B | Write `WRSEL(0x12)=0x1C`, `XPD(0x13)=0xFF` |
| `ioexp_poll_regs` | `0x6006f3f3` | `0x4e3d3` | 119 B | Poll `INTEN(0x08)`, `GPI(0x10)`, `GPO(0x11)` |
| `ioexp_async_read` | `0x6006edbc` | `0x4dd9c` | 14 B | Async read `0x10`/`0x11` |
| `ioexp_write_gpo` | `0x6006ee0a` | `0x4ddea` | 55 B | Write `GPO(0x11)` (preserving bit0/1) |
| `ioexp_input_irq` | `0x6006ef41` | `0x4df21` | 13 B | IRQ read `GPI(0x10)` |
| `ioexp_sleep_inten` | `0x6006ecc0` | `0x4dca0` | 75 B | Scan `wake_list` (`0x1223` → bit 0, `0x0400` → bit 1) to write `INTEN(0x08)` (`0x02` power-off, `0x03` sleep; matches `E144 0x6006dde3`) |

Full byte sequences are defined in `E148_MAIN_PATCHES` in [scripts/build_om5fake2.py](../scripts/build_om5fake2.py).

### 2.5 FL-LM3 Hot-Shoe Power GPIO (2 sites)

Anchor: `E148` 211-pin boot GPIO init table at `0x60027a6c` (8 bytes per entry: `+0` control register value, `+4` reserved/initial data).

| Name | VA | Offset | Before | After | Operation |
|---|---:|---:|---|---|---|
| `fllm3_gio_pwcntexfl` | `0x60027da4` | `0x6d84` | `00010000` | `00110000` | Pin 103 `PER_GIO_PWCNTEXFL` (`0x9b8010b0`) boot cfg: output enable (`bit 12`) |
| `fllm3_gio_exflch` | `0x60027dac` | `0x6d8c` | `00010000` | `00110000` | Pin 104 `PER_GIO_EXFLCH` (`0x9b8010d0`) boot cfg: output enable (`bit 12`) |

### 2.6 Optional `--enhanced`: OMKit Loader Patches (4 sites, 363 B)

From `om5m2/fw1100` release `patch.json`; all sites reside in uncompressed regions with zero overlap against `E148_MAIN_PATCHES`:

| Name | VA | Offset | Length | Before | After |
|---|---:|---:|---:|---|---|
| `omk_site_hook` | `0x601b1362` | `0x190342` | 5 B | `cf20f8fefc` | `dc5ee13f00` |
| `omk_site_trampoline` | `0x605af4c0` | `0x58e4a0` | 42 B | `ff` × 42 | `cff8f2e4...821ec0ff` |
| `omk_hook` | `0x605af510` | `0x58e4f0` | 312 B | `ff` × 312 | `fccc4200...4e007200` |
| `omk_data` | `0x615ee7c0` | `0x15cd7a0` | 4 B | `ffffffff` | `00000000` |

Full byte sequences are defined in `OMKIT_LOADER_PATCHES` in [scripts/build_om5fake2.py](../scripts/build_om5fake2.py). Under `--enhanced`, `build_manifest.json` records top-level `enhanced_enabled: true` and `omkit_loader` (`platform`, `build`, `patch_count`, `total_bytes`).

---

## 3. `0x0102` Trim Geometry

- Original length: `0x9fffc0` (load base `0x45c20000`)
- Trimmed length: `0x73ffc0` (verified `[0x73ffc0, 0x9fffc0)` is all `0x00`)
- Container end: `0x45c20000 + 0x73ffc0 + 0x40 = 0x46360000`
- Margin before `SOUND.BIN` (`0x463c0000`): `0x60000` (384 KiB)

---

## 4. `0x0106` Partition & ARM SquashFS Patches

### 4.1 `part[9]` Sub-table & Repacking Parameters

`part[9]` starts at offset `0x18fffe0` inside descrambled `E148 0x0106` (Flash `0x44640000`, total length `0x00efffc0`):

| Entry | Table Offset (rel. `part[9]`) | Flash Address | Original Length | Purpose |
|---|---|---:|---:|---|
| `sub[0]` | `+0x20` | `0x44640800` | `0x800` | Boot metadata |
| `sub[1]` | `+0x30` | `0x44641000` | `0x12000` | Secondary boot / stub |
| `sub[2]` | `+0x40` | `0x44653000` | `0x800` | Header / parameter table |
| `sub[3]` | `+0x50` | `0x44653800` | `0x25b800` | ARM Linux `5.10.197` `zImage` |
| `sub[4]` | `+0x60` | `0x448af000` | `0x1000` | DTB |
| `sub[5]` | `+0x70` | `0x448b0000` | `0x8bd000` (orig) | SquashFS rootfs (offset `0x1b6ffe0`) |

- `sub[5].size` at `0x18fffe0 + 0x74` (4 KiB aligned), maximum `0x00c8f000` (`0x1000` end margin).
- `mksquashfs` options: `version 4.0`, `lzo`, `-b 131072`, `-no-tailends`, `-exports`, `-all-root`, `-pseudo-override -pf`; superblock `flags=0x00c0`, `xattr_id_table_start=0xffffffffffffffff`; 203 device nodes and 3 mode/uid overrides.
- Gzipped cpio initrd offset in `E144 v1.2` `0x0106`: `0x1ED1FE0`; extracted files:
  - `lib/firmware/bcm943455wlsagb_Type1MW_Common_MP_olympus.txt`
  - `lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd`

### 4.2 `usr/bin/blebridge` Patch

| Offset | Before | After | Post-patch SHA-256 |
|---:|---|---|---|
| `0xa870` | `090053e3` (`cmp r3, #9`) | `310053e3` (`cmp r3, #49`) | `f8ca1a877de06612c8352478ca45d80958f83b4e44a72ca5342834a96714a696` |

### 4.3 Wireless Firmware Files & Symlinks

| Path | Type / Mode | Size / Target | SHA-256 |
|---|---|---|---|
| `/lib/firmware/cypress/cyfmac43455-sdio.bin` | File `0644` | `609,309` B | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| `/lib/firmware/cypress/cyfmac43455-sdio.clm_blob` | File `0644` | `4,733` B | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |
| `/lib/firmware/cypress/cyfmac43455-sdio.txt` | File `0644` | `2,560` B | `c3a6aa0f1df27f43b4eaedf7fbccf1842c08d235771f81f1cfdfca2fac3ebe5b` |
| `/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd` | File `0644` | `60,997` B | `ba1c2e419bf5a75ce6884cd0275fdc7025648bb7f33e139ea1655d3396b2aab7` |
| `/lib/firmware/cypress/cyfmac43439-sdio.txt` | Symlink | `cyfmac43455-sdio.txt` | — |
| `/lib/firmware/CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd` | Symlink | `BCM4345C0_003.001.025.0144.0266.hcd` | — |

### 4.4 `/etc/init.d/wifi` & `/etc/init.d/S99oly`

- Default clean mode:
  - `/etc/init.d/S99oly`: unmodified.
  - `/etc/init.d/wifi`: 2 edits only:
    1. `HCD_FILE="/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd"`;
    2. `\tmodprobe mn-sdmmc\n` → `#\tmodprobe mn-sdmmc\n` in `wifi_func()`.
- `--diag` mode (optional):
  - `S99oly`: appends `C:/ARMS99.TXT` capture (`uname -a`, `lsmod`, firmware dirs, `dmesg`).
  - `wifi`: redirects `blebridge` to `/tmp/ble.log` and writes `C:/ARMBOOT.TXT` at `+8s` (`ps`, `ifconfig -a`, `hostapd_cli status`, `/etc/hostapd.conf`, hostapd PID/run dir, `wl_test*` and `/tmp/wl_test.log`, `wl status/chan_info/bss`, NVRAM tail, `/proc/net/wireless`, `dmesg` tail, `/tmp/ble.log`, `syslog`).

### 4.5 `usr/bin/wl_test` & `usr/bin/isc_olnet` (Unmodified Stock)

`--enhanced` no longer modifies the `0x0106` SquashFS. The offline verifier asserts:

- `/usr/bin/wl_test.orig` does not exist;
- `/usr/bin/wl_test` is the stock ELF (SHA-256 `0536ab417a91bb600aa92f0b1852e16ad8ce7b7139fe473c3e4b320f76d0b19b`);
- `/usr/bin/isc_olnet` retains `ccode=%s\r\n\0\0` at `0x0f860` and `regrev=%d\r\n\0` at `0x0f86c`.

---

## 5. Platform Extension Specs (OMX)

### 5.1 `SUPEROM5.OMX`

Source lives in [extensions/superom5/](../extensions/superom5/), consolidating the Wi-Fi 5 GHz, Shutter/ProCap, and Flash/Focus Stacking RAM-only unlocks into one third-party platform extension built via OMKit's `tools/mkmod.py --ext`:

- **Platform tag / API level**: `om5m2 fw1100`, extension API level `1` (`OMX_THIRD_PARTY` set)
- **Artifact size / SHA-256 (v1.0 release)**: `6,292` B (`image 5,400`, `bss 1,176`, `res 452`, `relocs 81`, `firmware calls 5`) / `4353507e27a877ac4b906d8a53da12939c9f3c023be92cd506d9cffbd6f92cbb`
- **Declared claims (`res/claims.txt`, 27 sites: 24 `word` + 3 `jump`; `memory 16384`)**:
  - **Wi-Fi 5 GHz / VHT80 (2 sites, `feat_wifi.c` / `feat_wifi.s`)**
    - `word 0x615352c4 0x00005a58` — `ccode` literal `"XZ\0\0"` (copied by `0x6142b6d4` to `0xa277bae5`)
    - `jump 0x6142b606 fc 8f 94 bb 77 a2` — AP channel store `movhu d3, (0xa277bb94)`, returns to `0x6142b60c` (`hookcheck.py rc=0`, 6 B within one 16 B icache line); `superom5_wifi_select_ch(d3)` returns `wifi_channel` in AP mode (`*(u32 *)0xa277bac8` is `2`/`5` or stock `d3 == 0`)
  - **Mechanical Shutter & ProCap (7 sites, `feat_shutter.c` / `feat_shutter.s`)**
    - `word 0x6050fc0c 0x6050c22a` / `word 0x6050fc14 0x0002000c` — `id=428` (mechanical sequential fps) ptr and size (stock `[10..60]` 12 B → up to `[10..100]` 20 B)
    - `word 0x60515508 0x6050d9fc` / `word 0x60515510 0x0002001e` — `id=1191` (ProCap L pre-shutter) ptr and size (stock `[0..14]` 30 B → up to `[0..32]` 66 B)
    - `word 0x6051551c 0x6050da1a` / `word 0x60515524 0x0002001e` — `id=1192` (ProCap H pre-shutter) ptr and size (stock `[0..14]` 30 B → up to `[0..32]` 66 B)
    - `jump 0x60d07227 08 fa 25 d8 02 f0 f1` — ProCap L lens whitelist, returns to `0x60d0722e` with `d0 = 1` (`hookcheck.py rc=0`, 7 B within `0x60d07220..0x60d0722f`); post-commit tail-call to `0x60d07213` refreshes `id=1432`
  - **Flash & Focus Stacking (18 sites, `feat_flash.c` / `feat_flash.s`)**
    - `word 0x601837e8 0x08002e0b` → `0x08552e0b` — `stb_get_max_xsync_tv` ceiling `2048` (`1/250`) → `2133` (`1/320`); RC mode `0x601837c2` stays `1/250`
    - `word 0x6050f680 0x6050c07a` / `word 0x6050f688 0x0002000e` → `0x00020010` — `id=114` (`MODE_STB_SYNC`) 7 → 8 entries
    - `word 0x6118a364 0x00070072` → `0x00080072` / `word 0x6118a368 0x61188168` — UI label table 1 (prepends `{2133, 0x00f70001, 0x61187c84}` `"1/320"`)
    - `word 0x611e95dc 0x00070072` → `0x00080072` / `word 0x611e95e0 0x611e759c` — UI label table 2 (prepends `{2133, 0x00f70001, 0x611e70b8}` `"1/320"`)
    - `word 0x6019283c 0x030024fd` → `0x050024fb` — STBD metering clamp `-768..+768` → `-1280..+1280` (`±5.0 EV`)
    - `word 0x6050ea8c 0x6050b5d6` / `word 0x6050ea94 0x00020026` → `0x0002003e` — `id=17` 1/3 EV (19 → 31 entries)
    - `word 0x6050eaa0 0x6050b5fc` / `word 0x6050eaa8 0x0002001a` → `0x0002002a` — `id=17` 1/2 EV (13 → 21 entries)
    - `word 0x6050eab4 0x6050b616` / `word 0x6050eabc 0x0002000e` → `0x00020016` — `id=17` 1 EV (7 → 11 entries)
    - `word 0x611c525c 0x00190011` → `0x00290011` / `word 0x611c5260 0x611c4974` / `word 0x611c5264 0x611c4aa0` — `id=17` UI guide table (25 → 41 entries, sign-extended `i32` values, `str_va = 0x611c2084`)
    - `jump 0x60d07183 fa 25 14 03 f0 f1` — Focus Stacking lens whitelist `mov (788,a1),a1; calls (a1)` (6 B within `0x60d07180..0x60d0718f`; `hookcheck.py rc=3` flags displaced indirect call only, manually reviewed and verified in `om-emu`); clears `d0` when `*(u8*)0xa26d98be == 1` and returns to `0x60d07189`; post-commit tail-call to `0x60d0716d` refreshes `id=1355`
  - **Optional FL-LM3 compatibility (0 claims, `feat_flash.c`, default off)**
    - When `flash_fllm3_power = on`, checks `PER_GIO_PWCNTEXFL` (`pin 103`: `0x9b8010ac`/`0x9b8010b0`) and `PER_GIO_EXFLCH` (`pin 104`: `0x9b8010cc`/`0x9b8010d0`) against `want = (old & 0x11070000) | 0x00001100`; if already equal, performs zero MMIO writes and logs skip, otherwise drives data low (if not already output) and writes `want` per pin
- **`OMKIT.INI` keys** (`[extensions]` `SUPEROM5 = on`, `[SUPEROM5]` section; booleans use `cfg_bool`, accepting `on`/`off`/`yes`/`no`/`true`/`false`/`1`/`0`):

  | Key | Valid values | Default | Description |
  |---|---|---|---|
  | `wifi_5ghz` | `on` \| `off` | `on` | Master Wi-Fi 5 GHz switch (`off` leaves stock) |
  | `wifi_country` | 2 ASCII letters | `JP` | Country code |
  | `wifi_channel` | `0` / `1..13` / `36` / `40` / `44` / `48` | `36` | AP channel (`0` = stock auto) |
  | `shutter_mech_fps` | `6..10` | `10` | Mechanical sequential ceiling (clamped) |
  | `procap_all_lenses` | `on` \| `off` | `on` | ProCap L all-lens |
  | `procap_pre_frames` | `14..32` | `32` | ProCap L/H pre-shutter frames (clamped) |
  | `flash_xsync_320` | `on` \| `off` | `on` | 1/320 s mechanical X-Sync |
  | `flash_comp_5ev` | `on` \| `off` | `on` | ±5.0 EV flash exposure compensation |
  | `flash_fllm3_power` | `on` \| `off` | `off` | FL-LM3 hot-shoe power GPIO restore for older base builds (unneeded on latest) |
  | `focus_stack_all_lenses` | `on` \| `off` | `on` | Focus Stacking all-lens (8 shots) |

---

## 6. Protected Regions (`E144_GUARDS`)

| Guard | Start | End |
|---|---:|---:|
| `BL+F1+F2+NVRAM` | `0x40000000` | `0x40780000` |
| `LowGuard` | `0x41f40000` | `0x42140000` |
| `SOUND` | `0x463c0000` | `0x469e0000` |
| `HighArea` | `0x469e0000` | `0x50000000` |
