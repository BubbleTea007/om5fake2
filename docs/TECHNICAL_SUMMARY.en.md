# Technical Summary: OM-5 Mark II (`E148` v1.1) → OM-5 Mark I (`E144`)

[中文](TECHNICAL_SUMMARY.md) | **English**

This document records the final changes and technical rationale for porting official **OM-5 Mark II (`E148` v1.1)** firmware onto **OM-5 Mark I (`E144`)** hardware.

For exact offsets and patch bytes, see [PATCH_REFERENCE.en.md](PATCH_REFERENCE.en.md).

---

## 1. Porting Strategy & Safety Redlines

The port uses a **minimal-diff** strategy:
- Retain `E148`'s `0x0100` (MN10300 main firmware and RTOS), `0x0101` (resources), `0x0102` (image resources, trailing zeros trimmed only), and `0x0106` (**Linux `5.10.197`** kernel and `brcmfmac v5.15.58` driver).
- Patch only the hardware and companion firmware differences between the two camera bodies.

### Safety Redlines
- **Never modify or overwrite**:
  - `0x40000000..0x40780000` (Bootloader + F1/F2 + NVRAM)
  - `0x463c0000..0x469e0000` (on-camera `SOUND.BIN`)
  - Partition `0x010e` (always omitted to preserve stock `E144`)
- Both `scripts/build_om5fake2.py` and `scripts/verify_container.py` enforce these boundaries and input/output SHA-256 checks.

---

## 2. Six Core Adaptation Modules & Optional Enhancement

### 2.1 Flash Partition & `SOUND.BIN` Window Alignment
- `E144`'s `SOUND.BIN` resides at **`0x463c0000..0x469e0000`**, whereas `E148` defaults to `0x46620000..0x46c40000`.
- Apply **18** four-byte address relocations inside the uncompressed region of `0x0100`:
  - `0x46620000` → `0x463c0000` (5 sites)
  - `0x46c40000` → `0x469e0000` (6 sites)
  - Uncached mirror `0x86620000` → `0x863c0000` (2 sites)
  - Uncached mirror `0x86c40000` → `0x869e0000` (5 sites)
- Trim trailing zero padding from `0x0102`: `0x9fffc0` → `0x73ffc0` (ends at `0x46360000`, leaving a **384 KiB** safety margin before `SOUND.BIN`).

### 2.2 Accelerometer (`acc`) Adaptation
- `E148` expects ST `0x70` (`LSM6DSO/DSV`), while `E144` carries `0x6a` (`LSM6DS3/L`).
- Apply **4** patches inside the uncompressed region of `0x0100`:
  - `WHO_AM_I`: `0x70` → `0x6a` (`0x60064f35`)
  - `CTRL1_XL`: `0x03` → `0x10` (`0x60064f5c`)
  - Polling cycle: `0x1e` (30 ms) → `0x50` (80 ms) (`0x60064e7b`, `0x60064e9c`)

### 2.3 Wi-Fi/BT Power Sequence & `SDIF2` Preservation
- Align power-up/down sequencing with `E144` Type 1MW (`BCM43455`) across **6** sites in `0x61429def..0x6142a04d`:
  - Skip `E148`-specific `clk7` control
  - Control `V38W` / `V18W` / `BT(LPO)` / `WL_REG_ON` in `E144`'s sequence
  - Skip `V18W` toggling in `bt_on` / `bt_off` and change the revision comparison in `bt_off2` from `cmp 3` to `cmp 2`
- **Critical invariant**: `wifi_pwr_on` / `wifi_pwr_off` must retain `E148`'s **`SDIF2` clock 68, reset 10, and pinmux 168..173 (`0x9b8018d0..0x9b801970`) configuration**, or Linux `mn-sdmmc` raises a Data Abort (`0x1406`).

### 2.4 IO Expander (`PER_IOEXP`) Cross-Chip Driver Replacement
Static disassembly confirms the two bodies mount completely different I2C IO expanders on I2C ch 12 (400 kHz):

