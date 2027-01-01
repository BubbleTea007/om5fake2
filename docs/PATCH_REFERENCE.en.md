# Exact Patch Reference & Partition Map

[中文](PATCH_REFERENCE.md) | **English**

All offsets and bytes below refer to the descrambled payload of official **`OLY_E_148_1100_0000_0000.BIN`** (SHA-256 `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637`).

---

## 1. Flash Partition Layout Comparison (`E148 v1.1` vs `E144 v1.2` vs `om5fake2`)

| Flags | `E148 v1.1` Load Range (Length) | `E144 v1.2` Load Range (Length) | `om5fake2` Handling |
|---|---|---|---|
| `0x0100` | `0x40780000..0x41f40000` (`0x17bffc0`) | `0x40780000..0x41f40000` (`0x17bffc0`) | `E148` + 37 MN10300 patches |
| `0x0101` | `0x42140000..0x42d40000` (`0xbfffc0`) | `0x42140000..0x42ea0000` (`0xd5ffc0`) | Unmodified `E148` |
| `0x0106` | `0x42d40000..0x455e0000` (`0x289ffc0`) | `0x42ea0000..0x45a40000` (`0x2b9ffc0`) | `E148` + repacked `part[9]` SquashFS (with `--enhanced`, also the 4.5 `wl_test` / `isc_olnet` patches) |
| `0x0102` | `0x45c20000..0x46620000` (`0x9fffc0`) | `0x45cc0000..0x463c0000` (`0x6fffc0`) | `E148` trimmed to `0x45c20000..0x46360000` (`0x73ffc0`) |
| `0x010e` | `load=0x00000000` (`0x3ffc0`) | `load=0x00000000` (`0x3ffc0`) | **Always omitted** (preserve stock `E144`) |

> Note: End addresses include the 64-byte container header + trailer (`load + len + 64`). `LowGuard` sits at `0x41f40000..0x42140000` between `0x0100` and `0x0101`; `SOUND.BIN` sits at `0x463c0000..0x469e0000` after `0x0102`.

---

## 2. `0x0100` MN10300 Main Firmware Patches (37 sites, all uncompressed)

RAM base: `BASE_RAM = 0x60021020`, file offset: `offset = va - BASE_RAM`.  
Compressed ranges (never touched): `[0x825fe0, 0xc87000)`, `[0xc9d7e0, 0x1284000)`.

### 2.1 Accelerometer Adaptation (4 sites)

> **Relocation anchors & logic**: `ACC_MAIN` is at `0x60064deb` and `ACC_PROBE` is at `0x60064f1a` (I2C ch 10, device `0x6b`). The probe reads `WHO_AM_I (reg 0x0f)` and writes `CTRL1_XL (reg 0x10)`. Sensor reads from `reg 0x20` (14 bytes: `OUT_TEMP + OUTX/Y/Z`) are identical on both bodies.

| Name | VA | Offset | Before | After | Description |
|---|---:|---:|---|---|---|
| `acc_who_am_i_0x6a` | `0x60064f35` | `0x43f15` | `70` | `6a` | Change `WHO_AM_I` check to `LSM6DS3/L` |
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

> **Relocation anchors & logic**: Locate these functions around the `SDIF2` pinmux registers `0x9b8018d0..0x9b801970`. `wifi_pwr_on` skips `E148`'s `clk7`, asserts `V38W` (bit 3) → `V18W` (bit 4) → `BT(LPO)` (bit 2) → `WL_REG_ON` in `E144` order, and **keeps `E148`'s `SDIF2` clock 68 / reset 10 / pinmux 168..173 setup**. `wifi_pwr_off` reverses the power sequence and resets/disables `SDIF2`; `bt_on` / `bt_off` skip `V18W`.

