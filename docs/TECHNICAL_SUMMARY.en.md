# Technical Summary: Motivation & Rationale

[中文](TECHNICAL_SUMMARY.md) | **English**

This document explains the **motivation, root cause, and design trade-offs** behind every change in the **OM-5 Mark II (`E148` v1.1)** → **OM-5 Mark I (`E144`)** port.  
For exact addresses, offsets, patch bytes, SquashFS parameters, and SHA-256 checksums, see [PATCH_REFERENCE.en.md](PATCH_REFERENCE.en.md).

---

## 1. Porting Strategy, Safety Redlines & Version Policy

- **Minimal-diff**: Keep `E148`'s main program and RTOS (`0x0100`), resources (`0x0101`), image resources (`0x0102`), and ARM `Linux 5.10.197` + `brcmfmac v5.15.58` (`0x0106`) intact, patching only verified hardware and companion-firmware differences to minimize regressions.
- **Three safety redlines**:
  - Never touch `0x40000000..0x40780000` (Bootloader + F1/F2 + NVRAM): keeps the stock `E144` Bootloader and calibration intact so one-step rollback via `OK` + power on always remains available.
  - Never overwrite `0x463c0000..0x469e0000` (`SOUND.BIN`): avoids corrupting on-camera sound data.
  - Always omit `0x010e`: preserves stock `E144` contents rather than blindly overwriting across bodies.
- **Lock internal version to `0x1100` (`Version 1.1`)**:
  - The stock `E144` Bootloader (`DCOLYMP/E144????.BIN`) validates `model == 0x1440` and block checksums, and **does not check** the `+16` `ver` header field.
  - The in-camera menu updater (`OL_SALES/E148????.BIN`, `FIRMUP_SRV`) compares only the 4-hex-digit **filename** version (e.g., `9999`) against the running version and likewise **does not check** the internal `ver` field.
  - Locking internal `0x0100 ver` to `0x1100` (`1.1`) while using `--file-ver 9999` in the filename avoids bumping fake minor versions and keeps camera menus, EXIF, and tools like `omkit` reporting a clean `1.1`.

---

## 2. Core Adaptations — Motivation & Rationale

### 2.1 Flash `SOUND.BIN` Window Alignment & `0x0102` Trim
- **Problem**: `E144` places `SOUND.BIN` at `0x463c0000..0x469e0000`, whereas `E148` expects `0x46620000..0x46c40000`; additionally, `E148`'s `0x0102` (`0x45c20000..0x46620000`) overlaps `E144`'s `SOUND.BIN`.
- **Rationale**: Relocate all 18 sound-window references (and uncached mirrors) in `0x0100` to `E144`'s layout, and trim pure trailing zero padding from `0x0102` to leave a safe margin before `SOUND.BIN` without modifying any image asset.

### 2.2 Accelerometer (`acc`) Adaptation
- **Problem**: `E148` probes ST `LSM6DSO/DSV` (`WHO_AM_I = 0x70`), while `E144` carries ST `LSM6DS3/L` (`WHO_AM_I = 0x6a`). Without adjustment, probing fails and breaks accelerometer-dependent features such as the electronic level.
- **Rationale**: Both sensors share identical data-register layouts starting at `reg 0x20` (14 bytes), so updating only `WHO_AM_I`, `CTRL1_XL`, and the polling interval cleanly reuses `E148`'s driver logic.

### 2.3 Wi-Fi/BT Power Sequence, `SDIF2` Preservation & Leakage Prevention
- **Problem**: `E148` (Murata Type 1YN / CYW43439) and `E144` (Murata Type 1MW / CYW43455) differ in power-rail sequencing and `clk7`/`V18W` handling.
- **Rationale**:
  - Align power-up/down order to `E144` (skip `clk7`, sequence `V38W`/`V18W`/`BT(LPO)`/`WL_REG_ON`, skip `V18W` toggling in `bt_on`/`bt_off`, and adjust the revision check).
  - **Retain `E148`'s `SDIF2` clock, reset, and pinmux setup**: reverting these triggers a Linux `mn-sdmmc` Data Abort (`0x1406`).
  - **Clear `SDIF2` pinmux and pull-down registers in `wifi_pwr_off`**: ensures SDIO lines are cleanly quiesced on wireless off and system power-off, working alongside the `PER_IOEXP` fix to prevent standby leakage.

