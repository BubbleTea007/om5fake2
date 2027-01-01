#!/usr/bin/env python3
"""Standalone container & patch verifier for built OM-5fake2 (.BIN) images.

Verifies:
  - Container framing, head/tail parity, 32-bit additive checksums, exact file length
  - 0x010e is omitted and no block overlaps E144 protected Flash regions (BL/NVRAM, SOUND.BIN)
  - If 0x0100 present: all 37 MN10300 patch sites match expected post-patch bytes
  - If 0x0106 present: part[9] SquashFS magic/flags/alignment, 203 device nodes, 4 firmware blobs,
    both symlinks, blebridge 5s retry patch @ 0xa870, and `sh -n` on /etc/init.d/wifi
  - If built with --enhanced (Wi-Fi 5GHz enhancement): /usr/bin/wl_test is a 0755 shell wrapper that
    scans active 5GHz channels 36/40/44/48 and falls back to stock /usr/bin/wl_test.orig (2.4GHz),
    wl_test.orig is the original ELF binary, and isc_olnet's NVRAM ccode/regrev format strings are
    patched to JP/0
"""
from __future__ import annotations

import argparse
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import build_om5fake2 as b


def verify_0100(body: bytes):
    for p in b.E148_MAIN_PATCHES:
        off = p["va"] - b.BASE_RAM
        want = bytes.fromhex(p["after"])
        got = body[off:off + len(want)]
        if got != want:
            raise AssertionError(
                f"0x0100 patch {p['name']} @ 0x{p['va']:08x}: expected {want.hex()}, got {got.hex()}"
            )
    print(f"  [PASS] 0x0100: all {len(b.E148_MAIN_PATCHES)} MN10300 patch sites verified")


