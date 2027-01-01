# om5fake2

**中文** | [English](README.en.md)

将 **OM-5 Mark II (`E148` v1.1)** 官方固件以**最小差异（minimal-diff）**方式移植到 **OM-5 Mark I (`E144`)** 真机硬件上的可复现补丁脚本与技术文档。

完整保留 `E148` 的主固件代码、`Linux 5.10.197` 内核、`brcmfmac v5.15.58` 驱动及应用层，仅修补两代机身之间确证存在的硬件与配套固件差异：

- **Flash `SOUND.BIN` 窗口对齐**（18 处地址重定位 + `0x0102` 末尾空零裁剪）
- **加速度计适配**（ST `LSM6DSO/DSV 0x70` → `LSM6DS3/L 0x6a`，4 处）
- **Wi-Fi/BT 上下电时序适配**（保留 `E148` `SDIF2` 时钟/复位/引脚，6 处）
- **IO 扩展芯片 `PER_IOEXP` 驱动替换**（TI `TCA6408A 0x40` → ROHM `BU18508 0x1C`，9 处）
- **ARM Linux `0x0106` SquashFS 无线固件替换**（Infineon FMAC `v5.15.58` `cyfmac43455-sdio` + `E144` 原厂 NVRAM & `BCM4345C0` `.hcd` + 2 个符号链接）
- **蓝牙 `usr/bin/blebridge` 超时补丁**（`oly_ble_mgt_open()` 重试上限 `1.0 s` → `5.0 s`，4 字节）

## 真机验证状态

已在 **OM-5 Mark I (`E144`)** 真机完成闭环验证：

| 功能 | 状态 |
|---|---|
| 开机 / 菜单 / 拍摄 / 拨钮关机 | ✅ 正常 |
| 加速度计（`LSM6DS3/L 0x6a`） | ✅ 正常 |
| 声音区（`SOUND.BIN @ 0x463c0000`） | ✅ 正常 |
| Wi-Fi 连接 & OI.Share App 控制 | ✅ 正常 |
| 蓝牙发现 & 配对 | ✅ 正常 |
| 断开连接（无卡死/异常闪烁） | ✅ 正常 |

## ⚠️ 免责声明与安全警告

1. **本仓库不包含任何官方固件、专有二进制或个人备份文件**，请自行合法获取官方固件与 Infineon 开源配套固件。
2. **刷机有变砖风险**，操作前务必先使用社区 Flash 导出工具（如 `omkit` / `om-c-firmware` 相关工具）完整备份真机的 `BL_NVRAM.BIN` 与 `SOUND.BIN`。
3. 构建脚本与校验脚本强制遵守以下安全红线：
   - **永不修改/覆盖** `0x40000000..0x40780000`（Bootloader + F1/F2 + NVRAM）
   - **永不修改/覆盖** `0x463c0000..0x469e0000`（真机 `SOUND.BIN`）
   - **始终省略 `0x010e`**（保留 `E144` 原厂）

## 环境与输入准备

### 1. 工具依赖
- Python 3.8+（仅标准库，无额外 pip 包）
- `squashfs-tools >= 4.5`（需支持 `-pseudo-override` 与 LZO 压缩；`unsquashfs` 与 `mksquashfs`，macOS 可用 `brew install squashfs`）
- POSIX `sh`（用于 `sh -n` 校验启动脚本）
- （可选）Node.js 与 `om-emu`（用于端到端仿真回归）

### 2. 输入文件与 SHA-256 校验值

构建脚本会严格校验以下输入文件的 SHA-256：