### 2.4 IO Expander (`PER_IOEXP`) Replacement & Wake Mask
- **Problem**: The two bodies mount completely different I2C IO expanders on I2C ch 12 with incompatible addresses and register maps:

  | Item | `E148` (OM-5 Mk2) | `E144` (OM-5 Mk1) |
  |---|---|---|
  | Chip | TI `TCA6408A` | ROHM `BU18508` |
  | 8-bit address (7-bit) | `0x40` (`0x20`) | `0x1C` (`0x0E`) |
  | Role | Switch/USB wake & wireless power | `0=FnLever`, `1=USB`, `2=BT(LPO)`, `3=V38W`, `4=V18W` |

- **Rationale**: Every `PER_IOEXP` path (address, probe, init, polling, async read, GPO write, IRQ read) must target `BU18508` so Wi-Fi/BT power rails and switch signals operate properly.
- **Standby drain root cause**: `ioexp_sleep_inten` must follow stock `E144`'s `wake_list` scan (arming only USB wake `0x02` on power-off, and both FnLever + USB `0x03` on sleep). Unconditionally writing `0x03` left FnLever wake armed after power-off, causing overnight battery drain.

### 2.5 ARM Linux `0x0106` Wireless Firmware & Deferred `mn-sdmmc`
- **Hybrid firmware rationale**:
  - Keeping `E148`'s `Linux 5.10.197` kernel and `brcmfmac v5.15.58` requires the matching `7.45.265` firmware ABI and `.clm_blob` from official [Infineon/ifx-linux-firmware](https://github.com/Infineon/ifx-linux-firmware/tree/release-v5.15.58-2023_0901) (`release-v5.15.58-2023_0901`, `cyfmac43455-sdio.{bin,clm_blob}`).
  - Board RF calibration NVRAM (`.txt`) and Bluetooth patchram (`.hcd`) are bound to `E144`'s antenna/RF design and `BCM4345C0` ROM, so they must be extracted from stock `E144`'s initrd.
- **Symlink rationale**: `E148` user-space binaries hardcode `cyfmac43439-sdio.txt` (`isc_olnet` runtime MAC/region patching) and `CYW4343A2...hcd` (`blebridge` invoking `bsa_server`). Relative symlinks satisfy both paths without binary-patching those components.
- **SquashFS repacking rationale**: The kernel and init scripts depend on exact static device nodes, mode/uid overrides, xattr-free LZO superblock format, and a 4 KiB-aligned `sub[5].size`; breaking any invariant prevents mounting or breaks device nodes.
- **Deferred `mn-sdmmc` rationale (fixes first-connect Wi-Fi timeout)**:
  - On `E144`, `WL_REG_ON=0` at boot. Preloading `modprobe mn-sdmmc` in `/etc/init.d/wifi` scans an unpowered SDIO slot and leaves the module resident with no polling.
  - On the first Wi-Fi connect after `WL_ON` raises `WL_REG_ON=1`, `isc_olnet`'s `Load_FMAC_Module()` runs `insmod mn-sdmmc.ko`, which silently fails with `-EEXIST` without re-probing, stalling with `get_mac - 19` for ~22 s (until disconnect runs `rmmod`, allowing the second connect to work).
  - Commenting out `modprobe mn-sdmmc` in `/etc/init.d/wifi` (matching stock `S99oly`) defers loading until after `WL_ON`, making the first cold-boot connection succeed immediately.

