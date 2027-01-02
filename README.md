# om5fake2

**中文** | [English](README.en.md)

将 **OM-5 Mark II (`E148` v1.1)** 官方固件以**最小差异（minimal-diff）**方式移植到 **OM-5 Mark I (`E144`)** 真机硬件上的可复现补丁脚本与技术文档。

保留 `E148` 主固件代码、`Linux 5.10.197` 内核、`brcmfmac v5.15.58` 驱动及应用层，包含以下适配与可选增强：

- **Flash `SOUND.BIN` 窗口对齐**（`0x0100` 18 处地址重定位 + `0x0102` 末尾空零裁剪）
- **加速度计适配**（`LSM6DSO/DSV 0x70` → `LSM6DS3/L 0x6a`，4 处）
- **Wi-Fi/BT 上下电与 `SDIF2` 适配**（6 处）
- **IO 扩展芯片 `PER_IOEXP` 驱动替换**（`TCA6408A 0x40` → `BU18508 0x1C`，9 处）
- **ARM Linux `0x0106` SquashFS 无线固件替换与 `mn-sdmmc` 延迟加载**（Infineon `cyfmac43455-sdio` + 原厂 `E144` NVRAM/`.hcd` + 2 个符号链接 + `/etc/init.d/wifi`）
- **蓝牙 `usr/bin/blebridge` 超时补丁**（4 字节）
- **可选增强 `--enhanced`（默认关闭）**：在 `0x0100` 嵌入 **OMKit (`om5m2/fw1100` release)** SD 卡插件加载器（4 处，363 B；`0x0106` 保持纯净），可免刷机加载 `LIVEND`、`FILMLOOK`、`CREATPRF` 及本仓库自带的 `WIFI5G.OMX`（纯 RAM 解锁 Wi-Fi 5 GHz / 802.11ac VHT80）与 `SHUTTER.OMX`（纯 RAM 解锁机械连拍 `10 fps`、ProCap L 全镜头、ProCap 预拍最高 `32` 张）

## 真机验证状态

已在 **OM-5 Mark I (`E144`)** 真机验证：

| 项目 | 状态 |
|---|---|
| 开机 / 菜单 / 拍摄 / 关机（`CP` 默认映射至 `+/-` 曝光补偿键） | ✅ 正常 |
| 加速度计（`LSM6DS3/L 0x6a`）& 声音区（`SOUND.BIN`） | ✅ 正常 |
| Wi-Fi（开机首次连接、OI.Share 控制与原图下载） | ✅ 正常 |
| Wi-Fi 5 GHz / VHT80（`WIFI5G.OMX`，仅 E144） | ✅ 正常（802.11ac / `433.3 Mbps` PHY） |
| 快门与 ProCap（`SHUTTER.OMX`：机械连拍 `10 fps` / ProCap L 全镜头 / 预拍 `32` 张 + 拔卡回退） | ✅ 正常 |
| OMKit 加载器（`--enhanced`）+ `CREATPRF`/`FILMLOOK`/`LIVEND` | ✅ 正常（`ND32`/`ND64`、`FILMLOOK` 实拍通过） |
| 蓝牙发现 / 配对 / 断开 | ✅ 正常 |

## ⚠️ 免责声明与安全红线

1. **本仓库不包含任何官方固件、专有二进制或个人备份文件**，请自行合法获取。
2. **刷机有变砖风险**，操作前请先完整备份真机的 `BL_NVRAM.BIN` 与 `SOUND.BIN`。
3. 构建与校验脚本强制保护以下边界：
   - **永不修改/覆盖** `0x40000000..0x40780000`（Bootloader + F1/F2 + NVRAM）
   - **永不修改/覆盖** `0x463c0000..0x469e0000`（真机 `SOUND.BIN`）
   - **始终省略 `0x010e`**（保留 `E144` 原厂）

## 环境与输入

### 工具依赖
- Python 3.8+（仅标准库）
- `squashfs-tools >= 4.5`（`unsquashfs`、`mksquashfs`，需支持 `-pseudo-override` 与 LZO；macOS 可用 `brew install squashfs`）
- POSIX `sh`
- （可选）Node.js 与 `om-emu`

### 输入文件与 SHA-256

| 文件 | 默认路径 | SHA-256 |
|---|---|---|
| OM-5 Mk2 官方固件 v1.1 | `firmware/OLY_E_148_1100_0000_0000.BIN` | `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637` |
| OM-5 Mk1 官方固件 v1.2 | `firmware/OLY_E_144_1200_0000_0000.BIN` | `a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11` |
| Infineon `cyfmac43455-sdio.bin` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.bin` | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| Infineon `cyfmac43455-sdio.clm_blob` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.clm_blob` | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |

> `cyfmac43455-sdio.txt` 与 `BCM4345C0_003.001.025.0144.0266.hcd` 会在构建时自动从 `E144` 官方固件 initrd 提取并校验。

## 快速开始

### 1. 构建固件

默认输出纯净版（无诊断日志、`--enhanced` 关闭、`--model 1440`、`--file-ver 9999`），内部 `0x0100 ver` 固定为 `0x1100`（`Version 1.1`）：

```bash
# 完整 4 块构建（推荐，生成 build/E1449999.BIN）
python3 scripts/build_om5fake2.py

# 仅更新 0x0100 + 0x0106
python3 scripts/build_om5fake2.py --only-0100-0106

# 启用可选增强（嵌入 OMKit om5m2/fw1100 加载器，0x0106 保持纯净）
python3 scripts/build_om5fake2.py --enhanced

# 附加 ARM Linux / 无线运行诊断日志（写入 C:/ARMS99.TXT 与 C:/ARMBOOT.TXT）
python3 scripts/build_om5fake2.py --diag
```

自定义路径参数：`--e148`、`--e144`、`--ifx-dir`、`--out-dir`。

#### 可选：编译 `WIFI5G.OMX` / `SHUTTER.OMX` 插件（纯 RAM 扩展）

需 `mn10300-elf` 工具链、Python 3.10+ 及 OMKit 源码树：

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

将生成的 `WIFI5G.OMX` 与 `SHUTTER.OMX` 放入 SD 卡 `OMKIT/EXT/`，并在 `OMKIT/OMKIT.INI` 中添加：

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

### 2. 离线校验

```bash
# 纯净版
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-no-enhanced
# --enhanced 版（含 OMKit 加载器）
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-enhanced
```

校验通过会输出 `ALL CHECKS PASSED`。

### 3. （可选）`om-emu` 仿真回归

需要本地 `om-emu` 与真机导出的 `0x620000` 字节 `E144` `SOUND.BIN`（无此环境可跳过）：

```bash
node scripts/verify_emu.mjs \
  --om-emu /path/to/om-emu \
  --fw-dir ./firmware \
  --manifest ./build/build_manifest.json \
  --sound /path/to/E144_SOUND.BIN
```

预期输出 `Result: 13/13 PASS`。

## SD 卡部署、刷机与回退

### 推荐：Bootloader 刷机（`DCOLYMP/E1449999.BIN`）

1. 写入 SD 卡并清理 macOS `._*` 元数据（Linux 可直接 `cp` + `sync`）：
   ```bash
   mkdir -p "/Volumes/SDCARD/DCOLYMP"
   cat build/E1449999.BIN > "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   rm -f "/Volumes/SDCARD/DCOLYMP/"._* "/Volumes/SDCARD/"._* 2>/dev/null || true
   sync
   xattr -l "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   shasum -a 256 build/E1449999.BIN "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   diskutil eject "/Volumes/SDCARD"
   ```
2. 关机状态下按住 **`OK`** 键并拨至 **ON** 开机。黑屏且前置指示灯先常亮写入、完成后持续闪烁（期间切勿断电或拔卡），结束后正常关机再开机。
3. **刷完删除 `DCOLYMP/E1449999.BIN`**。

### 一键回退原厂 OM-5 Mk1 (`E144 v1.2`)

将未修改的 `OLY_E_144_1200_0000_0000.BIN` 直接写入 **`DCOLYMP/E1449999.BIN`**，按住 **`OK` + 开机**刷写完成后删除该文件。

### 备选：机内菜单升级（`OL_SALES/E1489999.BIN`）

已运行 `E148` 时可构建 `--model 1480` 并写入 `OL_SALES/E1489999.BIN`（同样建议用 `cat` 重定向写入并清理 `._*`），通过 `MENU → 扳手（设置）→ 固件` 执行：

```bash
python3 scripts/build_om5fake2.py --model 1480 --only-0100-0106
# 或带可选增强：
python3 scripts/build_om5fake2.py --model 1480 --enhanced
```

## 文档导航

- [技术总结（`docs/TECHNICAL_SUMMARY.md`）](docs/TECHNICAL_SUMMARY.md) — 每一项改动的动机、原因、设计取舍与已知限制
- [补丁参考（`docs/PATCH_REFERENCE.md`）](docs/PATCH_REFERENCE.md) — 每一项改动的精确地址、偏移、字节、参数与 SHA-256

## 许可协议

本仓库中的脚本与文档采用 [MIT License](LICENSE) 开源；不涵盖任何第三方专有固件二进制文件。