| Name | VA | Offset | Length | Description |
|---|---:|---:|---:|---|
| `wifi_clk7_noop` | `0x61429def` | `0x1408dcf` | 24 B | Skip `clk7` control, pad remaining bytes with `0xcb` NOP |
| `wifi_pwr_on` | `0x61429e1b` | `0x1408dfb` | 150 B | `E144` power-on order + retain `E148` `SDIF2` clock 68 / reset 10 / pinmux 168..173 |
| `wifi_pwr_off` | `0x61429edb` | `0x1408ebb` | 161 B | `E144` power-off order + `SDIF2` pinmux/pull-down clears (`0x9b8018d0..1970`, `0x9b8018cc..196c`) + reset/clock gate |
| `bt_on_skip_v18w` | `0x61429fef` | `0x1408fcf` | 13 B | Skip asserting `V18W` (`0xcb` NOPs) |
| `bt_off_skip_v18w` | `0x6142a02c` | `0x140900c` | 12 B | Skip deasserting `V18W` (`0xcb` NOPs) |
| `bt_off_rev_cmp2` | `0x6142a04d` | `0x140902d` | 2 B | `a003` → `a002` |

### 2.4 `PER_IOEXP` IO Expander Replacement (9 sites)

> **Relocation anchors & logic**: Inside the I2C ch 12 (400 kHz) driver. Replaces TI `TCA6408A` (8-bit `0x40`, regs `0x00=IN, 0x01=OUT, 0x02=POL, 0x03=CFG`) with ROHM `BU18508` (8-bit `0x1C`, regs `0x04=RESET, 0x08=INTEN, 0x10=GPI, 0x11=GPO, 0x12=WRSEL(0x1C), 0x13=XPD(0xFF)`). Pin map: `0=FnLever, 1=USB, 2=BT(LPO), 3=V38W, 4=V18W`.

| Name | VA | Offset | Length | Description |
|---|---:|---:|---:|---|
| `ioexp_addr_0x1c` | `0x6006f9ce` | `0x4e9ae` | 2 B | `8040` → `801c` (8-bit I2C address) |
| `ioexp_check_reg_0x12` | `0x6006e9c8` | `0x4d9a8` | 2 B | `8003` → `8012` (read `WRSEL`) |
| `ioexp_check_cmp_0x1c` | `0x6006ea6d` | `0x4da4d` | 2 B | `a503` → `a51c` (compare `WRSEL == 0x1c`) |
| `ioexp_hw_init` | `0x6006ea86` | `0x4da66` | 51 B | Write `WRSEL(0x12)=0x1C`, `XPD(0x13)=0xFF` |
| `ioexp_poll_regs` | `0x6006f3f3` | `0x4e3d3` | 119 B | Poll `INTEN(0x08)`, `GPI(0x10)`, `GPO(0x11)` |
| `ioexp_async_read` | `0x6006edbc` | `0x4dd9c` | 14 B | Async read `0x10`/`0x11` |
| `ioexp_write_gpo` | `0x6006ee0a` | `0x4ddea` | 55 B | Write `GPO(0x11)` (preserving bit0/1) |
| `ioexp_input_irq` | `0x6006ef41` | `0x4df21` | 13 B | IRQ read `GPI(0x10)` |
| `ioexp_sleep_inten` | `0x6006ecc0` | `0x4dca0` | 75 B | Scan `wake_list` (`0x1223` FnLever → bit 0, `0x0400` USB → bit 1) to write `INTEN(0x08)` (`0x02` on power-off, `0x03` on sleep; matches `E144 0x6006dde3`) |

For exact byte sequences, see `E148_MAIN_PATCHES` in [scripts/build_om5fake2.py](../scripts/build_om5fake2.py).

---

## 3. `0x0102` Trim Geometry

- Original length: `0x9fffc0` (load base `0x45c20000`)
- Trimmed length: `0x73ffc0` (verified `[0x73ffc0, 0x9fffc0)` is all `0x00`)
- Container end address: `0x45c20000 + 0x73ffc0 + 0x40 = 0x46360000`
- Margin before `SOUND.BIN` (`0x463c0000`): `0x60000` (384 KiB)

---

## 4. `0x0106` Partition & ARM SquashFS Patches

### 4.1 `part[9]` Sub-table & SquashFS Geometry

`part[9]` starts at offset `0x18fffe0` inside the descrambled `E148 0x0106` payload (Flash address `0x44640000`, total length `0x00efffc0`):