### 2.6 Bluetooth `blebridge` Retry Timeout
- **Problem**: `E148`'s `CYW4343A2` `.hcd` is only ~`6.8 KB` (30 commands), whereas `E144`'s `BCM4345C0` `.hcd` is ~`61 KB` (308 commands, ~10× larger).
- **Rationale**: `E148`'s `usr/bin/blebridge` shortened `oly_ble_mgt_open()`'s 100 ms retry window to 1.0 s, timing out and killing `bsa_server` before the `BCM4345C0` `.hcd` finishes downloading over `/dev/ttyS1`—causing undiscoverable BT, hanging disconnect, blinking BT icon, and unresponsive power-off. Restoring `E144`'s 5.0 s limit resolves all four symptoms in 4 bytes.

### 2.7 FL-LM3 Hot-Shoe Power GPIO Direction Restore
- **Problem**: Official specs list the **FL-LM3** body-powered flash as incompatible with OM-5 Mark II because Mark II removed the hot-shoe power circuitry. However, firmware comparison shows `E148` retains the entire `STBD` / `EXTCOM` (`PER_SIO ch11`) driver, `charge_type == 2` charging state machine, and identical GPIO mapping (`190=EXFLCNDS`, `103=PWCNTEXFL`, `104=EXFLCH`), with no new model-code rejection.
- **Root cause & rationale**: In its 211-pin boot table (`0x60027a6c`), `E148` changed `pin 103` (`PER_GIO_PWCNTEXFL`) and `pin 104` (`PER_GIO_EXFLCH`) from `E144`'s `0x00001100` (GPIO output enabled, bit 12) to `0x00000100` (input). At runtime, `stb_gio_set()` calls `PER_GIO_Write`, which only writes the data register (`+0`) and never updates direction (`+4`). Restoring `0x00001100` in the boot table enables FL-LM3 natively on `E144` hardware from boot without requiring an SD-card extension (pre-verified on real hardware via a `FLLM3.OMX` prototype confirming `0x00000100 → 0x00001100`).

---

## 3. Optional Enhancement (`--enhanced`): OMKit Loader & `SUPEROM5.OMX`

> Off by default; active only with `--enhanced`, leaving minimal-diff default builds unchanged. All RAM-only unlocks are consolidated into a single **`SUPEROM5.OMX`** extension controlled by individual switches under `[SUPEROM5]` in `OMKIT.INI`; setting all switches to stock values installs zero hooks.

- **Why `--enhanced` targets OMKit instead of patching `0x0106` in Flash**:
  - The earlier approach replaced `/usr/bin/wl_test` and patched `/usr/bin/isc_olnet` inside the `0x0106` SquashFS, increasing Flash divergence and making country/channel settings harder to toggle.
  - Embedding only the **OMKit (`om5m2/fw1100` release)** SD-card extension loader in uncompressed `0x0100` keeps `0x0106` completely stock. Removing the SD card or disabling the extension restores clean `om5fake2` with zero extra Flash risk.
  - Audit confirms **zero overlap and zero conflict** between `om5fake2`'s 39 hardware-adaptation patches and OMKit's 30 fingerprints, 4 loader sites, and 80 runtime hook/data spans. `DSP` and `KEY_OK`/`KEY_INFO` match `om5m2`, and `CP` defaults to exposure compensation (`+/-`) on `E144`, enabling `LIVEND` (up to ND64), `FILMLOOK`, and `CREATPRF` out of the box.

