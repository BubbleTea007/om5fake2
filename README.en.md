# om5fake2

[中文](README.md) | **English**

Reproducible minimal-diff patching scripts and technical documentation for porting official **OM-5 Mark II (`E148` v1.1)** firmware onto **OM-5 Mark I (`E144`)** hardware.

The `E148` main firmware code, `Linux 5.10.197` kernel, `brcmfmac v5.15.58` driver, and user-space applications are kept intact. Only the verified hardware and companion firmware differences between the two camera bodies are patched:

- **Flash `SOUND.BIN` window alignment** (18 address relocations + `0x0102` trailing-zero trim)
- **Accelerometer adaptation** (ST `LSM6DSO/DSV 0x70` → `LSM6DS3/L 0x6a`, 4 sites)
- **Wi-Fi/BT power sequence adaptation** (retains `E148` `SDIF2` clock/reset/pinmux, 6 sites)
- **IO expander `PER_IOEXP` driver replacement** (TI `TCA6408A 0x40` → ROHM `BU18508 0x1C`, 9 sites)
- **ARM Linux `0x0106` SquashFS wireless firmware replacement** (Infineon FMAC `v5.15.58` `cyfmac43455-sdio` + stock `E144` NVRAM & `BCM4345C0` `.hcd` + 2 symlinks)
- **Bluetooth `usr/bin/blebridge` timeout patch** (`oly_ble_mgt_open()` retry limit `1.0 s` → `5.0 s`, 4 bytes)
- **Optional firmware enhancements (`--enhanced`, off by default)**: **Wi-Fi 5 GHz / 802.11ac VHT80 unlock** (`wl_test` dynamically scans active non-DFS channels 36/40/44/48 and picks the least crowded one, falling back to stock 2.4 GHz 1/6/11; `isc_olnet` fixes the runtime NVRAM region code to `ccode=JP` / `regrev=0`; `0x0106` SquashFS only). **This relies on the OM-5 Mark I (E144)'s Murata Type 1MW / CYW43455 dual-band 5 GHz hardware and does not apply to OM-5 Mark II (E148, Type 1YN / CYW43439) hardware, which is 2.4 GHz-only.**

## Real-Hardware Verification Status

Verified end-to-end on real **OM-5 Mark I (`E144`)** hardware:

| Feature | Status |
|---|---|
| Boot / Menus / Shooting / Power switch off | ✅ Working |
| Accelerometer (`LSM6DS3/L 0x6a`) | ✅ Working |
| Sound region (`SOUND.BIN @ 0x463c0000`) | ✅ Working |
| Wi-Fi connection & OI.Share app control | ✅ Working |
| Wi-Fi 5 GHz AP / 802.11ac VHT80 (optional `--enhanced`, E144 Type 1MW / 43455 hardware) | ✅ Working (`hostapd` `hw_mode=a`, `AP-ENABLED`; phone connection & control verified) |
| Bluetooth discovery & pairing | ✅ Working |
| Disconnect (no hang or abnormal blinking) | ✅ Working |

## ⚠️ Disclaimer & Safety Warnings

1. **This repository contains no official firmware, proprietary binaries, or personal backups.** Obtain the official camera firmware and Infineon open-source companion firmware legally on your own.
2. **Flashing carries bricking risk.** Always make a full backup of your camera's `BL_NVRAM.BIN` and `SOUND.BIN` beforehand using community Flash dump tools (e.g., `omkit` / `om-c-firmware` tools).
3. Both the build script and verifier strictly enforce the following safety redlines:
   - **Never modify or overwrite** `0x40000000..0x40780000` (Bootloader + F1/F2 + NVRAM)
   - **Never modify or overwrite** `0x463c0000..0x469e0000` (on-camera `SOUND.BIN`)
   - **Always omit `0x010e`** (preserve stock `E144` contents)

## Environment & Inputs

### 1. Tool Dependencies
- Python 3.8+ (standard library only, no extra pip packages)
- `squashfs-tools >= 4.5` (requires `-pseudo-override` and LZO compression; `unsquashfs` and `mksquashfs`, e.g., `brew install squashfs` on macOS)
- POSIX `sh` (for `sh -n` validation of init scripts)
- (Optional) Node.js and `om-emu` (for end-to-end emulator regression testing)

### 2. Input Files & SHA-256 Checksums

The build script strictly verifies the SHA-256 checksum of each input file:

| File | Default Path | SHA-256 |
|---|---|---|
| Official OM-5 Mk2 firmware v1.1 | `firmware/OLY_E_148_1100_0000_0000.BIN` | `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637` |
| Official OM-5 Mk1 firmware v1.2 | `firmware/OLY_E_144_1200_0000_0000.BIN` | `a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11` |
| Infineon `cyfmac43455-sdio.bin` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.bin` | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| Infineon `cyfmac43455-sdio.clm_blob` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.clm_blob` | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |

> - `cyfmac43455-sdio.bin` and `cyfmac43455-sdio.clm_blob`: from the official Infineon Linux FMAC firmware release `release-v5.15.58-2023_0901` (`Infineon/ifx-linux-firmware` repository or Infineon Developer Community Linux Wi-Fi & BT release page).
> - `OLY_E_148_1100_0000_0000.BIN` and `OLY_E_144_1200_0000_0000.BIN`: obtain legally from the official OM System firmware updater or community firmware archive, and verify the exact SHA-256 values above before building.
> - `cyfmac43455-sdio.txt` and `BCM4345C0_003.001.025.0144.0266.hcd` are automatically extracted and verified from the provided stock `E144` firmware initrd during build.

## Quick Start

### 1. Build a Clean Release Image (no diagnostic logging; internal version locked to stock `0x1100` / `1.1`)

To ensure the camera menu and photo EXIF always report the true base firmware version (`Version 1.1`), the build script **permanently locks the internal `0x0100` `ver` field to stock `0x1100`** across all builds and future fixes. Only the output filename uses `--file-ver` (default `9999`, i.e., `E1449999.BIN` / `E1489999.BIN`) to trigger flashing.

- **Full 4-block build (recommended; defaults to `--model 1440 --file-ver 9999`)**: outputs `build/E1449999.BIN` (internal `0x0100 ver=0x1100`, omitting `0x010e`):
  ```bash
  python3 scripts/build_om5fake2.py
  ```
- **Update only `0x0100` + `0x0106`**: outputs `build/E1449999.BIN` (internal `0x0100 ver` remains `0x1100`):
  ```bash
  python3 scripts/build_om5fake2.py --only-0100-0106
  ```
- For further research on the ARM Linux or wireless subsystems, you may append `--diag` (off by default) to write non-blocking diagnostic logs to the SD card:
  - `C:/ARMS99.TXT`: captures `uname -a`, `lsmod`, firmware directory listings, and `dmesg`
  - `C:/ARMBOOT.TXT`: captures `ps`, `ifconfig -a`, `hostapd_cli status`, `/etc/hostapd.conf`, hostapd PID/run state, `wl_test*` and `/tmp/wl_test.log`, `wl status/chan_info/bss`, NVRAM tail, `/proc/net/wireless`, `dmesg` tail, `/tmp/ble.log`, and `syslog`

Custom paths can also be specified via `--e148`, `--e144`, `--ifx-dir`, and `--out-dir`.

### 2. Offline Container & Patch Verification

```bash
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean
```

Checks container framing, head/tail parity, 32-bit additive checksums, zero overlap with protected regions, omission of `0x010e`, all 37 MN10300 patch bytes, `0x0106` SquashFS header and 203 device nodes, SHA-256 checksums for all 4 wireless firmware blobs, both symlinks, the `blebridge @ 0xa870` patch, and `/etc/init.d/wifi` shell syntax. For `--enhanced` builds it additionally verifies the dynamic `wl_test` wrapper (5 GHz scan / 2.4 GHz fallback logic), the preserved `wl_test.orig` ELF, and the `isc_olnet` `ccode=JP` / `regrev=0` patches.

### 3. (Optional) `om-emu` End-to-End Emulator Regression

This step is optional and requires a local checkout of `om-emu` along with a real `0x620000`-byte `E144` `SOUND.BIN` dump. If you do not have either, you can skip this step; `verify_container.py --expect-clean` above performs full offline container, patch, and SquashFS verification.

```bash
node scripts/verify_emu.mjs \
  --om-emu /path/to/om-emu \
  --fw-dir ./firmware \
  --manifest ./build/build_manifest.json \
  --sound /path/to/E144_SOUND.BIN
```

Expected output: `Result: 13/13 PASS`.

### 4. Optional Firmware Enhancements (`--enhanced`, off by default)

All optional firmware enhancements live under the `--enhanced` flag; default builds are unaffected. Currently this enables the **Wi-Fi 5 GHz / 802.11ac VHT80 unlock** (`0x0106` SquashFS only).

```bash
# Bootloader flashing build (DCOLYMP/E1449999.BIN)
python3 scripts/build_om5fake2.py --enhanced

# In-camera menu update build (OL_SALES/E1489999.BIN)
python3 scripts/build_om5fake2.py --model 1480 --enhanced
```