| Entry | Table Offset (rel. `part[9]`) | Flash Address | Original Length | Purpose |
|---|---|---:|---:|---|
| `sub[0]` | `+0x20` | `0x44640800` | `0x800` | Boot metadata |
| `sub[1]` | `+0x30` | `0x44641000` | `0x12000` | Secondary boot / stub |
| `sub[2]` | `+0x40` | `0x44653000` | `0x800` | Header / parameter table |
| `sub[3]` | `+0x50` | `0x44653800` | `0x25b800` | ARM Linux `5.10.197` `zImage` |
| `sub[4]` | `+0x60` | `0x448af000` | `0x1000` | Device Tree Blob (DTB) |
| `sub[5]` | `+0x70` | `0x448b0000` | `0x8bd000` (orig) | SquashFS rootfs (offset `part[9]+0x270000 = 0x1b6ffe0`) |

- `sub[5].size` is stored at `0x18fffe0 + 0x74` (4 KiB aligned), maximum allowed aligned length: `0x00c8f000` (leaving a `0x1000` boundary).
- SquashFS parameters: `version 4.0`, `lzo`, `-b 131072`, `-no-tailends`, `-exports`, `flags=0x00c0`, `xattr_id_table_start=0xffffffffffffffff`, 203 device nodes, and 3 mode/uid overrides.
- Gzipped cpio initrd offset inside `E144 v1.2` `0x0106`: `0x1ED1FE0`. The build script automatically extracts:
  - `lib/firmware/bcm943455wlsagb_Type1MW_Common_MP_olympus.txt`
  - `lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd`

### 4.2 `usr/bin/blebridge` Patch

| Offset | Before | After | Description |
|---:|---|---|---|
| `0xa870` | `090053e3` (`cmp r3, #9`) | `310053e3` (`cmp r3, #49`) | Restores `oly_ble_mgt_open()` retry limit from 10 (1.0 s) to 50 (5.0 s), matching `E144` `0x10ac8`; post-patch SHA-256 `f8ca1a877de06612c8352478ca45d80958f83b4e44a72ca5342834a96714a696` |

### 4.3 Wireless Firmware Files & Symlinks

| Path | Type | Size / Target | SHA-256 |
|---|---|---|---|
| `/lib/firmware/cypress/cyfmac43455-sdio.bin` | File `0644` | `609,309` B | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| `/lib/firmware/cypress/cyfmac43455-sdio.clm_blob` | File `0644` | `4,733` B | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |
| `/lib/firmware/cypress/cyfmac43455-sdio.txt` | File `0644` | `2,560` B | `c3a6aa0f1df27f43b4eaedf7fbccf1842c08d235771f81f1cfdfca2fac3ebe5b` |
| `/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd` | File `0644` | `60,997` B | `ba1c2e419bf5a75ce6884cd0275fdc7025648bb7f33e139ea1655d3396b2aab7` |
| `/lib/firmware/cypress/cyfmac43439-sdio.txt` | Symlink | `cyfmac43455-sdio.txt` | — |
| `/lib/firmware/CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd` | Symlink | `BCM4345C0_003.001.025.0144.0266.hcd` | — |

### 4.4 `/etc/init.d/wifi` & `/etc/init.d/S99oly`
- Default clean mode:
  - `/etc/init.d/S99oly`: unmodified stock script.
  - `/etc/init.d/wifi`: only updates `HCD_FILE` to `/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd`, keeping stock `bsa_server` (`-b` and `-all=0`) and `blebridge` launch options.
- `--diag` mode (optional):
  - Appends `C:/ARMS99.TXT` output in `S99oly`.
  - Redirects `blebridge` to `/tmp/ble.log` and writes `C:/ARMBOOT.TXT` at `+8s` in `wifi`; the latter additionally captures `/etc/hostapd.conf`, hostapd PID/run state, `wl_test*` and `/tmp/wl_test.log`, `wl status/chan_info/bss`, NVRAM tail, `/proc/net/wireless`, and `dmesg` tail.

### 4.5 Optional Firmware Enhancement `--enhanced`: Wi-Fi 5 GHz Patches (off by default)