- **Wi-Fi 5 GHz / 802.11ac VHT80 (`wifi_5ghz` / `wifi_country` / `wifi_channel`)**:
  - **Hardware prerequisite**: Relies on the **Murata Type 1MW / CYW43455** dual-band 802.11ac module fitted to `E144`; does **not** apply to 2.4 GHz-only **OM-5 Mark II (`E148`)** hardware.

    | Body | Wireless module / chip | RF capability |
    |---|---|---|
    | OM-5 Mark I (`E144`) | Murata Type 1MW / CYW43455 | Dual-band 2.4/5 GHz, 802.11a/b/g/n/ac, 1×1 SISO, up to 80 MHz / 433.3 Mbps PHY |
    | OM-5 Mark II (`E148`) | Murata Type 1YN / CYW43439 | 2.4 GHz only, 802.11b/g/n; no 5 GHz RF |

  - **Stock blockers**: `E148` main firmware supplies `ccode=XZ` (marking 5 GHz channels `Restricted, Passive` in the 43455 CLM) and AP `channel=0` (making `isc_olnet` invoke `/usr/bin/wl_test ch_sel`, which hits a `wl scanresults` buffer overflow under `brcmfmac` and always falls back to 2.4 GHz channel 11).
  - **RAM-only bypass**: `SUPEROM5.OMX` performs two brokered RAM edits at boot: (1) overrides the `ccode` literal from `XZ` to `wifi_country` (default `JP`); (2) sets the AP channel store to `wifi_channel` (default `36`). With `wifi_channel >= 35`, stock main firmware raises the 5 GHz band flag automatically; with `wifi_channel != 0`, stock `isc_olnet` **skips `wl_test ch_sel` entirely** and generates `hw_mode=a`, `ieee80211ac=1`, `vht_oper_chwidth=1` (VHT80) natively.

- **Mechanical `10 fps` & ProCap unlocks (`shutter_mech_fps` / `procap_all_lenses` / `procap_pre_frames`)**:
  - **Mechanical sequential `10 fps` (`id=428`)**: The `E144` physical shutter is factory-rated at `10 fps`. Stock `E148` already unified mechanical sequential into Drive Mode `val=11` with all `1..10 fps` popup labels, a `10.0 fps` engine ceiling, and automatic promotion to high-speed `burst_mode = 2` at `9–10 fps` (or `0` max), capping only `id=428`'s range descriptor at `6 fps`. Extending that descriptor restores native `10 fps` cleanly without missing drive-mode icons.
  - **ProCap L all-lens (`id=1432`)**: Stock `E148` gates ProCap L behind a single PRO-lens whitelist check. Keeping the stock lens query call while forcing the check result in RAM and refreshing once at boot unlocks ProCap L on Panasonic, Sigma, and non-PRO Olympus MFT lenses (electronic shutter, zero mechanical wear).
  - **ProCap pre-shutter buffer (`id=1191` / `1192`)**: Stock menus cap pre-shutter frames at `14`, even though `zero_time_buffering_queue` allocates `33` slots, popup strings `0..99` already exist, and the enqueue path dynamically queries free DRAM capture buffers per frame to drop the oldest entry without OOMing. Extending up to `32` safely utilizes the existing pool.
  - **Safety & fallback**: Hard-clamped to `shutter_mech_fps <= 10` (never overclocks mechanical curtains) and `procap_pre_frames <= 32`; removing the SD card or setting `SUPEROM5 = off` (or restoring stock sub-keys) restores stock descriptors cleanly.
  - **Omitted**: Anti-Shock `0s` / EFCS (`id=166`) is omitted because `E148` stripped `id=166` from composite `id=3265` columns and left minimal low-level references, making it far riskier and less certain.

