# om5fake2

[中文](README.md) | **English**

Reproducible minimal-diff patching scripts and technical documentation for porting official **OM-5 Mark II (`E148` v1.1)** firmware onto **OM-5 Mark I (`E144`)** hardware.

Retains the `E148` main firmware code, `Linux 5.10.197` kernel, `brcmfmac v5.15.58` driver, and user-space applications, with the following adaptations and optional enhancement:

- **Flash `SOUND.BIN` window alignment** (18 `0x0100` relocations + `0x0102` trailing-zero trim)
- **Accelerometer adaptation** (`LSM6DSO/DSV 0x70` → `LSM6DS3/L 0x6a`, 4 sites)
- **Wi-Fi/BT power & `SDIF2` adaptation** (6 sites)
- **IO expander `PER_IOEXP` driver replacement** (`TCA6408A 0x40` → `BU18508 0x1C`, 9 sites)
- **ARM Linux `0x0106` SquashFS wireless firmware replacement & deferred `mn-sdmmc`** (Infineon `cyfmac43455-sdio` + stock `E144` NVRAM/`.hcd` + 2 symlinks + `/etc/init.d/wifi`)
- **Bluetooth `usr/bin/blebridge` timeout patch** (4 bytes)
- **Optional `--enhanced` (off by default)**: Embeds the **OMKit (`om5m2/fw1100` release)** SD-card extension loader in `0x0100` (4 sites, 363 B; `0x0106` stays clean), enabling `LIVEND`, `FILMLOOK`, `CREATPRF`, and the included `WIFI5G.OMX` (RAM-only Wi-Fi 5 GHz / 802.11ac VHT80 unlock) and `SHUTTER.OMX` (RAM-only mechanical sequential up to `10 fps`, ProCap L all-lens, and ProCap pre-shutter up to `32` frames)

## Real-Hardware Verification Status

Verified on real **OM-5 Mark I (`E144`)** hardware:

| Area | Status |
|---|---|
| Boot / Menus / Shooting / Power-off (`CP` defaults to `+/-` exposure comp. key) | ✅ Working |
| Accelerometer (`LSM6DS3/L 0x6a`) & Sound (`SOUND.BIN`) | ✅ Working |
| Wi-Fi (first connect after cold boot, OI.Share control & full-size download) | ✅ Working |
| Wi-Fi 5 GHz / VHT80 (`WIFI5G.OMX`, E144 only) | ✅ Working (802.11ac / `433.3 Mbps` PHY) |
| Shutter & ProCap (`SHUTTER.OMX`: mechanical `10 fps` / ProCap L all-lens / `32`-frame pre-shutter + card-removed fallback) | ✅ Working |
| OMKit loader (`--enhanced`) + `CREATPRF`/`FILMLOOK`/`LIVEND` | ✅ Working (`ND32`/`ND64` and `FILMLOOK` verified on camera) |
| Bluetooth discovery / pairing / disconnect | ✅ Working |

## ⚠️ Disclaimer & Safety Redlines

1. **This repository contains no official firmware, proprietary binaries, or personal backups.** Obtain them legally on your own.
2. **Flashing carries bricking risk.** Always back up your camera's `BL_NVRAM.BIN` and `SOUND.BIN` beforehand.
3. Build and verification scripts strictly enforce these boundaries:
   - **Never modify or overwrite** `0x40000000..0x40780000` (Bootloader + F1/F2 + NVRAM)
   - **Never modify or overwrite** `0x463c0000..0x469e0000` (on-camera `SOUND.BIN`)
   - **Always omit `0x010e`** (preserve stock `E144`)

## Environment & Inputs

### Tool Dependencies
- Python 3.8+ (standard library only)
- `squashfs-tools >= 4.5` (`unsquashfs`, `mksquashfs`, with `-pseudo-override` and LZO; `brew install squashfs` on macOS)
- POSIX `sh`
- (Optional) Node.js and `om-emu`

### Input Files & SHA-256

| File | Default Path | SHA-256 |
|---|---|---|
| Official OM-5 Mk2 firmware v1.1 | `firmware/OLY_E_148_1100_0000_0000.BIN` | `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637` |
| Official OM-5 Mk1 firmware v1.2 | `firmware/OLY_E_144_1200_0000_0000.BIN` | `a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11` |
| Infineon `cyfmac43455-sdio.bin` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.bin` | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| Infineon `cyfmac43455-sdio.clm_blob` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.clm_blob` | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |

> `cyfmac43455-sdio.txt` and `BCM4345C0_003.001.025.0144.0266.hcd` are extracted and verified automatically from the provided stock `E144` firmware initrd during build.

## Quick Start

### 1. Build Firmware