| Item | `E148` (OM-5 Mk2) | `E144` (OM-5 Mk1) |
|---|---|---|
| Chip | TI `TCA6408A` | ROHM `BU18508` |
| 8-bit address (7-bit) | `0x40` (`0x20`) | **`0x1C` (`0x0E`)** |
| Registers | `0x00=IN`, `0x01=OUT`, `0x02=POL`, `0x03=CFG(0x03)` | `0x04=RESET`, `0x08=INTEN(0x03)`, `0x10=GPI`, `0x11=GPO`, `0x12=WRSEL(0x1C)`, `0x13=XPD(0xFF)` |
| Pin assignments | — | `0=FnLever`, `1=USB`, `2=BT(LPO)`, `3=V38W`, `4=V18W` |

**9** MN10300 patches across `0x6006ecc0..0x6006f9ce` match `E144`'s `BU18508`, ensuring proper Wi-Fi SDIO and Bluetooth power/clock control.

### 2.5 ARM Linux `0x0106` SquashFS Wireless Firmware Adaptation
- **Hybrid firmware rationale**: `E148`'s `Linux 5.10.197` kernel and `brcmfmac v5.15.58` driver require the matching `7.45.265` firmware ABI and `.clm_blob` (from official **Infineon FMAC `release-v5.15.58-2023_0901`**, `cyfmac43455-sdio.{bin,clm_blob}`). Meanwhile, NVRAM (`.txt`) encodes `E144`'s board RF calibration and the `.hcd` patchram targets the `BCM4345C0` ROM, so `cyfmac43455-sdio.txt` and `BCM4345C0_003.001.025.0144.0266.hcd` are extracted from stock `E144`'s initrd.
- Add 2 symlinks to satisfy hardcoded user-space paths in `E148`:
  - `/lib/firmware/cypress/cyfmac43439-sdio.txt -> cyfmac43455-sdio.txt` (used by `isc_olnet` at runtime to patch MAC/region code)
  - `/lib/firmware/CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd -> BCM4345C0_003.001.025.0144.0266.hcd` (hardcoded path passed by `/usr/bin/blebridge` to `bsa_server`)
- Update `HCD_FILE` in `/etc/init.d/wifi` to `BCM4345C0_003.001.025.0144.0266.hcd`.
- **SquashFS repacking invariants**:
  1. Use `squashfs-tools >= 4.5` with LZO compression and 128 KiB block size (`-no-tailends -exports`);
  2. Preserve all **203** static device nodes and **3** special mode/uid overrides via `-all-root -pseudo-override -pf`;
  3. Strip host xattrs so the superblock has `flags=0x00c0` and `xattr_id_table_start=0xffffffffffffffff`;
  4. Align `sub[5].size` (at `part[9]+0x74`) to 4 KiB and keep it within `<= 0x00c8f000`.

### 2.6 Bluetooth `blebridge` Timeout Patch
- **Reason**:
  - `E148`'s `CYW4343A2` `.hcd` is only **`6,768` B (30 commands)**, whereas `E144`'s `BCM4345C0` `.hcd` is **`60,997` B (308 commands, ~10× larger)**.
  - In `oly_ble_mgt_open()`, `E148`'s `usr/bin/blebridge` checks a 100 ms retry limit of **`cmp r3, #9` (10 retries = 1.0 s)** at offset `0xa870`, shorter than `E144`'s **`cmp r3, #49` (50 retries = 5.0 s)** at offset `0x10ac8`.
  - When downloading the `BCM4345C0` `.hcd` over `/dev/ttyS1` exceeds 1.0 s, `blebridge` times out early and invokes `oly_ble_bsa_server_cont(2)` (`kill -TERM` + removes the PID file), leaving Bluetooth undiscoverable, hanging disconnect, blinking the BT icon, and preventing power-switch shutdown.
- **Change**: Patch **4 bytes** of ARM code (`/usr/bin/blebridge @ 0xa870`): `090053e3` → `310053e3` (`cmp r3, #49`), restoring `E144`'s 5.0 s retry window.