- **Flash & Focus Stacking unlocks (`flash_xsync_320` / `flash_comp_5ev` / `focus_stack_all_lenses` / `flash_fllm3_power`)**:
  - **`1/320 s` mechanical X-Sync (`id=114`)**: Raises `stb_get_max_xsync_tv` from `1/250 s` (`2048`) to `1/320 s` (`2133`) while keeping RC wireless mode at `1/250 s`, extends the `id=114` descriptor, and updates both UI label tables (reusing ROM `"1/320"` strings so menus render properly). *Verified on `E144` hardware; actual sync margin may still vary by flash or trigger.*
  - **`±5.0 EV` flash exposure compensation (`id=17`)**: Widens the STBD metering clamp (`-768..+768` → `-1280..+1280`), extends the `1/3`, `1/2`, and `1 EV` descriptors, and rebuilds the 41-entry UI guide table.
  - **Focus Stacking all-lens (`id=1355`)**: Runs the stock lens query at `0x60d07183`, clears the rejection flag when an electronic MFT lens is mounted (`*(u8*)0xa26d98be == 1`), leaves no-lens/dumb-lens behavior unchanged, and refreshes `id=1355` once on boot.
  - **Focus Stacking 15 shots (`id=1495`) omitted**: `E148` compiled fixed 8-slot BSS tables (`order_table[8]`, `focus_pos_table[8]`) immediately before `total_shots`, with only a 6-entry `N=3..8` split table at `0x607d5459`; forcing 15 shots from a plugin would corrupt BSS and crash.
  - **Optional FL-LM3 compatibility switch (`flash_fllm3_power`, default `off`)**: Latest base firmware already restores `pin 103/104` output enable in the boot table, so this switch defaults to off; it remains available via guarded direct MMIO (no-op when already configured) for older `om5fake2` builds that have not been reflashed.

- **Known limits**:
  - Supported non-DFS 5 GHz channels are `36/40/44/48` (shared 80 MHz `seg0=42` block) with default country code `JP`; regulatory rules vary by region and can be changed in `OMKIT.INI` (or set `wifi_channel = 0` for stock auto).
  - No signed `regulatory.db` ships in rootfs, so `failed to load regulatory.db` appears in dmesg without affecting the `brcmfmac` + NVRAM country-code path.
  - `hostapd` spends ~8 s in `HT_SCAN` before reporting `AP-ENABLED`.

---

## 4. Hardware Differences Overview & Future Directions

| Category | Module | Outcome |
|---|---|---|
| Adapted | Flash `SOUND.BIN` window & `0x0102` | Relocated window + trimmed trailing zeros to avoid overlap |
| Adapted | Accelerometer (`acc`) | Matched `LSM6DS3/L 0x6a` probe and polling parameters |
| Adapted | Wi-Fi/BT power & `SDIF2` | Matched `E144` sequence, retained `SDIF2` config, cleared pinmux/pull-down on off |
| Adapted | IO expander (`PER_IOEXP`) | Replaced driver for `BU18508`, applied `wake_list`-driven wake mask to stop drain |
| Adapted | FL-LM3 hot-shoe power GPIO | Restored `pin 103`/`104` boot direction to output-enabled (`0x1100`) for native FL-LM3 support |
| Adapted | ARM wireless firmware, `blebridge` & `mn-sdmmc` | Hybrid firmware for ABI/RF, extended timeout for larger `.hcd`, deferred `modprobe` for first-connect |
| Reused | Linux kernel / DTB / `brcmfmac` / USB-C PD stack | Reused directly from `E148` |
| Compatible | Physical `CP` button | Maps by default to the exposure compensation (`+/-`) button on `E144` |
| Optional (`--enhanced`) | OMKit loader + `SUPEROM5.OMX` | Loads `CREATPRF`/`FILMLOOK`/`LIVEND`, 5 GHz VHT80, shutter/ProCap, flash, and Focus Stacking all-lens unlocks in RAM; `0x0106` stays clean |
| Future work | `Micro-USB` vs `USB-C` | Check charging and MTP/PTP edge cases without a physical PD controller |
| Future work | Sensor calibration & long-term power | Level accuracy/axes, burst shooting, and BT sleep/wake draw |
| Future work | Extension ecosystem & updates | Track `E148` v1.2+ relocation and explore additional `.OMX` extensions |

> For ongoing ARM Linux or wireless investigation, pass `--diag` at build time to enable non-blocking SD-card logging (`C:/ARMS99.TXT` and `C:/ARMBOOT.TXT`).