Defaults produce a clean release build (no diagnostic logging, `--enhanced` off, `--model 1440`, `--file-ver 9999`) with internal `0x0100 ver` locked to `0x1100` (`Version 1.1`):

```bash
# Full 4-block build (recommended; outputs build/E1449999.BIN)
python3 scripts/build_om5fake2.py

# Update only 0x0100 + 0x0106
python3 scripts/build_om5fake2.py --only-0100-0106

# Enable optional enhancement (OMKit om5m2/fw1100 loader; 0x0106 stays clean)
python3 scripts/build_om5fake2.py --enhanced

# Inject ARM Linux / wireless diagnostic logging (C:/ARMS99.TXT & C:/ARMBOOT.TXT)
python3 scripts/build_om5fake2.py --diag
```

Custom paths: `--e148`, `--e144`, `--ifx-dir`, `--out-dir`.

#### Optional: Build `WIFI5G.OMX` / `SHUTTER.OMX` Extensions (RAM-Only)

Requires the `mn10300-elf` toolchain, Python 3.10+, and an OMKit source checkout:

```bash
make -C extensions/wifi5g \
  OMKIT_DIR=/path/to/omkit \
  TC=/path/to/mn10300/bin/mn10300-elf- \
  PYTHON=python3.13

make -C extensions/shutter \
  OMKIT_DIR=/path/to/omkit \
  TC=/path/to/mn10300/bin/mn10300-elf- \
  PYTHON=python3.13
```

Copy the resulting `WIFI5G.OMX` and `SHUTTER.OMX` files to `OMKIT/EXT/` on the SD card and add to `OMKIT/OMKIT.INI`:

```ini
[extensions]
WIFI5G = on
SHUTTER = on

[WIFI5G]
ccode = JP
channel = 36

[SHUTTER]
mech_fps = 10
procap_all_lens = 1
procap_pre = 32
```

### 2. Offline Verification

```bash
# Clean build
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-no-enhanced
# --enhanced build (with OMKit loader)
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-enhanced
```

Expected output ends with `ALL CHECKS PASSED`.

### 3. (Optional) `om-emu` Regression

Requires a local `om-emu` checkout and a real `0x620000`-byte `E144` `SOUND.BIN` dump (skip if unavailable):

```bash
node scripts/verify_emu.mjs \
  --om-emu /path/to/om-emu \
  --fw-dir ./firmware \
  --manifest ./build/build_manifest.json \
  --sound /path/to/E144_SOUND.BIN
```

Expected output: `Result: 13/13 PASS`.

## SD Card Deployment, Flashing & Rollback

### Recommended: Bootloader Flashing (`DCOLYMP/E1449999.BIN`)

1. Write to the SD card and remove macOS `._*` metadata (on Linux, use `cp` + `sync`):
   ```bash
   mkdir -p "/Volumes/SDCARD/DCOLYMP"
   cat build/E1449999.BIN > "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   rm -f "/Volumes/SDCARD/DCOLYMP/"._* "/Volumes/SDCARD/"._* 2>/dev/null || true
   sync
   xattr -l "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   shasum -a 256 build/E1449999.BIN "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   diskutil eject "/Volumes/SDCARD"
   ```
2. With the camera off, hold **`OK`** and switch power **ON**. The screen stays blank while the front LED stays solid during write and blinks continuously when done (do not power off or remove the card), then power off and back on normally.
3. **Delete `DCOLYMP/E1449999.BIN` after flashing.**

### One-Step Rollback to Stock OM-5 Mk1 (`E144 v1.2`)

Write unmodified `OLY_E_144_1200_0000_0000.BIN` to **`DCOLYMP/E1449999.BIN`**, hold **`OK` + power on** until finished, then delete the file.

### Alternative: In-Camera Menu (`OL_SALES/E1489999.BIN`)

Once running `E148`, build with `--model 1480` and write to `OL_SALES/E1489999.BIN` (using the same `cat` redirection and `._*` cleanup), then run `MENU → Wrench (Setup) → Firmware`:

```bash
python3 scripts/build_om5fake2.py --model 1480 --only-0100-0106
# Or with optional enhancement:
python3 scripts/build_om5fake2.py --model 1480 --enhanced
```

## Documentation

- [Technical Summary (`docs/TECHNICAL_SUMMARY.en.md`)](docs/TECHNICAL_SUMMARY.en.md) — Motivation, rationale, design trade-offs, and known limits for each change
- [Patch Reference (`docs/PATCH_REFERENCE.en.md`)](docs/PATCH_REFERENCE.en.md) — Exact addresses, offsets, bytes, parameters, and SHA-256 checksums for each change

## License

Scripts and documentation in this repository are licensed under the [MIT License](LICENSE). This does not cover any third-party proprietary firmware binaries.
