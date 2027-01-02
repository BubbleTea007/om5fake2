# Patch Reference: Exact Details & Parameters

[中文](PATCH_REFERENCE.md) | **English**

Exact addresses, offsets, patch bytes, container/SquashFS parameters, and SHA-256 checksums for the descrambled payload of official **`OLY_E_148_1100_0000_0000.BIN`** (SHA-256 `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637`).  
For motivation and rationale, see [TECHNICAL_SUMMARY.en.md](TECHNICAL_SUMMARY.en.md).

---

## 1. Flash Partition Layout & Container Header

| Flags | `E148 v1.1` Load Range (Length) | `E144 v1.2` Load Range (Length) | `om5fake2` Output |
|---|---|---|---|
| `0x0100` | `0x40780000..0x41f40000` (`0x17bffc0`) | `0x40780000..0x41f40000` (`0x17bffc0`) | `E148` + 37 MN10300 patches (`ver=0x1100` locked; `--enhanced` adds §2.5) |
| `0x0101` | `0x42140000..0x42d40000` (`0xbfffc0`) | `0x42140000..0x42ea0000` (`0xd5ffc0`) | Unmodified `E148` |
| `0x0106` | `0x42d40000..0x455e0000` (`0x289ffc0`) | `0x42ea0000..0x45a40000` (`0x2b9ffc0`) | `E148` + repacked `part[9]` SquashFS (clean, no 5 GHz patches) |
| `0x0102` | `0x45c20000..0x46620000` (`0x9fffc0`) | `0x45cc0000..0x463c0000` (`0x6fffc0`) | `E148` trimmed to `0x45c20000..0x46360000` (`0x73ffc0`) |
| `0x010e` | `load=0x00000000` (`0x3ffc0`) | `load=0x00000000` (`0x3ffc0`) | **Always omitted** |

- End addresses equal `load + len + 64` (32 B header + 32 B trailer).
- Default container header values: `model=0x1440` (`--model 1480` for `OL_SALES/`), `--file-ver 9999`, `0x0100 ver=0x1100`.

---

## 2. `0x0100` MN10300 Main Firmware Patches (37 sites)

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

### 2.5 Optional `--enhanced`: OMKit Loader Patches (4 sites, 363 B)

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

### 5.1 `WIFI5G.OMX`

Source lives in [extensions/wifi5g/](../extensions/wifi5g/), built with OMKit's `tools/mkmod.py --ext` as a third-party platform extension:

- **Platform tag / API level**: `om5m2 fw1100`, extension API level `1` (`OMX_THIRD_PARTY` set)
- **File size / SHA-256 (v1.0 release)**: `1,696` B / `4f37bc1da6351a38d298f85fb3f732cf4cfc12a99fb0762acce12437437abc12`
- **Declared claims (`res/claims.txt`)**:
  - `word 0x615352c4 0x00005a58` — `ccode` literal `"XZ\0\0"` (copied by `0x6142b6d4` to `0xa277bae5`)
  - `jump 0x6142b606 fc 8f 94 bb 77 a2` — AP channel store `movhu d3, (0xa277bb94)`, returns to `0x6142b60c` (`hookcheck.py rc=0`, 6 B within one 16 B icache line)
  - `memory 8192`
- **Runtime behavior**:
  - `wifi5g_select_ch(d3)` returns the configured channel when `channel != 0` and AP mode applies (`*(u32 *)0xa277bac8` is `2` or `5`, or stock `d3 == 0`);
  - With `channel >= 35`, stock `0x6142a87c` automatically sets the 5 GHz band flag `*(u8 *)0xa277bb99 = 1`; with `channel != 0`, stock `isc_olnet` skips `/usr/bin/wl_test ch_sel` and generates 802.11ac VHT80 (`seg0=42`) `hostapd.conf` natively.
- **`OMKIT.INI` keys**:
  - `[extensions]` `WIFI5G = on`
  - `[WIFI5G]` `ccode = JP` (2 ASCII letters, default `JP`)
  - `[WIFI5G]` `channel = 36` (`0` / `1..13` / `36` / `40` / `44` / `48`, default `36`)

### 5.2 `SHUTTER.OMX`

Source lives in [extensions/shutter/](../extensions/shutter/), built with OMKit's `tools/mkmod.py --ext` as a third-party platform extension:

- **Platform tag / API level**: `om5m2 fw1100`, extension API level `1` (`OMX_THIRD_PARTY` set)
- **File size / SHA-256 (v1.0 release)**: `2,340` B / `c38b42b243f7da5422ba753ee6d42e3129895868fda5cf54740023405c2b1d21`
- **Declared claims (`res/claims.txt`, 7 sites)**:
  - `word 0x6050fc0c 0x6050c22a` / `word 0x6050fc14 0x0002000c` — `id=428` (mechanical sequential fps) values ptr and `elem_size=2, byte_len` (stock `[10..60]` 12 B → up to `[10..100]` 20 B)
  - `word 0x60515508 0x6050d9fc` / `word 0x60515510 0x0002001e` — `id=1191` (ProCap L pre-shutter) values ptr and `elem_size=2, byte_len` (stock `[0..14]` 30 B → up to `[0..32]` 66 B)
  - `word 0x6051551c 0x6050da1a` / `word 0x60515524 0x0002001e` — `id=1192` (ProCap H pre-shutter) values ptr and `elem_size=2, byte_len` (stock `[0..14]` 30 B → up to `[0..32]` 66 B)
  - `jump 0x60d07227 08 fa 25 d8 02 f0 f1` — ProCap L lens whitelist `clr d2; mov (728,a1),a1; calls (a1)`, returns to `0x60d0722e` with `d0 = 1` (`hookcheck.py rc=0`, 7 B within one 16 B icache line `0x60d07220..0x60d0722f`)
  - `memory 8192`
- **Runtime behavior**:
  - `0x602c4b04..0x602c4b22` automatically promotes `burst_mode` from `1` (Seq L) to `2` (Seq H) when `target_fps >= 90` or `0` (max `100` from `0x602c6201`);
  - When `procap_all_lens` is enabled, a post-commit tail-call to `0x60d07213` refreshes `id=1432` (`MODE_ZERO_TIME_LAG_ENABLED_LENS`) immediately on boot;
  - `zero_time_buffering_queue` (`0x620d0d80`) allocates `33` slots, and `0x602b894f` clamps dynamically per frame via `0x602bc5e0()`.
- **`OMKIT.INI` keys**:
  - `[extensions]` `SHUTTER = on`
  - `[SHUTTER]` `mech_fps = 10` (`6..10`, clamped if out of range)
  - `[SHUTTER]` `procap_all_lens = 1` (`0` | `1`)
  - `[SHUTTER]` `procap_pre = 32` (`14..32`, clamped if out of range)

---

## 6. Protected Regions (`E144_GUARDS`)

| Guard | Start | End |
|---|---:|---:|
| `BL+F1+F2+NVRAM` | `0x40000000` | `0x40780000` |
| `LowGuard` | `0x41f40000` | `0x42140000` |
| `SOUND` | `0x463c0000` | `0x469e0000` |
| `HighArea` | `0x469e0000` | `0x50000000` |