def verify_0106(body: bytes, unsquashfs: str, expect_clean: bool | None):
    sq_abs = b.E148_PART9_OFF + b.E148_SQFS_REL
    magic = body[sq_abs:sq_abs + 4]
    if magic != b"hsqs":
        raise AssertionError(f"Bad SquashFS magic at 0x{sq_abs:x}: {magic!r}")
    sq_flags = struct.unpack_from("<H", body, sq_abs + 24)[0]
    bytes_used = struct.unpack_from("<Q", body, sq_abs + 40)[0]
    xattr_tbl = struct.unpack_from("<Q", body, sq_abs + 56)[0]
    sub5_size = struct.unpack_from("<I", body, b.E148_PART9_OFF + 0x74)[0]

    assert sq_flags == 0x00C0, f"Unexpected SquashFS flags: 0x{sq_flags:04x}"
    assert xattr_tbl == 0xFFFFFFFFFFFFFFFF, f"Unexpected xattr_id_table_start: 0x{xattr_tbl:x}"
    assert sub5_size % 0x1000 == 0, f"sub[5].size not 4 KiB aligned: 0x{sub5_size:x}"
    assert bytes_used <= sub5_size <= b.E148_SQFS_MAX, (
        f"SquashFS size out of bounds: bytes_used=0x{bytes_used:x}, sub5=0x{sub5_size:x}, max=0x{b.E148_SQFS_MAX:x}"
    )
    print(f"  [PASS] 0x0106 SquashFS header: flags=0x{sq_flags:04x}, bytes_used=0x{bytes_used:x}, sub5=0x{sub5_size:x}")

    with tempfile.TemporaryDirectory(prefix="om5fake2_verify_") as td:
        td_p = Path(td)
        sq_p = td_p / "part9.sqfs"
        sq_p.write_bytes(body[sq_abs:sq_abs + bytes_used])

        lln_txt = subprocess.check_output([unsquashfs, "-lln", str(sq_p)], text=True)
        meta = b.parse_lln(lln_txt)
        devs = {k: v for k, v in meta.items() if v["ftype"] in ("c", "b")}
        assert len(devs) == 203, f"Expected 203 device nodes, got {len(devs)}"
        print(f"  [PASS] 0x0106 device nodes preserved: {len(devs)}")

        for pth in ("/etc/init.d/S99oly", "/etc/init.d/wifi", "/usr/bin/blebridge"):
            assert meta[pth]["ftype"] == "-" and meta[pth]["mode"] == 0o755, f"Bad mode at {pth}: {meta[pth]}"

        has_wifi_5g = "/usr/bin/wl_test.orig" in meta
        if has_wifi_5g:
            for pth in ("/usr/bin/wl_test", "/usr/bin/wl_test.orig"):
                assert pth in meta and meta[pth]["ftype"] == "-" and meta[pth]["mode"] == 0o755, (
                    f"Bad Wi-Fi 5GHz wl_test file at {pth}: {meta.get(pth)}"
                )
            print("  [PASS] 0x0106 Wi-Fi 5GHz wl_test wrapper + wl_test.orig metadata verified")

        hcd_link = meta[f"/lib/firmware/{b.HCD_E148_NAME}"]
        assert hcd_link["ftype"] == "l" and hcd_link["target"] == b.HCD_E144_NAME, f"Bad HCD symlink: {hcd_link}"
        nvram_link = meta[f"/{b.NVRAM_E148_REL}"]
        assert nvram_link["ftype"] == "l" and nvram_link["target"] == "cyfmac43455-sdio.txt", f"Bad NVRAM symlink: {nvram_link}"
        print("  [PASS] 0x0106 symlinks verified (HCD + NVRAM)")

        ext_p = td_p / "ext"
        extract_list = [
            "etc/init.d/S99oly",
            "etc/init.d/wifi",
            "usr/bin/blebridge",
            "lib/firmware/cypress/cyfmac43455-sdio.bin",
            "lib/firmware/cypress/cyfmac43455-sdio.clm_blob",
            b.NVRAM_E144_REL,
            f"lib/firmware/{b.HCD_E144_NAME}",
        ]
        if has_wifi_5g:
            extract_list += ["usr/bin/wl_test", "usr/bin/wl_test.orig", "usr/bin/isc_olnet"]
        subprocess.run(
            [unsquashfs, "-no-exit-code", "-ignore-errors", "-d", str(ext_p), str(sq_p), *extract_list],
            capture_output=True, text=True, check=False,
        )

        # Verify all 4 Wi-Fi/BT firmware blobs
        for rel, key in [
            ("lib/firmware/cypress/cyfmac43455-sdio.bin", "cyfmac43455-sdio.bin"),
            ("lib/firmware/cypress/cyfmac43455-sdio.clm_blob", "cyfmac43455-sdio.clm_blob"),
            (b.NVRAM_E144_REL, "cyfmac43455-sdio.txt"),
            (f"lib/firmware/{b.HCD_E144_NAME}", b.HCD_E144_NAME),
        ]:
            got_sha = b.sha256((ext_p / rel).read_bytes())
            assert got_sha == b.EXPECTED_SHA256[key], f"SHA-256 mismatch for {rel}: {got_sha}"
        print("  [PASS] 0x0106 firmware blobs SHA-256 verified (4/4)")

        # Verify blebridge 5.0 s retry patch
        ble_bytes = (ext_p / "usr/bin/blebridge").read_bytes()
        want_ble = bytes.fromhex(b.BLEBRIDGE_AFTER_INSN + b.BLEBRIDGE_BEFORE[8:])
        got_ble = ble_bytes[b.BLEBRIDGE_PATCH_OFF:b.BLEBRIDGE_PATCH_OFF + 8]
        assert got_ble == want_ble, f"blebridge @ 0x{b.BLEBRIDGE_PATCH_OFF:x}: expected {want_ble.hex()}, got {got_ble.hex()}"
        print(f"  [PASS] 0x0106 blebridge @ 0x{b.BLEBRIDGE_PATCH_OFF:x}: {got_ble.hex()} (cmp r3, #49; ble)")

        if has_wifi_5g:
            wl_path = ext_p / "usr/bin/wl_test"
            subprocess.run(["sh", "-n", str(wl_path)], check=True)
            wl_txt = wl_path.read_text("utf-8")
            assert wl_txt.startswith("#!/bin/sh\n"), "wl_test 5GHz wrapper is not a shell script"
            for needle in (
                "ch_sel)",
                "wl chan_info",
                "/A Band/",
                "!/Restricted/",
                "!/Passive/",
                "(36|40|44|48)",
                "5g chosen:",
                'exit "$CHOSEN"',
                "exit 11",
                'exec /usr/bin/wl_test.orig "$@"',
            ):
                assert needle in wl_txt, f"wl_test 5GHz wrapper missing {needle!r}"
            wl_code = "\n".join(ln for ln in wl_txt.splitlines() if not ln.lstrip().startswith("#"))
            assert "wl scanresults" not in wl_code and "wl scan" not in wl_code, (
                "wl_test wrapper must not call wl scan/scanresults (brcmfmac dcmd overflow)"
            )
            orig_hdr = (ext_p / "usr/bin/wl_test.orig").read_bytes()[:4]
            assert orig_hdr == b"\x7fELF", "wl_test.orig is not an ELF binary"
            print(
                "  [PASS] 0x0106 Wi-Fi 5GHz unlock: wl_test ch_sel picks first active 36/40/44/48 "
                "(VHT80 seg0=42) via wl chan_info with direct 2.4GHz ch 11 fallback"
            )
            isc_bytes = (ext_p / "usr/bin/isc_olnet").read_bytes()
            for p in b.ISC_OLNET_COUNTRY_PATCHES:
                off = p["offset"]
                got = isc_bytes[off:off + len(p["after"])]
                assert got == p["after"], (
                    f"isc_olnet NVRAM country patch {p['name']} @ 0x{off:x}: expected {p['after']!r}, got {got!r}"
                )
            print("  [PASS] 0x0106 isc_olnet NVRAM country patch verified (ccode=JP, regrev=0)")

        # Verify init scripts
        wifi_p = ext_p / "etc/init.d/wifi"
        subprocess.run(["sh", "-n", str(wifi_p)], check=True)
        wifi_txt = wifi_p.read_text("utf-8")
        s99_txt = (ext_p / "etc/init.d/S99oly").read_text("utf-8")
        assert f'HCD_FILE="/lib/firmware/{b.HCD_E144_NAME}"' in wifi_txt, "HCD_FILE not updated in /etc/init.d/wifi"
        assert "#\tmodprobe mn-sdmmc\n" in wifi_txt and "\n\tmodprobe mn-sdmmc\n" not in wifi_txt, (
            "Expected 'modprobe mn-sdmmc' to be commented out in /etc/init.d/wifi"
        )
        print("  [PASS] 0x0106 /etc/init.d/wifi defers mn-sdmmc loading to isc_olnet")
        has_diag = (
            ("ARMS99.TXT" in s99_txt)
            or ("ARMBOOT.TXT" in wifi_txt)
            or ("/tmp/ble.log" in wifi_txt)
        )
        if expect_clean is True and has_diag:
            raise AssertionError("Expected clean build without diagnostic ARMS99/ARMBOOT logging, but found it!")
        if expect_clean is False and not has_diag:
            raise AssertionError("Expected --diag build with ARMS99/ARMBOOT logging, but none found!")
        print(f"  [PASS] 0x0106 init scripts syntax OK (diag_logging={'ON' if has_diag else 'OFF'})")