### 2.7 Optional Firmware Enhancement `--enhanced`: Wi-Fi 5 GHz / 802.11ac VHT80 Unlock (off by default)
- **Hardware prerequisite (OM-5 Mark I / E144 only)**: this enhancement works because the module fitted to the E144 body — **Murata Type 1MW / Infineon CYW43455 (BCM43455)** — itself supports dual-band 5 GHz and 802.11ac; the E144 NVRAM also contains dual-band 1×1 80 MHz RF parameters such as `aa2g=1`/`aa5g=1`, `rxchain=1`/`txchain=1`, `mcsbw805g*`, and `btc_mode=1`. By contrast, **OM-5 Mark II (E148) hardware uses Murata Type 1YN / CYW43439, which supports only 2.4 GHz 802.11n and has no 5 GHz RF front-end; this enhancement therefore applies only to E148 firmware ported to E144 hardware, not to E148 hardware, and is not guaranteed on other hardware**.

| Body | Wireless module / chip | Wi-Fi hardware capability |
|---|---|---|
| OM-5 Mark I (E144) | Murata Type 1MW / Infineon CYW43455 (BCM43455) | Dual-band 2.4/5 GHz, 802.11a/b/g/n/ac, 1×1 SISO, 20/40/80 MHz, up to 433.3 Mbps PHY |
| OM-5 Mark II (E148) | Murata Type 1YN / CYW43439 | 2.4 GHz only, 802.11b/g/n; no 5 GHz RF; this enhancement does not apply |

- **Background**: E148's `isc_olnet` already contains a complete 5 GHz hostapd generator: when the AP channel is `> 14`, `ap_conf_add_channel` emits `ieee80211d=1`, `ieee80211h=1`, `country_code=JP`, `hw_mode=a`, `channel=%d`, `vht_oper_chwidth=1`, `vht_oper_centr_freq_seg0_idx=%d`; `ap_conf_add_misc` appends `ht_capab=[HT40-][HT40+][SHORT-GI-20][SHORT-GI-40]` and `vht_capab=[SHORT-GI-80]`; `ap_conf_add_if` unconditionally writes `ieee80211n=1`/`ieee80211ac=1`/`wmm_enabled=1`.
- **Root cause of the stock 2.4 GHz-only behavior**:
  1. The main firmware's 352-byte Wi-Fi config sets `channel=0`, so `isc_olnet` runs `/usr/bin/wl_test ch_sel` and uses its **process exit status** as the AP channel; stock `wl_test` only scans and selects among 2.4 GHz channels 1/6/11.
  2. The main firmware config's `ccode=XZ` / `regrev=0` is appended to NVRAM by the stock `ol_wifi_nvram_country_set()` (in the writable overlay layer, not Flash); with the 43455 CLM, `XZ` leaves 5 GHz channels `Restricted, Passive`, so firmware rejects AP startup: `brcmf_cfg80211_start_ap: SET SSID error (-52)` → `AP-DISABLED`.
- **Changes (`0x0106` SquashFS only, off by default; future enhancements belong under `--enhanced`)**:
  1. The original `/usr/bin/wl_test` is preserved as `/usr/bin/wl_test.orig`; `/usr/bin/wl_test` becomes a `0755` shell wrapper. On `ch_sel` it runs `wl down/up`, filters channels 36/40/44/48 via `wl chan_info` for active (`A Band`, not `Restricted/Passive`) ones, runs `wl scan -c ...`, counts APs from `wl scanresults`, and returns the least crowded channel as its exit status; if no usable 5 GHz channel exists or the scan fails, it falls back with `exec /usr/bin/wl_test.orig ch_sel` to the stock 2.4 GHz 1/6/11 logic. All other arguments are passed through to `wl_test.orig`.
  2. Two equal-length `fprintf` format-string patches in `/usr/bin/isc_olnet`: at `0xf860`, `ccode=%s\r\n` → `ccode=JP\r\n`; at `0xf86c`, `regrev=%d\r\n` → `regrev=0\r\n`. Runtime NVRAM writes are thus fixed to `JP/0`, matching the hostapd template's existing `country_code=JP`.