> Effective only with `--enhanced`; the 37 `0x0100` main-firmware patches and `0x0102`/`0x010e` are untouched, and default builds keep stock behavior.  
> **Hardware prerequisite**: this patch applies only to the **OM-5 Mark I (E144)** with its Murata Type 1MW / Infineon CYW43455 dual-band 802.11ac module (2.4/5 GHz, 1×1, 20/40/80 MHz, up to 433.3 Mbps PHY). **OM-5 Mark II (E148)** hardware uses Murata Type 1YN / CYW43439 (2.4 GHz 802.11n only, no 5 GHz RF) and is **not** supported.

#### 4.5.1 `/usr/bin/wl_test` Dynamic Channel-Selection Wrapper

- The original `/usr/bin/wl_test` (ELF 32-bit ARM PIE, `9,516` B, SHA-256 `0536ab417a91bb600aa92f0b1852e16ad8ce7b7139fe473c3e4b320f76d0b19b`) is renamed to `/usr/bin/wl_test.orig` (`0755`).
- `/usr/bin/wl_test` becomes a `0755` shell script:
  1. On `ch_sel`, runs `wl down` / `wl up`;
  2. Uses `wl chan_info` to filter active (`A Band`, not `Restricted/Passive`) channels among 36/40/44/48;
  3. Runs `wl scan -c <list>`, waits 1 second, counts APs per channel from `wl scanresults`, and returns the least crowded channel via the **process exit status** expected by `isc_olnet`;
  4. If no usable 5 GHz channel exists or the scan fails, executes `exec /usr/bin/wl_test.orig ch_sel` to fall back to stock 2.4 GHz 1/6/11 logic;
  5. Passes all other arguments through to `wl_test.orig`.
- Script SHA-256: clean `5b72c92fa17eef988b26667486595fe47caf54c3a60f0579701984714b57aba1`; `--diag` variant (with `log()` to `/tmp/wl_test.log`) `5699a23be4e2fee89e994fcac5945f767ca806852efbaa344c7e3cf2a722e754`.

#### 4.5.2 `/usr/bin/isc_olnet` NVRAM Region-Code Patches

| Offset | Before | After | Description |
|---:|---|---|---|
| `0x0f860` | `63636f64653d25730d0a0000` (`ccode=%s\r\n\0\0`) | `63636f64653d4a500d0a0000` (`ccode=JP\r\n\0\0`) | `ol_wifi_nvram_country_set()` now always writes `ccode=JP` |
| `0x0f86c` | `7265677265763d25640d0a00` (`regrev=%d\r\n\0`) | `7265677265763d300d0a0000` (`regrev=0\r\n\0\0`) | Always writes `regrev=0` (same value as the original main firmware) |

- Patched `/usr/bin/isc_olnet` SHA-256: `ecc2bddd87dccb1742e072c00ad3962c4296ee0b27af039c2a6e1f00874d4539`.
- `isc_olnet` then takes its stock 5 GHz branch and generates `/etc/hostapd.conf` with key entries: `interface=wlan0`, `driver=nl80211`, `ieee80211n=1`, `ieee80211ac=1`, `wmm_enabled=1`, `ieee80211d=1`, `ieee80211h=1`, `country_code=JP`, `hw_mode=a`, `channel=<36|40|44|48>`, `vht_oper_chwidth=1`, `vht_oper_centr_freq_seg0_idx=42`, `ht_capab=[HT40-][HT40+][SHORT-GI-20][SHORT-GI-40]`, `vht_capab=[SHORT-GI-80]`.
- `build_manifest.json` records `enhanced_enabled` at top level and script/ELF/`isc_olnet` hashes plus before/after hex under `squashfs_repack.wifi_5g`.

---

## 5. Protected Regions (`E144_GUARDS`)

| Guard | Start | End |
|---|---:|---:|
| `BL+F1+F2+NVRAM` | `0x40000000` | `0x40780000` |
| `LowGuard` | `0x41f40000` | `0x42140000` |
| `SOUND` | `0x463c0000` | `0x469e0000` |
| `HighArea` | `0x469e0000` | `0x50000000` |
