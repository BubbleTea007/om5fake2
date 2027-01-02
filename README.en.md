# om5fake2

[中文](README.md) | **English**

Run official **OM-5 Mark II (`E148` v1.1)** firmware on **OM-5 Mark I (`E144`)** hardware via minimal-diff patching, while keeping `E144`'s stock Bootloader, calibration NVRAM, and `SOUND.BIN` untouched so one-step rollback always works.

## What Do You Get?

Pick a path below — **building the firmware requires no cross-compiler and no external repos**:

| Path | What you get | Extra dependencies |
|---|---|---|
| **A. Clean base build** (default) | Full `E148` v1.1 OS, `SOUND.BIN`, level/acc, first-connect Wi-Fi, Bluetooth, and **native FL-LM3 hot-shoe flash** (`CP` defaults to the `+/-` exposure comp. key) | Python 3.8+ and `squashfs-tools >= 4.5` only |
| **B. `--enhanced` + extensions** (optional) | Everything above, plus SD-card loading of [necrostaz/omkit](https://github.com/necrostaz/omkit) (`LIVEND`, `FILMLOOK`, `CREATPRF`) and this repo's unified RAM-only **`SUPEROM5.OMX`** extension:<br>• Wi-Fi 5 GHz / 802.11ac VHT80<br>• Mechanical `10 fps`, ProCap L all-lens, `32`-frame pre-shutter<br>• `1/320 s` X-Sync, `±5.0 EV` FEC, Focus Stacking all-lens (8 shots) | Building `--enhanced` firmware still needs **no extra deps**;<br>Running plugins needs the OMKit `om5m2/fw1100` card bundle;<br>Building `SUPEROM5.OMX` needs an OMKit checkout + `mn10300-elf` toolchain |

### Verification Status (Real OM-5 Mark I Hardware)

| Area | Status |
|---|---|
| Boot / Menus / Shooting / Power-off / Acc / `SOUND.BIN` / BT / first-connect Wi-Fi & full-size download | ✅ Verified on hardware |
| FL-LM3 body-powered flash (`pin 103/104` output enable built into base) | ✅ Verified on hardware |
| OMKit loader (`--enhanced`) + `CREATPRF` / `FILMLOOK` / `LIVEND` (ND32/ND64) | ✅ Verified on hardware |
| `SUPEROM5.OMX`: Wi-Fi 5 GHz VHT80 (`433.3 Mbps` PHY), mechanical `10 fps`, ProCap L all-lens, `32`-frame pre-shutter | ✅ Verified on hardware |
| `SUPEROM5.OMX`: `1/320 s` X-Sync, `±5.0 EV` FEC, Focus Stacking all-lens (8 shots) | ✅ Verified on hardware |

## ⚠️ Safety Redlines

1. **No official firmware, proprietary binaries, or personal backups are included.** Obtain them legally on your own.
2. **Flashing carries bricking risk.** Back up your camera's `BL_NVRAM.BIN` and `SOUND.BIN` first.
3. Build and verification scripts enforce these boundaries:
   - **Never modify or overwrite** `0x40000000..0x40780000` (Bootloader + F1/F2 + NVRAM)
   - **Never modify or overwrite** `0x463c0000..0x469e0000` (on-camera `SOUND.BIN`)
   - **Always omit `0x010e`** (preserve stock `E144`)

---

## Path A: Build & Flash Firmware (No OMKit / No Compiler)

### Step 1: Install host tools & place the 4 required inputs

Install tools:
- **macOS**: `brew install squashfs` (Python 3.8+ uses standard library only)
- **Ubuntu / Debian / WSL2**: `sudo apt install squashfs-tools python3`

Requires `squashfs-tools >= 4.5` (with `-pseudo-override` and LZO support).

Place the 4 required files at their default paths:

```text
om5fake2/
├── firmware/
│   ├── OLY_E_148_1100_0000_0000.BIN
│   └── OLY_E_144_1200_0000_0000.BIN
└── third_party/
    └── ifx_v5.15.58_2023_0901/
        ├── cyfmac43455-sdio.bin
        └── cyfmac43455-sdio.clm_blob
```

| File | Source | SHA-256 |
|---|---|---|
| `OLY_E_148_1100_0000_0000.BIN` | Official OM-5 Mark II firmware v1.1 | `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637` |
| `OLY_E_144_1200_0000_0000.BIN` | Official OM-5 Mark I firmware v1.2 | `a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11` |
| `cyfmac43455-sdio.bin` | [Infineon/ifx-linux-firmware@release-v5.15.58-2023_0901](https://github.com/Infineon/ifx-linux-firmware/blob/release-v5.15.58-2023_0901/firmware/cyfmac43455-sdio.bin) | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| `cyfmac43455-sdio.clm_blob` | [Infineon/ifx-linux-firmware@release-v5.15.58-2023_0901](https://github.com/Infineon/ifx-linux-firmware/blob/release-v5.15.58-2023_0901/firmware/cyfmac43455-sdio.clm_blob) | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |

> `cyfmac43455-sdio.txt` (RF calibration) and `BCM4345C0_003.001.025.0144.0266.hcd` (BT firmware) are automatically extracted from the stock `E144` firmware during build. Override default paths with `--e148`, `--e144`, `--ifx-dir`, and `--out-dir`.

### Step 2: Build & offline verify

**Choose one** (both output `build/E1449999.BIN` with internal version locked to `1.1`):

```bash
# Option 1: Clean base build (no OMKit loader)
python3 scripts/build_om5fake2.py
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-no-enhanced

# Option 2: Recommended — with OMKit loader (0x0106 stays clean; identical to clean without an OMKit card)
python3 scripts/build_om5fake2.py --enhanced
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-enhanced
```

Only flash after seeing `ALL CHECKS PASSED`.

### Step 3: Flash via Bootloader

1. Copy `build/E1449999.BIN` to `DCOLYMP/E1449999.BIN` on your SD card and verify SHA-256 (on macOS, use `cat` redirection to avoid `._*` sidecar files; on Linux, use `cp` + `sync`):
   ```bash
   mkdir -p "/Volumes/SDCARD/DCOLYMP"
   cat build/E1449999.BIN > "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   rm -f "/Volumes/SDCARD/DCOLYMP/"._* "/Volumes/SDCARD/"._* 2>/dev/null || true
   sync
   shasum -a 256 build/E1449999.BIN "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   diskutil eject "/Volumes/SDCARD"
   ```
2. With the camera off, hold **`OK`** and power **ON**: the screen stays blank, the front LED stays **solid while flashing is in progress** (do not power off or remove the card), and **blinks continuously once flashing is complete** — you can then power off and turn the camera back on normally.
3. **Delete `DCOLYMP/E1449999.BIN` from the SD card after flashing.**

### One-Step Rollback to Stock (`E144 v1.2`)

Write unmodified `OLY_E_144_1200_0000_0000.BIN` to **`DCOLYMP/E1449999.BIN`**, hold **`OK` + power on** until finished, then delete the file.

### Updating Later via In-Camera Menu

Once running `om5fake2`, build with `--model 1480`, write to `OL_SALES/E1489999.BIN`, and run `MENU → Wrench (Setup) → Firmware`:

```bash
python3 scripts/build_om5fake2.py --model 1480 --enhanced
```

---

## Path B (Optional): Set Up OMKit & Build `SUPEROM5.OMX`

> **Prerequisite**: Flash a `--enhanced` build from Path A first.  
> **Why is an external OMKit checkout required?** `SUPEROM5.OMX` runs on OMKit's extension API and builds against OMKit's SDK headers, `om5m2/fw1100` linker symbols, and `mkmod.py` packer (this repository does not vendor OMKit).

### Step 1: Install the OMKit card bundle

Get the `om5m2/fw1100` release package from [necrostaz/omkit](https://github.com/necrostaz/omkit) and place `OMKIT/` at the root of your SD card.  
*(That alone enables `LIVEND`, `FILMLOOK`, and `CREATPRF`; stop here if you don't need the extra unlocks below.)*

### Step 2: Build `SUPEROM5.OMX` from source

Recommended on **Linux or WSL2 (Debian/Ubuntu)** (skip step 2 below if you already have `mn10300-elf` installed):

```bash
# 1. Clone upstream OMKit next to om5fake2
git clone https://github.com/necrostaz/omkit.git ../omkit

# 2. One-time build of the mn10300-elf cross-toolchain (installs to ~/opt/mn10300)
../omkit/toolchain/build-toolchain.sh

# 3. Build SUPEROM5.OMX (output: build/ext/SUPEROM5.OMX)
# Automatically resolves sibling ../omkit and ~/opt/mn10300/bin/mn10300-elf-
make -C extensions/superom5

# If stored elsewhere, pass absolute paths:
# make -C extensions/superom5 OMKIT_DIR=/abs/path/to/omkit TC=/abs/path/to/mn10300/bin/mn10300-elf-
```

### Step 3: Deploy & configure `OMKIT/OMKIT.INI`

Copy `build/ext/SUPEROM5.OMX` to `OMKIT/EXT/SUPEROM5.OMX` on the SD card and add the following to `OMKIT/OMKIT.INI` (booleans accept `on`/`off`/`yes`/`no`/`true`/`false`/`1`/`0`; removing the card or setting `SUPEROM5 = off` reverts everything to stock):

```ini
[extensions]
SUPEROM5 = on

[SUPEROM5]
; Wi-Fi 5 GHz / 802.11ac VHT80 (E144 dual-band hardware only)
wifi_5ghz = on
wifi_country = JP
wifi_channel = 36

; Mechanical shutter & ProCap
shutter_mech_fps = 10
procap_all_lenses = on
procap_pre_frames = 32

; Flash & Focus Stacking
flash_xsync_320 = on
flash_comp_5ev = on
flash_fllm3_power = off     ; off by default (built into latest base firmware; set on for older builds)
focus_stack_all_lenses = on
```

| Key | Values | Default | Description |
|---|---|---|---|
| `wifi_5ghz` | `on` \| `off` | `on` | Master switch: overrides country code and AP channel to enable Wi-Fi 5 GHz / 802.11ac VHT80 (E144 dual-band hardware only); `off` stays stock |
| `wifi_country` | 2 ASCII letters | `JP` | Overrides Wi-Fi country code (stock is restricted `XZ`), affecting allowed channels and regulatory limits; invalid values fall back to `JP` |
| `wifi_channel` | `0` / `1..13` / `36` / `40` / `44` / `48` | `36` | Camera AP channel: `36/40/44/48` for 5 GHz non-DFS 80 MHz VHT80, `1..13` for 2.4 GHz, `0` for stock auto |
| `shutter_mech_fps` | `6..10` | `10` | Mechanical sequential speed cap (fps; E144 factory rating is `10`); `6` stays stock, out-of-range values are clamped |
| `procap_all_lenses` | `on` \| `off` | `on` | Removes the ProCap L PRO-lens whitelist so non-PRO and third-party electronic MFT lenses work |
| `procap_pre_frames` | `14..32` | `32` | ProCap L/H pre-shutter frame cap (underlying queue holds 33 slots); `14` stays stock, out-of-range values are clamped |
| `flash_xsync_320` | `on` \| `off` | `on` | Raises mechanical flash X-Sync ceiling from `1/250 s` to `1/320 s` and adds menu labels (RC wireless mode stays `1/250 s`) |
| `flash_comp_5ev` | `on` \| `off` | `on` | Widens flash exposure compensation from `±3.0 EV` to `±5.0 EV` across 1/3, 1/2, and 1 EV steps and the UI guide table |
| `flash_fllm3_power` | `on` \| `off` | `off` | Legacy base compatibility: restores FL-LM3 hot-shoe power pins (`pin 103/104`) to output mode at boot; automatically skips with no writes if already configured (keep `off` on latest base firmware) |
| `focus_stack_all_lenses` | `on` \| `off` | `on` | Removes the Focus Stacking (8-shot) lens whitelist for all electronic MFT lenses (no-lens/dumb lenses stay disabled) |

> All boolean keys use OMKit's `cfg_bool`, accepting `on`/`off`, `yes`/`no`, `true`/`false`, or `1`/`0`. Setting every key to its stock value installs zero hooks.

---

## Advanced Options & Testing

- **Update `0x0100 + 0x0106` only**: `python3 scripts/build_om5fake2.py --only-0100-0106`
- **Diagnostic logging**: add `--diag` (writes ARM Linux / wireless logs to `C:/ARMS99.TXT` and `C:/ARMBOOT.TXT`)
- **(Optional) `om-emu` regression** (requires local `om-emu` and a real `0x620000`-byte `SOUND.BIN`; expects `14/14 PASS`):
  ```bash
  node scripts/verify_emu.mjs \
    --om-emu /path/to/om-emu \
    --fw-dir ./firmware \
    --manifest ./build/build_manifest.json \
    --sound /path/to/E144_SOUND.BIN
  ```

## Documentation

- [Technical Summary (`docs/TECHNICAL_SUMMARY.en.md`)](docs/TECHNICAL_SUMMARY.en.md) — Motivation, rationale, design trade-offs, and known limits for each change
- [Patch Reference (`docs/PATCH_REFERENCE.en.md`)](docs/PATCH_REFERENCE.en.md) — Exact addresses, offsets, bytes, parameters, and SHA-256 checksums

## License

Scripts and documentation in this repository are licensed under the [MIT License](LICENSE). This does not cover any third-party proprietary firmware binaries.