- **Real-hardware verification (E144)**: NVRAM tail shows `ccode=JP` / `regrev=0`; `wl chan_info` shows 36/40/44/48 as `A Band` (not `Restricted/Passive`); `/etc/hostapd.conf` contains `hw_mode=a`, `channel=36`, `ieee80211ac=1`, `vht_oper_chwidth=1`, `vht_oper_centr_freq_seg0_idx=42`, `vht_capab=[SHORT-GI-80]`; logs show `AP-ENABLED` with no `SET SSID error (-52)`; phone connection and OI.Share control work.
- **Notes & limits**:
  - The regulatory domain is fixed to `JP` and automatic selection only uses non-DFS 36/40/44/48; these are usable in most regions, but indoor-use/TX-power compliance differs by country — regional configuration is recommended before release.
  - The rootfs ships no signed `regulatory.db`, so the kernel logs `cfg80211: failed to load regulatory.db`; this does not affect the current brcmfmac custom regdomain + firmware NVRAM `ccode=JP` path.
  - `AP-ENABLED` appears about 8 seconds after hostapd starts because of the `HT_SCAN` phase.
  - The OI.Share full-size image download stall is still under investigation (connection, control, and viewing work; need to distinguish lighttpd/`isc_file`/FastCGI file service vs bulk-link issue).

---

## 3. Hardware Differences Overview & Future Research Directions

| Category | Module | Notes |
|---|---|---|
| Adapted | Flash `SOUND.BIN` window | 18 address relocations + `0x0102` trim (384 KiB margin) |
| Adapted | Accelerometer (`acc`) | ST `LSM6DSO/DSV 0x70` → `LSM6DS3/L 0x6a` (4 sites) |
| Adapted | Wi-Fi/BT power & `SDIF2` | Aligned to `E144` sequence while keeping `E148` `SDIF2` config (6 sites) |
| Adapted | IO expander (`PER_IOEXP`) | TI `TCA6408A (0x40)` → ROHM `BU18508 (0x1C)` (9 sites) |
| Adapted | ARM wireless firmware & `blebridge` | Infineon `v5.15.58` + `E144` NVRAM/`.hcd` + 2 symlinks + `blebridge` 5.0 s timeout |
| Shared / Compatible | Linux kernel / DTB / driver | `Linux 5.10.197`, DTB, and `brcmfmac v5.15.58` reused directly |
| Shared / Compatible | USB-C / PD software stack | Both generations share the TruePic IX / OM-1 family `PC_PD_COM` / `USB_PD` framework |
| Optional (`--enhanced`) | Wi-Fi 5 GHz / 802.11ac VHT80 | Dynamic selection 36/40/44/48 (2.4 GHz fallback) + `isc_olnet` NVRAM `ccode=JP/regrev=0` (`0x0106` only; E144 Type 1MW / 43455 hardware only; region/compliance and download notes in 2.7) |
| Open / Future Work | `Micro-USB` vs `USB-C` | Charging, power delivery, and MTP/PTP edge cases without a physical PD controller |
| Open / Future Work | Physical `CP` button mapping | `E144` lacks a dedicated `CP` button; key-table and custom Fn mapping can be audited further |
| Open / Future Work | Sensor calibration & battery life | Electronic level accuracy/axes, high-speed bursts, and long-term BT sleep/wake power draw |
| Open / Future Work | Future releases & ecosystem | Relocation to future `E148` v1.2+ updates and integration with community tools such as `omkit` |

- `scripts/build_om5fake2.py` **produces a clean release build by default** (no diagnostic logging scripts; `--enhanced` is also off by default). For further ARM Linux or wireless research, pass `--diag` to write `C:/ARMS99.TXT` (`uname`/`lsmod`/directories/`dmesg`) and `C:/ARMBOOT.TXT` (`ps`/`ifconfig`/`hostapd_cli`/`hostapd.conf`/`wl_test.log`/`wl chan_info`/`wl status`/NVRAM tail/`dmesg` tail/`ble.log`/`syslog`).