Behavior:
- **Hardware prerequisite (E144 / OM-5 Mark I only)**: this enhancement uses the hardware capability of the module fitted to the E144 body — **Murata Type 1MW / Infineon CYW43455 (BCM43455)** — which is dual-band 2.4/5 GHz, 802.11a/b/g/n/ac, 1×1 SISO, 20/40/80 MHz, up to 433.3 Mbps PHY; the E144 NVRAM also contains dual-band 80 MHz parameters such as `aa2g=1`/`aa5g=1`, `rxchain=1`/`txchain=1`, and `mcsbw805g*`. **OM-5 Mark II (E148) hardware uses Murata Type 1YN / CYW43439 (2.4 GHz 802.11n only, no 5 GHz RF front-end), so this 5 GHz unlock does not apply to E148 hardware and is not guaranteed on other hardware.**
- `/usr/bin/wl_test` is replaced by a dynamic channel selector (the original ELF is preserved as `/usr/bin/wl_test.orig`): on `ch_sel`, it uses `wl chan_info` to find active, non-`Restricted/Passive` channels among 36/40/44/48, scans them via `wl scan -c`, counts APs from `wl scanresults`, and returns the least crowded channel as its exit status; if no usable 5 GHz channel exists or the scan fails, it executes `wl_test.orig ch_sel` to fall back to the stock 2.4 GHz 1/6/11 logic.
- `/usr/bin/isc_olnet`'s runtime NVRAM `ccode`/`regrev` writes are pinned to `JP/0`, which lifts the 43455 firmware's `Restricted/Passive` state for 5 GHz channels and triggers its built-in `hw_mode=a` + `ieee80211ac=1` + VHT80 hostapd config path.
- Expected hostapd configuration includes `hw_mode=a`, `channel=36/40/44/48`, `ieee80211ac=1`, `vht_oper_chwidth=1`, `vht_oper_centr_freq_seg0_idx=42`, and `vht_capab=[SHORT-GI-80]`; `AP-ENABLED` appears about 8 seconds after Wi-Fi start (HT_SCAN phase).
- Notes: the regulatory domain is currently fixed to `JP` with non-DFS channels 36–48; these channels are usable in most regions, but indoor-use/TX-power compliance differs by country, so regional configuration is recommended before release. The `cfg80211: failed to load regulatory.db` warning does not affect this path. The OI.Share full-size image download stall is still under investigation.

## SD Card Deployment, Flashing & Rollback

### Recommended: Bootloader Flashing (`OK` + Power On, `DCOLYMP/E1449999.BIN`)

The Bootloader at `0x40000000` is always the untouched stock `E144` Bootloader: it scans **`DCOLYMP/E144????.BIN`**, requires **`model == 0x1440`**, and **does not check the `+16` version field** (it compares each block's trailer checksum against Flash and writes any changed block). Consequently, first-time installation, incremental updates, and rollback all share the same path **without bumping minor version numbers**, keeping a clean `Version 1.1` (also convenient for `omkit` `om5m2/fw1100`).

1. Copy `build/E1449999.BIN` to `DCOLYMP/E1449999.BIN` on the SD card (on macOS, writing via `cat` redirection and removing `._*` avoids extra metadata; on Linux, use `cp` followed by `sync`):
   ```bash
   mkdir -p "/Volumes/SDCARD/DCOLYMP"
   cat build/E1449999.BIN > "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   rm -f "/Volumes/SDCARD/DCOLYMP/"._* "/Volumes/SDCARD/"._* 2>/dev/null || true
   sync
   xattr -l "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"   # should be empty on macOS
   shasum -a 256 build/E1449999.BIN "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   diskutil eject "/Volumes/SDCARD"
   ```
2. **Start flashing**: With the camera off, hold **`OK`** and switch power **ON**. The screen stays blank while the front LED lights steadily during erase/write, then blinks continuously once finished—**do not power off or remove the battery or card** while writing. Power off and back on normally afterward.
3. **Delete `DCOLYMP/E1449999.BIN` after flashing** so holding `OK` at power-on later does not re-trigger flashing.

### One-Step Rollback to Stock OM-5 Mk1 (`E144 v1.2`)

Copy the **unmodified** official `OLY_E_144_1200_0000_0000.BIN` directly to **`DCOLYMP/E1449999.BIN`** on the SD card (no `model`/`ver` edits or repacking required), hold **`OK` + power on**, wait until flashing finishes, then delete the file.

### Alternative: In-Camera Menu (`MENU → Wrench (Setup) → Firmware`, `OL_SALES/`)

The menu updater is executed by the running `0x0100` firmware (`FIRMUP_SRV`). It requires `model` to match the currently running firmware (`1440` on stock `E144`, `1480` once running `E148`) and a **filename** version at least `0.1` higher than the installed version. Using the default `--file-ver 9999` produces `E1489999.BIN` to trigger the menu updater while keeping internal `0x0100` `ver` locked at `0x1100` (`Version 1.1`), so even a camera previously showing a higher custom version returns cleanly to `1.1`:

```bash
python3 scripts/build_om5fake2.py --model 1480 --only-0100-0106
# Copy build/E1489999.BIN to OL_SALES/E1489999.BIN and run MENU → Wrench (Setup) → Firmware

# To include optional firmware enhancements (e.g., Wi-Fi 5 GHz unlock):
python3 scripts/build_om5fake2.py --model 1480 --enhanced
```

## Documentation

- [Technical Summary & Rationale (`docs/TECHNICAL_SUMMARY.en.md`)](docs/TECHNICAL_SUMMARY.en.md)
- [Exact Patch Reference & Partition Map (`docs/PATCH_REFERENCE.en.md`)](docs/PATCH_REFERENCE.en.md)

## License

The scripts and documentation in this repository are released under the [MIT License](LICENSE). This license does not cover any third-party proprietary firmware binaries.