| 文件 | 默认路径 | SHA-256 |
|---|---|---|
| OM-5 Mk2 官方固件 v1.1 | `firmware/OLY_E_148_1100_0000_0000.BIN` | `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637` |
| OM-5 Mk1 官方固件 v1.2 | `firmware/OLY_E_144_1200_0000_0000.BIN` | `a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11` |
| Infineon `cyfmac43455-sdio.bin` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.bin` | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| Infineon `cyfmac43455-sdio.clm_blob` (`release-v5.15.58-2023_0901`) | `third_party/ifx_v5.15.58_2023_0901/cyfmac43455-sdio.clm_blob` | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |

> - `cyfmac43455-sdio.bin` 与 `cyfmac43455-sdio.clm_blob`：来自 Infineon 官方 Linux FMAC 固件发布包 `release-v5.15.58-2023_0901`（`Infineon/ifx-linux-firmware` 仓库或 Infineon Developer Community 的 Linux Wi-Fi & BT 发布页）。
> - `OLY_E_148_1100_0000_0000.BIN` 与 `OLY_E_144_1200_0000_0000.BIN`：请通过 OM System 官方固件更新渠道或社区固件归档自行合法获取，并在构建前核对上表 SHA-256。
> - `cyfmac43455-sdio.txt` 与 `BCM4345C0_003.001.025.0144.0266.hcd` 会在构建时直接从你提供的 `E144` 官方固件 initrd 中自动提取并校验。

## 快速开始

### 1. 构建纯净正式版固件（默认无诊断日志）

- **首次从原厂 OM-5 Mk1 (`E144`) 刷入**（生成 4 块完整包 `build/E1441300.BIN`，不含 `0x010e`）：
  ```bash
  python3 scripts/build_om5fake2.py --model 1440 --ver 1300
  ```
- **已刷入 `E148` 后的增量更新**（如仅更新 `0x0100` + `0x0106`）：
  ```bash
  python3 scripts/build_om5fake2.py --model 1480 --ver 1400 --only-0100-0106
  ```
- 如需在后续研究中查看 ARM Linux 或无线子系统运行日志，可追加 `--diag`（默认关闭）。开启后会向 SD 卡写入非阻塞诊断日志：
  - `C:/ARMS99.TXT`：记录 `uname -a`、`lsmod`、固件目录列表与 `dmesg`
  - `C:/ARMBOOT.TXT`：记录 `ps`、`ifconfig -a`、`hostapd_cli status`、`/tmp/ble.log` 与 `syslog`

也可通过 `--e148` / `--e144` / `--ifx-dir` / `--out-dir` 指定自定义路径。

### 2. 离线容器与补丁校验

```bash
python3 scripts/verify_container.py build/E1441300.BIN --expect-clean
```

会逐项校验容器结构、头尾一致、32 位校验和、保护区无重叠、`0x010e` 已省略、37 处 MN10300 补丁字节、`0x0106` SquashFS 头部与 203 个设备节点、4 个无线固件 SHA-256、2 个符号链接、`blebridge @ 0xa870` 补丁以及 `/etc/init.d/wifi` 语法。

### 3. （可选）`om-emu` 端到端仿真回归

此步骤为可选项，需要本地已检出 `om-emu` 模拟器，并提供从真机导出的 `0x620000` 字节 `E144` `SOUND.BIN` 备份。若没有真机备份或未配置 `om-emu`，可跳过此步，仅运行上方的 `verify_container.py --expect-clean` 即可完成离线容器、补丁与 SquashFS 校验。

```bash
node scripts/verify_emu.mjs \
  --om-emu /path/to/om-emu \
  --fw-dir ./firmware \
  --manifest ./build/build_manifest.json \
  --sound /path/to/E144_SOUND.BIN
```

预期输出 `Result: 12/12 PASS`。

## SD 卡部署与刷机注意事项

1. 将生成的 `.BIN` 放入 SD 卡的 `OL_SALES/` 目录（macOS 建议用 `cat` 重定向写入并清理 `._*` 扩展属性；Linux 可直接 `cp` 并执行 `sync`）：
   ```bash
   cat build/E1441300.BIN > "/Volumes/SDCARD/OL_SALES/E1441300.BIN"
   rm -f "/Volumes/SDCARD/OL_SALES/"._* "/Volumes/SDCARD/"._* 2>/dev/null || true
   sync
   xattr -l "/Volumes/SDCARD/OL_SALES/E1441300.BIN"   # macOS 上应为空
   shasum -a 256 build/E1441300.BIN "/Volumes/SDCARD/OL_SALES/E1441300.BIN"
   diskutil eject "/Volumes/SDCARD"
   ```
2. **刷机入口**：如果卡内存在 `DCOLYMP/` 目录，按住 `OK` + 开机可能无法进入刷机模式，请直接通过 **`MENU → 扳手（设置）→ 固件`** 执行升级。
3. **刷机过程表现**：开始刷写后前置指示灯会先常亮，随后持续闪烁较长时间（数分钟），属正常擦写过程，**切勿断电或拔电池**，等待机身自动完成/提示后再操作。
4. 首次从 `E144` 升级为 `E148` 后，后续再做增量更新时需使用 `--model 1480` 并递增 `--ver`（如 `1400`、`1500`），且推荐始终使用 `--only-0100-0106`。
5. **回退原厂 OM-5 Mk1 (`E144`) 原则**：刷入 `E148`（如 `model=1480, ver=1300`）后，直接将官方 `E144 v1.2`（`model=1440, ver=1200`）放入 SD 卡不会被识别。如需回退，需将官方 `E144 v1.2` 的 `0x0100` / `0x0101` / `0x0106` / `0x0102`（仍省略 `0x010e`）以 `model=1480` 且高于当前版本的 `0x0100` `ver`（如 `1900`）重新封装、校验保护区与校验和后，通过 `MENU → 设置 → 固件` 刷入。

## 文档导航

- [技术总结与改动原因（`docs/TECHNICAL_SUMMARY.md`）](docs/TECHNICAL_SUMMARY.md)
- [精确补丁清单与分区参考（`docs/PATCH_REFERENCE.md`）](docs/PATCH_REFERENCE.md)

## 许可协议

本仓库中的脚本与文档采用 [MIT License](LICENSE) 开源；该协议不涵盖任何第三方专有固件二进制文件。
