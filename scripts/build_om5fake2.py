#!/usr/bin/env python3
"""Minimal-diff builder for OM-5 Mark II (E148 v1.1) -> OM-5 Mark I (E144) firmware.

Reads ONLY unmodified official firmware inputs (strictly read-only):
  - OLY_E_148_1100_0000_0000.BIN
  - OLY_E_144_1200_0000_0000.BIN
  - Infineon cyfmac43455-sdio.{bin,clm_blob} (release-v5.15.58-2023_0901)

By default produces a CLEAN production build (no SD-card diagnostic logging).
Pass --diag to opt in to non-blocking SD-card boot/wireless logs (C:/ARMS99.TXT, C:/ARMBOOT.TXT).
Always omits 0x010e and verifies Flash guards so Bootloader/NVRAM and SOUND.BIN are untouched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

# Expected SHA-256 hashes of supported stock inputs
EXPECTED_SHA256 = {
    "e148": "9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637",
    "e144": "a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11",
    "cyfmac43455-sdio.bin": "d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3",
    "cyfmac43455-sdio.clm_blob": "c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577",
    "cyfmac43455-sdio.txt": "c3a6aa0f1df27f43b4eaedf7fbccf1842c08d235771f81f1cfdfca2fac3ebe5b",
    "BCM4345C0_003.001.025.0144.0266.hcd": "ba1c2e419bf5a75ce6884cd0275fdc7025648bb7f33e139ea1655d3396b2aab7",
}

# Olympus container scramble permutation
# descramble: decoded[k] = encoded[PERM[k]] ^ 0xff
# scramble:   encoded[PERM[k]] = decoded[k] ^ 0xff
PERM = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15]

BASE_RAM = 0x60021020
# Compressed sections inside E148 0x0100 (decoded body offsets)
COMPRESSED_RANGES = [
    (0x825FE0, 0xC87000),
    (0xC9D7E0, 0x1284000),
]

# E148 0x0106 partition [9] geometry (relative to decoded body start)
E148_PART9_OFF = 0x18FFFE0
E148_PART9_SIZE = 0x00F00000
E148_SQFS_REL = 0x00270000
E148_SQFS_MAX = 0x00C8F000  # fits in [part9+0x270000 .. part9+0xeff000) before 0x20-byte tail

# E148 0x0102 trimmed length (leaves 384 KiB margin before E144 SOUND.BIN @ 0x463c0000)
E148_PICS_TRIM_LEN = 0x0073FFC0

# Official Infineon FMAC firmware release matching E148 brcmfmac v5.15.58
IFX_FW_RELEASE = "release-v5.15.58-2023_0901"

# E148 main firmware sends ccode=XZ / regrev=0 to isc_olnet, which is written to NVRAM before
# brcmfmac loads the 43455 firmware. XZ is a valid CLM entry but leaves 5 GHz channels
# Restricted/Passive, so brcmfmac start_ap fails with SET SSID error (-52). For the 5 GHz
# experiment we rewrite isc_olnet's two fprintf format strings in place (same byte length)
# so the NVRAM always gets ccode=JP / regrev=0, matching the hardcoded hostapd country_code=JP.
ISC_OLNET_COUNTRY_PATCHES = [
    {
        "name": "olnet_nvram_ccode_JP",
        "offset": 0xF860,
        "before": b"ccode=%s\r\n\x00\x00",
        "after": b"ccode=JP\r\n\x00\x00",
    },
    {
        "name": "olnet_nvram_regrev_0",
        "offset": 0xF86C,
        "before": b"regrev=%d\r\n\x00",
        "after": b"regrev=0\r\n\x00\x00",
    },
]


# Non-DFS 5 GHz VHT80 block supported by isc_olnet's channel table (36/40/44/48 -> seg0 idx 42)
WIFI_5G_SCAN_CHANNELS = (36, 40, 44, 48)
WIFI_5G_VHT_CENTER_SEG0_IDX = 42


def build_wl_test_5g_script(debug: bool = False) -> bytes:
    """Wi-Fi 5 GHz auto-channel helper with 2.4 GHz fallback.

    isc_olnet's ol_wifi_start() calls `/usr/bin/wl_test ch_sel` when the main
    firmware supplies channel=0, then uses its process exit status as the AP
    channel. Stock wl_test only picks among 2.4 GHz channels 1/6/11. Here we:
      1. bring wlan0 down/up;
      2. ask `wl chan_info` for active (not Restricted/Passive) 5 GHz channels
         among 36/40/44/48;
      3. scan those channels and pick the least crowded one;
      4. only if no usable/active 5 GHz channel is available (or the scan fails),
         fall back to the stock /usr/bin/wl_test.orig ch_sel (2.4 GHz 1/6/11).
    Returns the chosen channel via the process exit status, as isc_olnet expects.
    """
    log_def = 'log() { echo "$*" >> /tmp/wl_test.log; }' if debug else 'log() { :; }'
    return (
        "#!/bin/sh\n"
        "# Wi-Fi 5GHz auto-channel wrapper: ch_sel exit status is the AP channel.\n"
        "# Prefer active non-DFS 5GHz channels 36/40/44/48, else fall back to stock 2.4GHz ch_sel.\n"
        f"{log_def}\n"
        "case \"$1\" in\n"
        "  ch_sel)\n"
        "    log \"ch_sel: probing 5GHz channels 36/40/44/48\"\n"
        "    /usr/bin/wl down >/dev/null 2>&1\n"
        "    /usr/bin/wl up >/dev/null 2>&1\n"
        "    CANDS=$(/usr/bin/wl chan_info 2>/dev/null | awk '/^Channel[ \\t]+(36|40|44|48)[ \\t]/ && /A Band/ && !/Restricted/ && !/Passive/ {print $2}' | tr '\\n' ' ')\n"
        "    log \"5g active candidates: $CANDS\"\n"
        "    if [ -n \"$CANDS\" ]; then\n"
        "      CH_LIST=$(echo $CANDS | tr ' ' ',')\n"
        "      log \"5g scan -c $CH_LIST\"\n"
        "      if /usr/bin/wl scan -c \"$CH_LIST\" >/dev/null 2>&1; then\n"
        "        sleep 1\n"
        "        /usr/bin/wl scanresults > /tmp/wl_scanresults 2>/dev/null\n"
        "        CHOSEN=\"\"\n"
        "        BEST_N=\"\"\n"
        "        for ch in $CANDS; do\n"
        "          cnt=$(awk -v ch=\"$ch\" '/Channel:/ { line=$0; sub(/^.*Channel:[ \\t]*/, \"\", line); sub(/[^0-9].*$/, \"\", line); if (line == ch) n++ } END { print n+0 }' /tmp/wl_scanresults)\n"
        "          log \"5g ch $ch: $cnt AP(s)\"\n"
        "          if [ -z \"$BEST_N\" ] || [ \"$cnt\" -lt \"$BEST_N\" ]; then\n"
        "            BEST_N=$cnt\n"
        "            CHOSEN=$ch\n"
        "          fi\n"
        "        done\n"
        "        if [ -n \"$CHOSEN\" ]; then\n"
        "          log \"5g chosen: $CHOSEN\"\n"
        "          exit \"$CHOSEN\"\n"
        "        fi\n"
        "      fi\n"
        "    fi\n"
        "    log \"fallback to 2.4GHz wl_test.orig ch_sel\"\n"
        "    exec /usr/bin/wl_test.orig ch_sel\n"
        "    ;;\n"
        "  *)\n"
        "    exec /usr/bin/wl_test.orig \"$@\"\n"
        "    ;;\n"
        "esac\n"
    ).encode("utf-8")

# E144 BCM43455 / BCM4345C0 firmware mapping inside E148 SquashFS
HCD_E148_NAME = "CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd"
HCD_E144_NAME = "BCM4345C0_003.001.025.0144.0266.hcd"
NVRAM_E148_REL = "lib/firmware/cypress/cyfmac43439-sdio.txt"
NVRAM_E144_REL = "lib/firmware/cypress/cyfmac43455-sdio.txt"

# blebridge oly_ble_mgt_open() retry limit patch: 10 (1.0 s) -> 50 (5.0 s, matches E144 0x10ac8)
BLEBRIDGE_PATCH_OFF = 0xA870
BLEBRIDGE_BEFORE = "090053e3e6ffffda"
BLEBRIDGE_AFTER_INSN = "310053e3"  # cmp r3, #49

# Optional diagnostic logging snippets (only injected when --diag is passed)
S99_DIAG_LINE = (
    '\t( sleep 1; { echo "=== S99oly ==="; uname -a; lsmod; '
    'ls -la /dev/isc /lib/firmware /lib/firmware/cypress; dmesg; } '
    '> /tmp/arm_s99.txt 2>&1; /usr/bin/sd_reader w /tmp/arm_s99.txt C:/ARMS99.TXT ) &\n'
)
WIFI_DIAG_BLOCK = (
    '\t\t( sleep 8; { echo "=== wifi +8s ==="; ps; ls -la /var/run/; '
    'cat /var/run/bsa_server.pid 2>&1; ifconfig -a; '
    'echo "--- hostapd_cli status ---"; /usr/bin/hostapd_cli status 2>&1; '
    'echo "--- hostapd.conf ---"; cat /etc/hostapd.conf 2>&1; '
    'echo "--- hostapd pid/run ---"; cat /var/run/hostapd.pid 2>&1; ls -la /var/run/hostapd 2>&1; '
    'echo "--- wl_test files/log ---"; ls -la /usr/bin/wl_test* 2>&1; cat /usr/bin/wl_test 2>&1; cat /tmp/wl_test.log 2>&1; '
    'echo "--- wl status ---"; /usr/bin/wl status 2>&1; '
    'echo "--- wl chan_info ---"; /usr/bin/wl chan_info 2>&1; '
    'echo "--- wl bss ---"; /usr/bin/wl bss 2>&1; '
    'echo "--- nvram tail ---"; tail -n 20 /lib/firmware/cypress/cyfmac43455-sdio.txt 2>&1; '
    'echo "--- /proc/net/wireless ---"; cat /proc/net/wireless 2>&1; '
    'echo "--- dmesg tail ---"; dmesg | tail -n 160 2>&1; '
    'echo "--- ble.log ---"; cat /tmp/ble.log 2>&1; '
    'echo "--- syslog ---"; cat /var/log/messages 2>&1; } '
    '> /tmp/armboot.txt 2>&1; /usr/bin/sd_reader w /tmp/armboot.txt C:/ARMBOOT.TXT ) &\n'
)

# 37 verified MN10300 main firmware (0x0100) patches — all in uncompressed regions
E148_MAIN_PATCHES = [
    # Accelerometer (acc): ST LSM6DSO/DSV (0x70) -> LSM6DS3/L (0x6a)
    {"va": 0x60064F35, "before": "70", "after": "6a", "name": "acc_who_am_i_0x6a"},
    {"va": 0x60064F5C, "before": "03", "after": "10", "name": "acc_ctrl1_xl_0x10"},
    {"va": 0x60064E7B, "before": "1e", "after": "50", "name": "acc_cycle_ms_80_a"},
    {"va": 0x60064E9C, "before": "1e", "after": "50", "name": "acc_cycle_ms_80_b"},
    # Flash sound/guard window alignment: 0x46620000 -> 0x463c0000 (5 sites)
    {"va": 0x6002175F, "before": "00006246", "after": "00003c46", "name": "guard_sound_lo_1"},
    {"va": 0x600218D2, "before": "00006246", "after": "00003c46", "name": "guard_sound_lo_2"},
    {"va": 0x60178D58, "before": "00006246", "after": "00003c46", "name": "res_loader_sound_lo"},
    {"va": 0x60179DD5, "before": "00006246", "after": "00003c46", "name": "sound_fn_lo_1"},
    {"va": 0x60179DE9, "before": "00006246", "after": "00003c46", "name": "sound_fn_lo_2"},
    # Flash sound/guard window alignment: 0x46c40000 -> 0x469e0000 (6 sites)
    {"va": 0x60021769, "before": "0000c446", "after": "00009e46", "name": "guard_sound_hi_1"},
    {"va": 0x6002178C, "before": "0000c446", "after": "00009e46", "name": "guard_sound_hi_2"},
    {"va": 0x600217EB, "before": "0000c446", "after": "00009e46", "name": "guard_sound_hi_3"},
    {"va": 0x600218DA, "before": "0000c446", "after": "00009e46", "name": "guard_sound_hi_4"},
    {"va": 0x6002191E, "before": "0000c446", "after": "00009e46", "name": "guard_sound_hi_5"},
    {"va": 0x6005B7ED, "before": "0000c446", "after": "00009e46", "name": "nand_scan_hi"},
    # Uncached mirror 0x86620000 -> 0x863c0000 (2 sites)
    {"va": 0x60021774, "before": "00006286", "after": "00003c86", "name": "guard_sound_lo_uc_1"},
    {"va": 0x600218E5, "before": "00006286", "after": "00003c86", "name": "guard_sound_lo_uc_2"},
    # Uncached mirror 0x86c40000 -> 0x869e0000 (5 sites)
    {"va": 0x6002177E, "before": "0000c486", "after": "00009e86", "name": "guard_sound_hi_uc_1"},
    {"va": 0x6002179A, "before": "0000c486", "after": "00009e86", "name": "guard_sound_hi_uc_2"},
    {"va": 0x60021800, "before": "0000c486", "after": "00009e86", "name": "guard_sound_hi_uc_3"},
    {"va": 0x600218ED, "before": "0000c486", "after": "00009e86", "name": "guard_sound_hi_uc_4"},
    {"va": 0x6002192E, "before": "0000c486", "after": "00009e86", "name": "guard_sound_hi_uc_5"},
    # Wi-Fi/BT power sequence: E148 CYW43439 -> E144 Type 1MW (BCM43455)
    # Preserves E148 SDIF2 clock 68 / reset 10 / pinmux 168..173
    {
        "va": 0x61429DEF,
        "before": "f8fefc8007dd7edec4fe00042c3e04cd6295000400df0004",
        "after": "f8fefc00df0004" + "cb" * 17,
        "name": "wifi_clk7_noop",
    },
    {
        "va": 0x61429E1B,
        "before": (
            "cf20f8fefcfcdc0c4a5361cd1e95000480448501dd99c0c4fef030800a85019001ddeec1c4fef038"
            "fccc020000018501cd41ffc0188005dda575c0feb010fccc030000018501cd2bffc0188001dd8f75"
            "c0feb010cd03398008fcde5019809b2c0011628001fc814c19809b805e8501cd02ffc018cd63ff00"
            "04fccc040000018501cdf0fec018cd37ff00048001cd1eff0000fccc00001000fc81d018809bfccc"
            "01001000fc81f018809bfc811019809bfc813019809b62fc817019809bdf2008"
        ),
        "after": (
            "cf20f8fefc80448501dda4c0c4fef030800a85019001ddf9c1c4fef038"
            "fccc030000018501cd4cffc0188005ddb075c0feb010"
            "fccc040000018501cd36ffc0188001dd9a75c0feb010"
            "cd0e398008"
            "fccc020000018501cd1bffc018cd62ff0004"
            "fccc00001000fc81d018809b"
            "fccc01001000fc81f018809bfc811019809bfc813019809bfc815019809bfc817019809b"
            "8001cd19ff0000df2008" + "cb" * 38
        ),
        "name": "wifi_pwr_on",
    },
    {
        "va": 0x61429EDB,
        "before": (
            "f8fefccd06ff0004fccc0400000104cda2fec018cd18ff0004fccc0300000104cd91fec018fccc02"
            "00000104cd85fec0188001cdb8fe00002c0011fc81d018809b2c0001fc81f018809bfc811019809b"
            "fc813019809bfc815019809bfc817019809b00fc81cc18809bfc81ec18809bfc810c19809bfc812c"
            "19809bfc814c19809bfc816c19809b800a85019000ddc2c0c4fef038804404dd56bfc4fef030df0004"
        ),
        "after": (
            "f8fefccd06ff0004"
            "fccc0200000104cda2fec018"
            "fccc0400000104cd96fec018"
            "fccc0300000104cd8afec018"
            "2c0011fc81d018809b"
            "2c0001fc81f018809bfc811019809bfc813019809bfc815019809bfc817019809b"
            "00fc81cc18809bfc81ec18809bfc810c19809bfc812c19809bfc814c19809bfc816c19809b"
            "800a85019000ddcec0c4fef038"
            "804404dd62bfc4fef030"
            "8001cd57fe0000df0004" + "cb" * 5
        ),
        "name": "wifi_pwr_off",
    },
    {
        "va": 0x61429FEF,
        "before": "fccc040000018501cd95fdc018",
        "after": "cb" * 13,
        "name": "bt_on_skip_v18w",
    },
    {
        "va": 0x6142A02C,
        "before": "fccc0400000104cd59fdc018",
        "after": "cb" * 12,
        "name": "bt_off_skip_v18w",
    },
    {
        "va": 0x6142A04D,
        "before": "a003",
        "after": "a002",
        "name": "bt_off_rev_cmp2",
    },
    # PER_IOEXP adaptation: E148 TI TCA6408A (I2C 0x40, regs 0x00..0x03) ->
    # E144 ROHM BU18508 (I2C 0x1C, regs 0x08=INTEN, 0x10=GPI, 0x11=GPO, 0x12=WRSEL, 0x13=XPD)
    {
        "va": 0x6006F9CE,
        "before": "8040",
        "after": "801c",
        "name": "ioexp_addr_0x1c",
    },
    {
        "va": 0x6006E9C8,
        "before": "8003",
        "after": "8012",
        "name": "ioexp_check_reg_0x12",
    },
    {
        "va": 0x6006EA6D,
        "before": "a503",
        "after": "a51c",
        "name": "ioexp_check_cmp_0x1c",
    },
    {
        "va": 0x6006EA86,
        "before": "8050f892083c5043148001f89318fccc17f30660421c4b20800142102ce000420498cdc107000480034210420498cdb5070004",
        "after": "8050f0523c5043148001f89318fccc17f30660421c4b2080124210801c420498cdc30700048013421080ff420498cdb5070004",
        "name": "ioexp_hw_init",
    },
    {
        "va": 0x6006F3F3,
        "before": (
            "f892084314988001f89318fccc17f30660421c4b208a024a10004204cd5afe0004580498f8e003fc8259bf6ca2"
            "8050f892084a10004204cd3ffe0004988041f892080042104204cd2ffe0004580498f8e003fc8258bf6ca2"
            "80014210004204cd17fe00045804fca958bf6ca2f8e0fcf211fc8658bf6ca2"
        ),
        "after": (
            "f0524314988001f89318fccc17f30660421c4b208a084a10004204cd5bfe0004580498f8e003fc8259bf6ca2"
            "8050f0524a1080034204cd40fe0004988041f05280104210004204cd2ffe0004580498f8e003fc8258bf6ca2"
            "80114210004204cd17fe00045804fca958bf6ca2f8e0fcf211fc8658bf6ca2"
        ),
        "name": "ioexp_poll_regs",
    },
    {
        "va": 0x6006EDBC,
        "before": "8501f291f8ed03c80500ca048001",
        "after": "a002c6068010ca048011cbcbcbcb",
        "name": "ioexp_async_read",
    },
    {
        "va": 0x6006EE0A,
        "before": "590cfca858bf6ca25a08f8e0fca501c90b8501f29986f211ca0b8501f29986f231f20146043c201c3d518050f8921c800142244728f8932c",
        "after": "fca858bf6ca25a08f8e0fc8501f29986590ca501c906f218ca0789f231f20442043c201c3d518050f0508011422447288001f8932ccbcbcb",
        "name": "ioexp_write_gpo",
    },
    {
        "va": 0x6006EF41,
        "before": "0042048041f8920c0042144718",
        "after": "0042048041f050801042144718",
        "name": "ioexp_input_irq",
    },
    {
        "va": 0x6006ECC0,
        "before": (
            "00420470a000c808db5070a000d93e22083c508041f892084314988001f89318fccc17f30660421c4b20004210"
            "cd7c050004580498f8e00342048050f8920880024210cd66050004df202c"
        ),
        "after": (
            "0470a000c81b1cfac82312c905f8e501fac80004c905f8e5025070a000c9e9"
            "3e22083c508050f0524314988001f89318fccc17f30660421c4b20800842104604cd69050004df202c"
            + "cb" * 3
        ),
        "name": "ioexp_sleep_inten",
    },
]

# Protected E144 Flash windows — output containers must NEVER overlap these
E144_GUARDS = [
    ("BL+F1+F2+NVRAM", 0x40000000, 0x40780000),
    ("LowGuard",       0x41F40000, 0x42140000),
    ("SOUND",          0x463C0000, 0x469E0000),
    ("HighArea",       0x469E0000, 0x50000000),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_tool(name: str, override: str | None) -> str:
    if override:
        if Path(override).is_file():
            return override
        raise FileNotFoundError(f"Tool not found at override path: {override}")
    found = shutil.which(name)
    if found:
        return found
    for prefix in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"):
        cand = Path(prefix) / name
        if cand.is_file():
            return str(cand)
    raise FileNotFoundError(f"Required tool '{name}' not found in PATH (install squashfs-tools).")


def descramble(src: bytes) -> bytes:
    n = len(src) - (len(src) % 16)
    out = bytearray(len(src))
    for g in range(0, n, 16):
        for k in range(16):
            out[g + k] = src[g + PERM[k]] ^ 0xFF
    out[n:] = src[n:]
    return bytes(out)


def scramble(src: bytes) -> bytes:
    n = len(src) - (len(src) % 16)
    out = bytearray(len(src))
    for g in range(0, n, 16):
        for k in range(16):
            out[g + PERM[k]] = src[g + k] ^ 0xFF
    out[n:] = src[n:]
    return bytes(out)


def sum32(data: bytes) -> int:
    n = len(data) // 4
    return sum(struct.unpack_from(f"<{n}I", data, 0)) & 0xFFFFFFFF


def parse_bin_blocks(raw: bytes) -> list[dict]:
    blocks = []
    off = 0
    while off + 32 <= len(raw):
        typ = raw[off:off + 2]
        if typ not in (b"OE", b"OM", b"OA", b"OL"):
            break
        load, length, ver, pad, flags = struct.unpack_from("<IIHHH", raw, off + 8)
        if off + 64 + length > len(raw):
            raise ValueError(f"Truncated block at offset 0x{off:x}")
        head = raw[off:off + 32]
        enc_body = raw[off + 32:off + 32 + length]
        tail = raw[off + 32 + length:off + 64 + length]
        if head[:28] != tail[:28]:
            raise ValueError(f"Head/tail mismatch in block at offset 0x{off:x}")
        dec_body = descramble(enc_body) if flags != 0 else enc_body
        if (sum32(head) + sum32(dec_body) + sum32(tail)) & 0xFFFFFFFF != 0:
            raise ValueError(f"Bad checksum at offset 0x{off:x}")
        blocks.append({
            "typ": typ, "model": raw[off + 2:off + 4], "load": load,
            "len": length, "ver": ver, "flags": flags, "body": dec_body,
        })
        off += 64 + length
    if off != len(raw):
        raise ValueError(f"Trailing bytes after blocks: parsed 0x{off:x} != total 0x{len(raw):x}")
    return blocks


def pack_block(typ: bytes, model: bytes, load: int, ver: int, flags: int, dec_body: bytes) -> bytes:
    assert len(dec_body) % 16 == 0, f"Body length {len(dec_body):#x} not 16-byte aligned"
    head = bytearray(32)
    head[0:2] = typ
    head[2:4] = model
    struct.pack_into("<IIHHH", head, 8, load, len(dec_body), ver, 0, flags)
    tail = bytearray(head)
    total = (sum32(head) + sum32(dec_body) + sum32(tail)) & 0xFFFFFFFF
    struct.pack_into("<I", tail, 28, (-total) & 0xFFFFFFFF)
    assert (sum32(head) + sum32(dec_body) + sum32(tail)) & 0xFFFFFFFF == 0
    enc_body = scramble(dec_body) if flags != 0 else dec_body
    return bytes(head) + enc_body + bytes(tail)


def parse_cpio(raw: bytes) -> dict[str, bytes]:
    files = {}
    p = 0
    while p + 110 <= len(raw):
        if raw[p:p + 6] not in (b"070701", b"070702"):
            break
        namesize = int(raw[p + 94:p + 102], 16)
        filesize = int(raw[p + 54:p + 62], 16)
        name = raw[p + 110:p + 110 + namesize - 1].decode("utf-8", "replace")
        p = (p + 110 + namesize + 3) & ~3
        data = raw[p:p + filesize]
        p = (p + filesize + 3) & ~3
        if name == "TRAILER!!!":
            break
        files[name] = data
    return files


def mode_str_to_octal(ms: str) -> int:
    assert len(ms) == 10, f"Bad mode string {ms!r}"
    m = 0
    bits = [0o400, 0o200, 0o100, 0o040, 0o020, 0o010, 0o004, 0o002, 0o001]
    for i, b in enumerate(bits):
        ch = ms[1 + i]
        if ch in "rwx":
            m |= b
        elif ch == "s":
            m |= b | (0o4000 if i == 2 else 0o2000)
        elif ch == "S":
            m |= 0o4000 if i == 2 else 0o2000
        elif ch == "t":
            m |= b | 0o1000
        elif ch == "T":
            m |= 0o1000
    return m


def parse_lln(lln_text: str) -> dict[str, dict]:
    entries = {}
    for line in lln_text.splitlines():
        if not line or line[0] not in "-dlcbsp":
            continue
        m = re.match(
            r"^([\-dlcbsp][rwxstST\-]{9})\s+(\d+)/(\d+)\s+(.+?)\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+(squashfs-root(?:/.*)?)$",
            line,
        )
        assert m, f"Could not parse unsquashfs -lln line: {line!r}"
        mode_s, uid_s, gid_s, info, raw_path = m.groups()
        uid, gid = int(uid_s), int(gid_s)
        mode = mode_str_to_octal(mode_s)
        ftype = mode_s[0]
        if " -> " in raw_path and ftype == "l":
            rel, target = raw_path.split(" -> ", 1)
        else:
            rel, target = raw_path, None
        path = rel[len("squashfs-root"):] or "/"
        maj = minr = None
        if ftype in ("c", "b"):
            mm = re.match(r"^(\d+),\s*(\d+)$", info.strip())
            assert mm, f"Bad dev major/minor {info!r} in {line!r}"
            maj, minr = int(mm.group(1)), int(mm.group(2))
        entries[path] = {
            "ftype": ftype, "mode": mode, "uid": uid, "gid": gid,
            "maj": maj, "min": minr, "target": target,
        }
    return entries


def check_guards_and_overlaps(packed_meta: list[dict]):
    spans = [(b["flags"], b["load"], b["load"] + b["len"] + 64) for b in packed_meta]
    spans_sorted = sorted(spans, key=lambda x: x[1])
    for i, (f1, lo1, hi1) in enumerate(spans_sorted):
        for gname, glo, ghi in E144_GUARDS:
            assert hi1 <= glo or lo1 >= ghi, (
                f"Block 0x{f1:04x} [0x{lo1:08x}..0x{hi1:08x}) overlaps guard {gname} [0x{glo:08x}..0x{ghi:08x})!"
            )
        if i + 1 < len(spans_sorted):
            f2, lo2, _ = spans_sorted[i + 1]
            assert hi1 <= lo2, (
                f"Block 0x{f1:04x} [0x{lo1:08x}..0x{hi1:08x}) overlaps 0x{f2:04x} [0x{lo2:08x}..0x{spans_sorted[i+1][2]:08x})!"
            )


def patch_e148_main(dec_body: bytes) -> tuple[bytes, list[dict]]:
    buf = bytearray(dec_body)
    applied = []
    for p in E148_MAIN_PATCHES:
        off = p["va"] - BASE_RAM
        before = bytes.fromhex(p["before"])
        after = bytes.fromhex(p["after"])
        assert len(before) == len(after)
        assert 0 <= off and off + len(before) <= len(buf), f"Patch {p['name']} out of bounds!"
        for clo, chi in COMPRESSED_RANGES:
            assert off + len(before) <= clo or off >= chi, (
                f"Patch {p['name']} [0x{off:x}..0x{off+len(before):x}) overlaps compressed range [0x{clo:x}..0x{chi:x})!"
            )
        actual = bytes(buf[off:off + len(before)])
        assert actual == before, (
            f"Patch {p['name']} @ 0x{p['va']:08x} (off 0x{off:x}): "
            f"expected {before.hex()}, got {actual.hex()}"
        )
        buf[off:off + len(after)] = after
        applied.append({
            "name": p["name"],
            "va": f"0x{p['va']:08x}",
            "offset": f"0x{off:x}",
            "before": p["before"],
            "after": p["after"],
        })
    return bytes(buf), applied


def patch_e148_data(
    e148_data: bytes,
    e144_data: bytes,
    ifx_dir: Path,
    unsquashfs: str,
    mksquashfs: str,
    enable_diag: bool,
    enhanced: bool = False,
) -> tuple[bytes, dict]:
    # 1. Load & verify official Infineon cyfmac43455-sdio.{bin,clm_blob} + E144 NVRAM & BCM4345C0 .hcd
    gz_off = 0x1ED1FE0  # gzipped cpio initrd offset inside E144 v1.2 0x0106 decoded body
    cpio_raw = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(e144_data[gz_off:])
    cpio = parse_cpio(cpio_raw)

    ifx_bin_path = ifx_dir / "cyfmac43455-sdio.bin"
    ifx_clm_path = ifx_dir / "cyfmac43455-sdio.clm_blob"
    assert ifx_bin_path.is_file(), f"Missing {ifx_bin_path}"
    assert ifx_clm_path.is_file(), f"Missing {ifx_clm_path}"

    nvram_src = "lib/firmware/bcm943455wlsagb_Type1MW_Common_MP_olympus.txt"
    hcd_src = f"lib/firmware/{HCD_E144_NAME}"
    assert nvram_src in cpio, f"Missing {nvram_src} in E144 initrd"
    assert hcd_src in cpio, f"Missing {hcd_src} in E144 initrd"

    ifx_bin = ifx_bin_path.read_bytes()
    ifx_clm = ifx_clm_path.read_bytes()
    assert sha256(ifx_bin) == EXPECTED_SHA256["cyfmac43455-sdio.bin"], "Unexpected cyfmac43455-sdio.bin SHA-256"
    assert sha256(ifx_clm) == EXPECTED_SHA256["cyfmac43455-sdio.clm_blob"], "Unexpected cyfmac43455-sdio.clm_blob SHA-256"

    nvram_bytes = cpio[nvram_src]
    if not nvram_bytes.endswith(b"\n"):
        nvram_bytes += b"\n"
    hcd_bytes = cpio[hcd_src]
    assert sha256(nvram_bytes) == EXPECTED_SHA256["cyfmac43455-sdio.txt"], "Unexpected E144 NVRAM SHA-256"
    assert sha256(hcd_bytes) == EXPECTED_SHA256[HCD_E144_NAME], "Unexpected E144 HCD SHA-256"

    fw_blobs = {
        "lib/firmware/cypress/cyfmac43455-sdio.bin": ifx_bin,
        "lib/firmware/cypress/cyfmac43455-sdio.clm_blob": ifx_clm,
        NVRAM_E144_REL: nvram_bytes,
        f"lib/firmware/{HCD_E144_NAME}": hcd_bytes,
    }

    # 2. Extract E148 part[9] SquashFS
    buf = bytearray(e148_data)
    sq_abs = E148_PART9_OFF + E148_SQFS_REL
    orig_bytes_used = struct.unpack_from("<Q", buf, sq_abs + 40)[0]
    assert orig_bytes_used == 0x8BC0DE, f"Unexpected E148 bytes_used: {orig_bytes_used:#x}"
    orig_sub5_size = struct.unpack_from("<I", buf, E148_PART9_OFF + 0x74)[0]

    with tempfile.TemporaryDirectory(prefix="om5fake2_sqfs_") as td:
        td_path = Path(td)
        orig_sq = td_path / "orig.sqfs"
        new_sq = td_path / "new.sqfs"
        root_dir = td_path / "rootfs"
        pf_path = td_path / "pseudo.txt"

        orig_sq.write_bytes(bytes(buf[sq_abs:sq_abs + orig_bytes_used]))
        orig_lln_txt = subprocess.check_output([unsquashfs, "-lln", str(orig_sq)], text=True)
        orig_meta = parse_lln(orig_lln_txt)

        rc = subprocess.run(
            [unsquashfs, "-no-exit-code", "-ignore-errors", "-d", str(root_dir), str(orig_sq)],
            capture_output=True, text=True,
        )
        if not (root_dir / "etc" / "init.d" / "wifi").exists():
            raise RuntimeError(f"unsquashfs failed: rc={rc.returncode}\n{rc.stderr}")

        # 3. Copy the 4 Wi-Fi/BT firmware files (mode 0644)
        fw_hashes = {}
        for dst_rel, data in fw_blobs.items():
            dst_p = root_dir / dst_rel
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            dst_p.write_bytes(data)
            os.chmod(dst_p, 0o644)
            fw_hashes[dst_rel] = {"size": len(data), "sha256": sha256(data)}

        # 3b. Symlink cyfmac43439-sdio.txt -> cyfmac43455-sdio.txt so isc_olnet patches 43455 NVRAM
        old_nvram = root_dir / NVRAM_E148_REL
        if old_nvram.exists() or old_nvram.is_symlink():
            old_nvram.unlink()
        os.symlink("cyfmac43455-sdio.txt", old_nvram)

        # 3c. Patch /usr/bin/blebridge oly_ble_mgt_open() retry limit: 10 (1.0 s) -> 50 (5.0 s, matches E144 0x10ac8)
        ble_p = root_dir / "usr" / "bin" / "blebridge"
        ble_buf = bytearray(ble_p.read_bytes())
        ble_expect = bytes.fromhex(BLEBRIDGE_BEFORE)
        ble_actual = bytes(ble_buf[BLEBRIDGE_PATCH_OFF:BLEBRIDGE_PATCH_OFF + 8])
        assert ble_actual == ble_expect, (
            f"blebridge @ 0x{BLEBRIDGE_PATCH_OFF:x}: expected {ble_expect.hex()}, got {ble_actual.hex()}"
        )
        ble_buf[BLEBRIDGE_PATCH_OFF:BLEBRIDGE_PATCH_OFF + 4] = bytes.fromhex(BLEBRIDGE_AFTER_INSN)
        ble_p.write_bytes(bytes(ble_buf))
        os.chmod(ble_p, 0o755)
        ble_sha = sha256(bytes(ble_buf))
        ble_patch_info = {
            "path": "usr/bin/blebridge",
            "offset": f"0x{BLEBRIDGE_PATCH_OFF:x}",
            "before": BLEBRIDGE_BEFORE[:8],
            "after": BLEBRIDGE_AFTER_INSN,
            "desc": "oly_ble_mgt_open retry limit cmp r3,#9 (1.0s) -> cmp r3,#49 (5.0s, matches E144 0x10ac8)",
            "sha256": ble_sha,
        }

        # 4. Update /etc/init.d/S99oly (untouched unless --diag is enabled)
        s99_sh = root_dir / "etc" / "init.d" / "S99oly"
        s99_txt = s99_sh.read_text("utf-8").replace("\r\n", "\n")
        if enable_diag:
            s99_anchor = "\t/usr/bin/sccore start &\n"
            assert s99_anchor in s99_txt, "Expected sccore start line not found in /etc/init.d/S99oly"
            s99_txt_new = s99_txt.replace(s99_anchor, s99_anchor + S99_DIAG_LINE, 1)
            s99_sh.write_bytes(s99_txt_new.encode("utf-8"))
            os.chmod(s99_sh, 0o755)
            s99_sh_sha = sha256(s99_txt_new.encode("utf-8"))
        else:
            s99_sh_sha = sha256(s99_sh.read_bytes())

        # 4b. Update /etc/init.d/wifi HCD_FILE -> BCM4345C0 (clean mode adds NO diagnostic logging)
        wifi_sh = root_dir / "etc" / "init.d" / "wifi"
        wifi_txt = wifi_sh.read_text("utf-8").replace("\r\n", "\n")
        old_line = f'HCD_FILE="/lib/firmware/{HCD_E148_NAME}"'
        new_line = f'HCD_FILE="/lib/firmware/{HCD_E144_NAME}"'
        assert old_line in wifi_txt, "Expected HCD_FILE line not found in /etc/init.d/wifi"
        wifi_txt_new = wifi_txt.replace(old_line, new_line, 1)
        if enable_diag:
            old_ble = "\t/usr/bin/blebridge &\n"
            new_ble = "\t/usr/bin/blebridge > /tmp/ble.log 2>&1 &\n"
            assert old_ble in wifi_txt_new, "Expected blebridge start line not found in /etc/init.d/wifi"
            wifi_txt_new = wifi_txt_new.replace(old_ble, new_ble, 1)
            wifi_anchor = "\t\telse\n\t\t\twts_func\n\t\tfi\n"
            assert wifi_anchor in wifi_txt_new, "Expected start() case block not found in /etc/init.d/wifi"
            wifi_txt_new = wifi_txt_new.replace(wifi_anchor, wifi_anchor + WIFI_DIAG_BLOCK, 1)
        wifi_sh.write_bytes(wifi_txt_new.encode("utf-8"))
        os.chmod(wifi_sh, 0o755)
        subprocess.run(["sh", "-n", str(wifi_sh)], check=True)
        wifi_sh_sha = sha256(wifi_txt_new.encode("utf-8"))

        # 4c. Optional firmware enhancements (--enhanced): currently Wi-Fi 5GHz unlock
        wifi_5g_info = None
        if enhanced:
            wl_test_p = root_dir / "usr" / "bin" / "wl_test"
            assert wl_test_p.is_file() and not wl_test_p.is_symlink(), (
                "Expected /usr/bin/wl_test regular ELF in E148 rootfs"
            )
            wl_test_orig_p = root_dir / "usr" / "bin" / "wl_test.orig"
            assert not wl_test_orig_p.exists(), "Unexpected pre-existing /usr/bin/wl_test.orig"
            os.rename(wl_test_p, wl_test_orig_p)
            os.chmod(wl_test_orig_p, 0o755)
            wl_script = build_wl_test_5g_script(debug=enable_diag)
            wl_test_p.write_bytes(wl_script)
            os.chmod(wl_test_p, 0o755)
            subprocess.run(["sh", "-n", str(wl_test_p)], check=True)

            # Also force isc_olnet's NVRAM ccode/regrev write to JP/0 so the 43455 firmware
            # provides active 5 GHz channels (otherwise ccode=XZ leaves 5 GHz passive).
            isc_p = root_dir / "usr" / "bin" / "isc_olnet"
            assert isc_p.is_file() and not isc_p.is_symlink(), "Expected /usr/bin/isc_olnet in E148 rootfs"
            isc_buf = bytearray(isc_p.read_bytes())
            isc_patches = []
            for p in ISC_OLNET_COUNTRY_PATCHES:
                off = p["offset"]
                before = p["before"]
                after = p["after"]
                assert len(before) == len(after), f"Patch length mismatch for {p['name']}"
                got = bytes(isc_buf[off:off + len(before)])
                assert got == before, (
                    f"isc_olnet patch {p['name']} @ 0x{off:x}: expected {before!r}, got {got!r}"
                )
                isc_buf[off:off + len(after)] = after
                isc_patches.append({
                    "name": p["name"],
                    "offset": f"0x{off:x}",
                    "before": before.hex(),
                    "after": after.hex(),
                })
            isc_p.write_bytes(bytes(isc_buf))
            os.chmod(isc_p, 0o755)
            wifi_5g_info = {
                "enabled": True,
                "mode": "auto-5g-with-2.4g-fallback",
                "preferred_5g_channels": list(WIFI_5G_SCAN_CHANNELS),
                "vht_center_seg0_idx": WIFI_5G_VHT_CENTER_SEG0_IDX,
                "fallback_2g": "/usr/bin/wl_test.orig ch_sel (chan 1/6/11)",
                "wl_test_script_sha256": sha256(wl_script),
                "wl_test_orig": "/usr/bin/wl_test.orig",
                "isc_olnet_sha256": sha256(bytes(isc_buf)),
                "isc_olnet_patches": isc_patches,
                "nvram_ccode_forced": "JP",
                "nvram_regrev_forced": 0,
                "note": "wl_test ch_sel selects least-crowded active 5GHz channel among 36/40/44/48 (2.4GHz fallback via wl_test.orig); isc_olnet NVRAM ccode/regrev forced to JP/0; isc_olnet then uses its stock hw_mode=a + ieee80211ac=1 + VHT80 hostapd path",
            }

        # 5. Replace E148 CYW4343A2 .hcd with relative symlink to BCM4345C0 .hcd for /usr/bin/blebridge
        old_hcd = root_dir / "lib" / "firmware" / HCD_E148_NAME
        if old_hcd.exists() or old_hcd.is_symlink():
            old_hcd.unlink()
        os.symlink(HCD_E144_NAME, old_hcd)

        # 6. Build pseudo-file for ALL device nodes, special modes, and non-root uid/gid entries
        replaced_with_symlink = {
            f"/lib/firmware/{HCD_E148_NAME}",
            f"/{NVRAM_E148_REL}",
        }
        pf_lines = []
        dev_count = 0
        override_count = 0
        for pth, meta in sorted(orig_meta.items()):
            ftype = meta["ftype"]
            mode_oct = f"{meta['mode']:o}"
            if ftype in ("c", "b"):
                pf_lines.append(f"{pth} {ftype} {mode_oct} {meta['uid']} {meta['gid']} {meta['maj']} {meta['min']}")
                dev_count += 1
            elif pth in replaced_with_symlink:
                continue
            elif ftype in ("d", "-") and (meta["uid"] != 0 or meta["gid"] != 0 or (meta["mode"] & 0o7000)):
                pf_lines.append(f"{pth} m {mode_oct} {meta['uid']} {meta['gid']}")
                override_count += 1
        pf_path.write_text("\n".join(pf_lines) + "\n", "utf-8")

        # 7. Strip macOS xattrs (if xattr tool is present) and repack SquashFS 4.0
        if shutil.which("xattr"):
            subprocess.run(["xattr", "-cr", str(root_dir)], check=False, stderr=subprocess.DEVNULL)

        def run_mksqfs(extra_flags: list[str]) -> tuple[bytes, int, int]:
            subprocess.run(
                [
                    mksquashfs, str(root_dir), str(new_sq),
                    "-comp", "lzo", "-b", "131072",
                    *extra_flags, "-no-tailends", "-exports",
                    "-all-root", "-pseudo-override", "-pf", str(pf_path),
                    "-noappend", "-quiet",
                ],
                check=True,
                stderr=subprocess.DEVNULL,
            )
            raw = new_sq.read_bytes()
            sq_flags = struct.unpack_from("<H", raw, 24)[0]
            sq_xattr = struct.unpack_from("<Q", raw, 56)[0]
            return raw, sq_flags, sq_xattr

        new_sq_raw, sq_flags, sq_xattr = run_mksqfs([])
        xattr_mode = "omitted_-no-xattrs"
        if sq_flags != 0x00C0 or sq_xattr != 0xFFFFFFFFFFFFFFFF:
            new_sq_raw, sq_flags, sq_xattr = run_mksqfs(["-no-xattrs"])
            xattr_mode = "-no-xattrs"
            assert sq_xattr == 0xFFFFFFFFFFFFFFFF, f"Unexpected xattr_id_table_start: {sq_xattr:#x}"

        padded_len = (len(new_sq_raw) + 0xFFF) & ~0xFFF
        assert padded_len <= E148_SQFS_MAX, (
            f"Repacked SquashFS too big: 0x{padded_len:x} > max 0x{E148_SQFS_MAX:x}"
        )

        # 8. Verify repacked SquashFS metadata & extracted files
        new_lln_txt = subprocess.check_output([unsquashfs, "-lln", str(new_sq)], text=True)
        new_meta = parse_lln(new_lln_txt)
        orig_devs = {k: v for k, v in orig_meta.items() if v["ftype"] in ("c", "b")}
        new_devs = {k: v for k, v in new_meta.items() if v["ftype"] in ("c", "b")}
        assert orig_devs == new_devs, (
            f"Device node mismatch! orig={len(orig_devs)} new={len(new_devs)}"
        )
        for pth in ("/bin/busybox", "/tmp", "/var/www", "/dev/fb0", "/dev/fb1", "/dev/fb2", "/dev/fb3"):
            assert new_meta[pth] == orig_meta[pth], f"Metadata mismatch at {pth}: {new_meta[pth]} != {orig_meta[pth]}"
        for pth in ("/etc/init.d/S99oly", "/etc/init.d/wifi", "/usr/bin/blebridge"):
            assert new_meta[pth]["ftype"] == "-" and new_meta[pth]["mode"] == 0o755, (
                f"Bad mode on {pth}: {new_meta[pth]}"
            )
        if wifi_5g_info is not None:
            for pth in ("/usr/bin/wl_test", "/usr/bin/wl_test.orig"):
                assert new_meta[pth]["ftype"] == "-" and new_meta[pth]["mode"] == 0o755, (
                    f"Bad mode on {pth}: {new_meta[pth]}"
                )
        hcd_link = new_meta[f"/lib/firmware/{HCD_E148_NAME}"]
        assert hcd_link["ftype"] == "l" and hcd_link["target"] == HCD_E144_NAME, f"Bad HCD symlink: {hcd_link}"
        nvram_link = new_meta[f"/{NVRAM_E148_REL}"]
        assert nvram_link["ftype"] == "l" and nvram_link["target"] == "cyfmac43455-sdio.txt", (
            f"Bad NVRAM symlink: {nvram_link}"
        )

        verify_dir = td_path / "verify_out"
        subprocess.run(
            [
                unsquashfs, "-no-exit-code", "-ignore-errors", "-d", str(verify_dir), str(new_sq),
                "etc/init.d/S99oly",
                "etc/init.d/wifi",
                "usr/bin/blebridge",
                "lib/firmware/cypress/cyfmac43455-sdio.bin",
                "lib/firmware/cypress/cyfmac43455-sdio.clm_blob",
                NVRAM_E144_REL,
                f"lib/firmware/{HCD_E144_NAME}",
                *( ["usr/bin/wl_test", "usr/bin/wl_test.orig", "usr/bin/isc_olnet"] if wifi_5g_info is not None else [] ),
            ],
            capture_output=True, text=True, check=False,
        )
        for dst_rel, meta in fw_hashes.items():
            got = (verify_dir / dst_rel).read_bytes()
            assert sha256(got) == meta["sha256"], f"Verify hash mismatch for {dst_rel}"
        assert sha256((verify_dir / "etc/init.d/S99oly").read_bytes()) == s99_sh_sha, "S99oly script mismatch"
        assert sha256((verify_dir / "etc/init.d/wifi").read_bytes()) == wifi_sh_sha, "wifi script mismatch"
        assert sha256((verify_dir / "usr/bin/blebridge").read_bytes()) == ble_sha, "blebridge binary mismatch"
        if wifi_5g_info is not None:
            got_script = (verify_dir / "usr/bin/wl_test").read_bytes()
            assert got_script == build_wl_test_5g_script(debug=enable_diag), "wl_test 5GHz wrapper mismatch"
            assert sha256(got_script) == wifi_5g_info["wl_test_script_sha256"], "wl_test wrapper SHA mismatch"
            assert (verify_dir / "usr/bin/wl_test.orig").read_bytes()[:4] == b"\x7fELF", "wl_test.orig is not ELF"
            got_isc = (verify_dir / "usr/bin/isc_olnet").read_bytes()
            assert sha256(got_isc) == wifi_5g_info["isc_olnet_sha256"], "isc_olnet SHA mismatch"
            for p in ISC_OLNET_COUNTRY_PATCHES:
                off = p["offset"]
                assert got_isc[off:off + len(p["after"])] == p["after"], (
                    f"isc_olnet NVRAM country patch {p['name']} missing in repacked rootfs"
                )

        # 9. Write into part[9] and update sub[5].size
        padded_sq = new_sq_raw + b"\x00" * (padded_len - len(new_sq_raw))
        buf[sq_abs:sq_abs + E148_SQFS_MAX] = b"\x00" * E148_SQFS_MAX
        buf[sq_abs:sq_abs + padded_len] = padded_sq
        struct.pack_into("<I", buf, E148_PART9_OFF + 0x74, padded_len)

        info = {
            "ifx_fw_release": IFX_FW_RELEASE,
            "diag_enabled": enable_diag,
            "orig_bytes_used": f"0x{orig_bytes_used:x}",
            "orig_sub5_size": f"0x{orig_sub5_size:x}",
            "new_bytes_used": f"0x{len(new_sq_raw):x}",
            "new_bytes_used_dec": len(new_sq_raw),
            "new_sub5_size_aligned": f"0x{padded_len:x}",
            "max_allowed": f"0x{E148_SQFS_MAX:x}",
            "superblock_flags": f"0x{sq_flags:04x}",
            "xattr_id_table_start": f"0x{sq_xattr:x}",
            "xattr_mode": xattr_mode,
            "device_nodes_preserved": dev_count,
            "mode_uid_overrides": override_count,
            "total_inodes_orig": len(orig_meta),
            "total_inodes_new": len(new_meta),
            "wifi_files": fw_hashes,
            "init_d_s99oly_sha256": s99_sh_sha,
            "init_d_wifi_sha256": wifi_sh_sha,
            "blebridge_patch": ble_patch_info,
            "hcd_symlink": f"/lib/firmware/{HCD_E148_NAME} -> {HCD_E144_NAME}",
            "nvram_symlink": f"/{NVRAM_E148_REL} -> cyfmac43455-sdio.txt",
            "wifi_5g": wifi_5g_info,
            "diag_logs": ["C:/ARMS99.TXT", "C:/ARMBOOT.TXT"] if enable_diag else [],
        }
    return bytes(buf), info


def main():
    parser = argparse.ArgumentParser(
        description="Build minimal-diff OM-5 Mk2 (E148 v1.1) -> OM-5 Mk1 (E144) firmware."
    )
    parser.add_argument("--e148", default="./firmware/OLY_E_148_1100_0000_0000.BIN", help="Path to stock E148 v1.1 .BIN")
    parser.add_argument("--e144", default="./firmware/OLY_E_144_1200_0000_0000.BIN", help="Path to stock E144 v1.2 .BIN")
    parser.add_argument("--ifx-dir", default="./third_party/ifx_v5.15.58_2023_0901", help="Dir with Infineon cyfmac43455-sdio.{bin,clm_blob}")
    parser.add_argument("--out-dir", default="./build", help="Output directory")
    parser.add_argument("--unsquashfs", default=None, help="Explicit path to unsquashfs")
    parser.add_argument("--mksquashfs", default=None, help="Explicit path to mksquashfs")
    parser.add_argument(
        "--model",
        choices=["1440", "1480"],
        default="1440",
        help=(
            "Container model code (default: 1440 for Bootloader DCOLYMP/E1449999.BIN flashing "
            "on both stock E144 and already-flashed E148; use 1480 only for MENU -> Firmware "
            "via OL_SALES on already-flashed E148)."
        ),
    )
    parser.add_argument(
        "--file-ver",
        default="9999",
        help=(
            "4-digit hex string used ONLY in the output filename (default: 9999, e.g. E1449999.BIN / E1489999.BIN). "
            "Internal 0x0100 block version is ALWAYS locked to stock v1.1 (0x1100)."
        ),
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--only-0100", action="store_true", help="Pack only 0x0100.")
    mode_grp.add_argument("--only-0106", action="store_true", help="Pack only 0x0106.")
    mode_grp.add_argument("--only-0100-0106", action="store_true", help="Pack only 0x0100 and 0x0106.")
    parser.add_argument(
        "--diag",
        action="store_true",
        help="Inject non-blocking SD-card diagnostic logs (C:/ARMS99.TXT, C:/ARMBOOT.TXT). Off by default.",
    )
    enh_grp = parser.add_argument_group("firmware enhancements (--enhanced)")
    enh_grp.add_argument(
        "--enhanced",
        action="store_true",
        help=(
            "Enable optional firmware enhancements (off by default). Currently: Wi-Fi 5GHz unlock - replace "
            "/usr/bin/wl_test with a ch_sel wrapper that prefers the least-crowded active non-DFS 5GHz channel "
            "among 36/40/44/48 and falls back to the stock 2.4GHz chooser; also forces isc_olnet NVRAM "
            "ccode/regrev to JP/0. Patches 0x0106 only. Future firmware enhancements belong under this flag."
        ),
    )
    args = parser.parse_args()

    if args.enhanced and args.only_0100:
        sys.exit("ERROR: --enhanced patches 0x0106 and cannot be combined with --only-0100")

    e148_path = Path(args.e148)
    e144_path = Path(args.e144)
    ifx_dir = Path(args.ifx_dir)
    out_dir = Path(args.out_dir)
    unpacked_dir = out_dir / "unpacked"

    if not e148_path.is_file():
        sys.exit(f"ERROR: Missing stock E148 firmware: {e148_path}")
    if not e144_path.is_file():
        sys.exit(f"ERROR: Missing stock E144 firmware: {e144_path}")

    target_model = bytes.fromhex(args.model)
    file_ver_str = args.file_ver.upper()
    if len(file_ver_str) != 4:
        sys.exit(f"ERROR: Invalid --file-ver {args.file_ver!r} (expected exactly 4 hex digits)")
    try:
        int(file_ver_str, 16)
    except ValueError:
        sys.exit(f"ERROR: Invalid --file-ver {args.file_ver!r} (expected 4 hex digits)")
    prefix = "E148" if args.model == "1480" else "E144"
    out_bin_name = f"{prefix}{file_ver_str}.BIN"
    if args.only_0100:
        blocks_mode = "only-0100"
    elif args.only_0106:
        blocks_mode = "only-0106"
    elif args.only_0100_0106:
        blocks_mode = "only-0100-0106"
    else:
        blocks_mode = "full-4-blocks"

    out_dir.mkdir(parents=True, exist_ok=True)
    unpacked_dir.mkdir(parents=True, exist_ok=True)

    print("[1/5] Reading & verifying stock firmwares (read-only)...")
    e148_raw = e148_path.read_bytes()
    e144_raw = e144_path.read_bytes()
    e148_sha = sha256(e148_raw)
    e144_sha = sha256(e144_raw)
    assert e148_sha == EXPECTED_SHA256["e148"], f"Unexpected E148 SHA-256: {e148_sha}"
    assert e144_sha == EXPECTED_SHA256["e144"], f"Unexpected E144 SHA-256: {e144_sha}"
    e148_blocks = {b["flags"]: b for b in parse_bin_blocks(e148_raw)}
    e144_blocks = {b["flags"]: b for b in parse_bin_blocks(e144_raw)}
    assert set(e148_blocks) == {0x0100, 0x0101, 0x0106, 0x010E, 0x0102}
    stock_0100_ver = e148_blocks[0x0100]["ver"]
    assert stock_0100_ver == 0x1100, f"Unexpected stock E148 0x0100 version: 0x{stock_0100_ver:04x} (expected 0x1100)"

    print("[2/5] Patching E148 0x0100 (37 sites: acc + sound/guard + Wi-Fi/BT + PER_IOEXP)...")
    main_dec, main_patches = patch_e148_main(e148_blocks[0x0100]["body"])
    print(f"      Applied {len(main_patches)} patches cleanly.")

    print("[3/5] Preparing E148 0x0101 (unmodified) and 0x0102 (trim trailing zeros)...")
    res_dec = e148_blocks[0x0101]["body"]
    pics_orig = e148_blocks[0x0102]["body"]
    assert all(x == 0 for x in pics_orig[E148_PICS_TRIM_LEN:]), "Non-zero byte in 0x0102 trim region!"
    pics_dec = pics_orig[:E148_PICS_TRIM_LEN]
    print(f"      0x0102 trimmed 0x{len(pics_orig):x} -> 0x{len(pics_dec):x} (ends 0x{0x45c20000+len(pics_dec)+64:08x} < 0x463c0000).")

    if args.only_0100:
        print("[4/5] Skipping E148 0x0106 SquashFS repack (--only-0100).")
        data_dec = None
        sqfs_info = {"skipped": True, "reason": "only-0100"}
    else:
        unsquashfs = find_tool("unsquashfs", args.unsquashfs)
        mksquashfs = find_tool("mksquashfs", args.mksquashfs)
        mode_lbl = "DIAG" if args.diag else "CLEAN"
        if args.enhanced:
            mode_lbl += "+ENHANCED(WIFI5G-auto)"
        print(f"[4/5] Repacking E148 0x0106 part[9] SquashFS ({mode_lbl}: IFX cyfmac43455 + BCM4345C0 + blebridge 5s)...")
        data_dec, sqfs_info = patch_e148_data(
            e148_blocks[0x0106]["body"],
            e144_blocks[0x0106]["body"],
            ifx_dir,
            unsquashfs,
            mksquashfs,
            args.diag,
            enhanced=args.enhanced,
        )
        print(
            f"      SquashFS verified: {sqfs_info['new_bytes_used_dec']} B "
            f"(aligned {sqfs_info['new_sub5_size_aligned']} <= {sqfs_info['max_allowed']}), "
            f"flags={sqfs_info['superblock_flags']} ({sqfs_info['xattr_mode']}), "
            f"{sqfs_info['device_nodes_preserved']} device nodes, "
            f"{sqfs_info['mode_uid_overrides']} overrides."
        )

    if args.only_0100:
        out_specs = [
            ("00_0100_main.decoded.bin", 0x0100, stock_0100_ver, e148_blocks[0x0100]["load"], main_dec),
        ]
        omitted_blocks = ["0x0101 (untouched)", "0x0106 (untouched)", "0x0102 (untouched)", "0x010e (keep stock E144)"]
    elif args.only_0106:
        print(
            "NOTE: --only-0106 omits 0x0100. Under Bootloader flashing (DCOLYMP/E1449999.BIN, model=1440), "
            "the Bootloader compares trailer checksums and does not check ver; under MENU -> Firmware (OL_SALES/E1489999.BIN), "
            "the updater may skip it unless 0x0100 is included (--only-0100-0106 --model 1480; internal 0x0100 ver stays 0x1100)."
        )
        out_specs = [
            ("02_0106_data.decoded.bin", 0x0106, e148_blocks[0x0106]["ver"], e148_blocks[0x0106]["load"], data_dec),
        ]
        omitted_blocks = ["0x0100 (untouched)", "0x0101 (untouched)", "0x0102 (untouched)", "0x010e (keep stock E144)"]
    elif args.only_0100_0106:
        out_specs = [
            ("00_0100_main.decoded.bin", 0x0100, stock_0100_ver, e148_blocks[0x0100]["load"], main_dec),
            ("02_0106_data.decoded.bin", 0x0106, e148_blocks[0x0106]["ver"], e148_blocks[0x0106]["load"], data_dec),
        ]
        omitted_blocks = ["0x0101 (untouched)", "0x0102 (untouched)", "0x010e (keep stock E144)"]
    else:
        out_specs = [
            ("00_0100_main.decoded.bin", 0x0100, stock_0100_ver, e148_blocks[0x0100]["load"], main_dec),
            ("01_0101_res.decoded.bin",  0x0101, e148_blocks[0x0101]["ver"], e148_blocks[0x0101]["load"], res_dec),
            ("02_0106_data.decoded.bin", 0x0106, e148_blocks[0x0106]["ver"], e148_blocks[0x0106]["load"], data_dec),
            ("04_0102_pics.decoded.bin", 0x0102, e148_blocks[0x0102]["ver"], e148_blocks[0x0102]["load"], pics_dec),
        ]
        omitted_blocks = ["0x010e (keep stock E144)"]

    print(
        f"[5/5] Packing {out_bin_name} "
        f"(model=0x{args.model}, internal_0100_ver=0x{stock_0100_ver:04x}, file_ver={file_ver_str}, "
        f"mode={blocks_mode}, diag={args.diag})..."
    )
    container = bytearray()
    packed_meta = []
    for fname, flags, blk_ver, load, body in out_specs:
        (unpacked_dir / fname).write_bytes(body)
        blk = pack_block(b"OE", target_model, load, blk_ver, flags, body)
        container.extend(blk)
        packed_meta.append({
            "file": fname,
            "flags": f"0x{flags:04x}",
            "ver": f"0x{blk_ver:04x}",
            "load": f"0x{load:08x}",
            "len": len(body),
            "len_hex": f"0x{len(body):x}",
            "container_end": f"0x{load + len(body) + 64:08x}",
            "sha256": sha256(body),
            "_load": load,
            "_len": len(body),
            "_flags": flags,
        })

    check_guards_and_overlaps([{"flags": m["_flags"], "load": m["_load"], "len": m["_len"]} for m in packed_meta])
    for m in packed_meta:
        del m["_load"], m["_len"], m["_flags"]

    out_bin = out_dir / out_bin_name
    out_bin.write_bytes(bytes(container))
    out_sha = sha256(bytes(container))

    manifest = {
        "output_bin": out_bin_name,
        "output_size": len(container),
        "output_sha256": out_sha,
        "target_model": f"0x{args.model}",
        "internal_0100_version": f"0x{stock_0100_ver:04x}",
        "filename_version": file_ver_str,
        "blocks_mode": blocks_mode,
        "enhanced_enabled": args.enhanced,
        "diag_enabled": args.diag,
        "omitted_blocks": omitted_blocks,
        "source_e148_sha256": e148_sha,
        "source_e144_sha256": e144_sha,
        "main_patches": main_patches,
        "squashfs_repack": sqfs_info,
        "blocks": packed_meta,
    }
    manifest_path = out_dir / "build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")

    print(f"DONE: {out_bin} ({len(container)} B, sha256={out_sha})")
    print(f"      Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
