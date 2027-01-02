#!/usr/bin/env python3
"""Standalone container & patch verifier for built OM-5fake2 (.BIN) images.

Verifies:
  - Container framing, head/tail parity, 32-bit additive checksums, exact file length
  - 0x010e is omitted and no block overlaps E144 protected Flash regions (BL/NVRAM, SOUND.BIN)
  - If 0x0100 present: all 39 MN10300 patch sites match expected post-patch bytes, and the 4 OMKit
    loader sites are either all enabled (--enhanced) or all stock (clean), never partial
  - If 0x0106 present: part[9] SquashFS magic/flags/alignment, 203 device nodes, 4 firmware blobs,
    both symlinks, blebridge 5s retry patch @ 0xa870, `sh -n` on /etc/init.d/wifi, and unmodified
    stock /usr/bin/wl_test & /usr/bin/isc_olnet (5 GHz Wi-Fi lives in OMKIT/EXT/SUPEROM5.OMX)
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


def verify_0100(body: bytes, expect_enhanced: bool | None):
    for p in b.E148_MAIN_PATCHES:
        off = p["va"] - b.BASE_RAM
        want = bytes.fromhex(p["after"])
        got = body[off:off + len(want)]
        if got != want:
            raise AssertionError(
                f"0x0100 patch {p['name']} @ 0x{p['va']:08x}: expected {want.hex()}, got {got.hex()}"
            )
    print(f"  [PASS] 0x0100: all {len(b.E148_MAIN_PATCHES)} MN10300 patch sites verified")

    omk_after_hits = 0
    omk_before_hits = 0
    for p in b.OMKIT_LOADER_PATCHES:
        off = p["va"] - b.BASE_RAM
        before = bytes.fromhex(p["before"])
        after = bytes.fromhex(p["after"])
        got = body[off:off + len(after)]
        if got == after:
            omk_after_hits += 1
        elif got == before:
            omk_before_hits += 1
        else:
            raise AssertionError(
                f"0x0100 OMKit loader {p['name']} @ 0x{p['va']:08x}: unexpected bytes {got[:16].hex()}..."
            )
    n_omk = len(b.OMKIT_LOADER_PATCHES)
    if omk_after_hits == n_omk:
        omk_present = True
    elif omk_before_hits == n_omk:
        omk_present = False
    else:
        raise AssertionError(
            f"0x0100 OMKit loader is partially applied! after={omk_after_hits}, before={omk_before_hits}"
        )
    if expect_enhanced is True and not omk_present:
        raise AssertionError("Expected --enhanced OMKit loader in 0x0100, but all 4 sites are stock!")
    if expect_enhanced is False and omk_present:
        raise AssertionError("Expected clean 0x0100 without OMKit loader, but OMKit loader is present!")
    state = "ENABLED" if omk_present else "ABSENT (clean)"
    print(
        f"  [PASS] 0x0100: OMKit loader (om5m2/fw1100, {n_omk} sites / "
        f"{b.OMKIT_LOADER_INFO['total_bytes']} B): {state}"
    )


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

        assert "/usr/bin/wl_test.orig" not in meta, (
            "Unexpected /usr/bin/wl_test.orig in 0x0106 (5 GHz belongs in OMKIT/EXT/SUPEROM5.OMX, not Flash)"
        )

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
            "usr/bin/wl_test",
            "usr/bin/isc_olnet",
            "lib/firmware/cypress/cyfmac43455-sdio.bin",
            "lib/firmware/cypress/cyfmac43455-sdio.clm_blob",
            b.NVRAM_E144_REL,
            f"lib/firmware/{b.HCD_E144_NAME}",
        ]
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

        # Verify usr/bin/wl_test and usr/bin/isc_olnet remain unmodified stock ELFs
        wl_bytes = (ext_p / "usr/bin/wl_test").read_bytes()
        assert wl_bytes[:4] == b"\x7fELF", "usr/bin/wl_test is not stock ELF"
        got_wl_sha = b.sha256(wl_bytes)
        assert got_wl_sha == b.STOCK_WL_TEST_SHA256, (
            f"usr/bin/wl_test SHA-256 mismatch: expected {b.STOCK_WL_TEST_SHA256}, got {got_wl_sha}"
        )
        isc_bytes = (ext_p / "usr/bin/isc_olnet").read_bytes()
        for label, off, want in b.STOCK_ISC_OLNET_NVRAM_FMT:
            got = isc_bytes[off:off + len(want)]
            assert got == want, (
                f"usr/bin/isc_olnet NVRAM {label} @ 0x{off:x}: expected stock {want!r}, got {got!r}"
            )
        print("  [PASS] 0x0106 usr/bin/wl_test and usr/bin/isc_olnet unmodified (stock)")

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
    egrp = parser.add_mutually_exclusive_group()
    egrp.add_argument("--expect-enhanced", action="store_true", help="Fail if OMKit loader is missing in 0x0100")
    egrp.add_argument("--expect-no-enhanced", action="store_true", help="Fail if OMKit loader is present in 0x0100")
    args = parser.parse_args()

    bin_path = Path(args.bin_path)
    if not bin_path.is_file():
        sys.exit(f"ERROR: File not found: {bin_path}")

    expect_clean = True if args.expect_clean else (False if args.expect_diag else None)
    expect_enhanced = True if args.expect_enhanced else (False if args.expect_no_enhanced else None)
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
        verify_0100(by_flag[0x0100]["body"], expect_enhanced)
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