def main():
    parser = argparse.ArgumentParser(description="Verify built OM-5fake2 .BIN container and patches.")
    parser.add_argument("bin_path", help="Path to built .BIN file")
    parser.add_argument("--unsquashfs", default=None, help="Explicit path to unsquashfs")
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument("--expect-clean", action="store_true", help="Fail if SD-card diag logging is present")
    grp.add_argument("--expect-diag", action="store_true", help="Fail if SD-card diag logging is missing")
    args = parser.parse_args()

    bin_path = Path(args.bin_path)
    if not bin_path.is_file():
        sys.exit(f"ERROR: File not found: {bin_path}")

    expect_clean = True if args.expect_clean else (False if args.expect_diag else None)
    raw = bin_path.read_bytes()
    print(f"Verifying {bin_path} ({len(raw)} B, sha256={b.sha256(raw)})")

    blocks = b.parse_bin_blocks(raw)
    if not blocks:
        raise AssertionError("No valid blocks found in container")

    flags_list = [blk["flags"] for blk in blocks]
    assert 0x010E not in flags_list, "SAFETY FAIL: 0x010e must NEVER be included!"
    b.check_guards_and_overlaps(blocks)
    print(f"  [PASS] Container structure, checksums, exact length, guards ({len(blocks)} blocks, 0x010e omitted)")

    for blk in blocks:
        print(
            f"         - 0x{blk['flags']:04x} model={blk['model'].hex()} ver=0x{blk['ver']:04x} "
            f"load=0x{blk['load']:08x} len=0x{blk['len']:x} end=0x{blk['load'] + blk['len'] + 64:08x}"
        )

    by_flag = {blk["flags"]: blk for blk in blocks}
    if 0x0100 in by_flag:
        ver_0100 = by_flag[0x0100]["ver"]
        assert ver_0100 == 0x1100, (
            f"0x0100 internal version mismatch: expected 0x1100 (stock v1.1), got 0x{ver_0100:04x}"
        )
        print(f"  [PASS] 0x0100 internal version preserved: 0x{ver_0100:04x} (v1.1)")
        verify_0100(by_flag[0x0100]["body"])
    if 0x0106 in by_flag:
        unsquashfs = b.find_tool("unsquashfs", args.unsquashfs)
        verify_0106(by_flag[0x0106]["body"], unsquashfs, expect_clean)
    if 0x0102 in by_flag:
        end_0102 = by_flag[0x0102]["load"] + by_flag[0x0102]["len"] + 64
        assert end_0102 <= 0x463C0000, f"0x0102 ends at 0x{end_0102:08x} >= SOUND.BIN 0x463c0000!"
        print(f"  [PASS] 0x0102 ends at 0x{end_0102:08x} (margin 0x{0x463C0000 - end_0102:x} before SOUND.BIN)")

    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
