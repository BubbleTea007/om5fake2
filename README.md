# om5fake2

**中文** | [English](README.en.md)

在 **OM-5 Mark I（`E144`）** 硬件上运行 **OM-5 Mark II（`E148` v1.1）** 官方固件：通过最小差异补丁适配硬件差异，同时保留 `E144` 原厂 Bootloader、校准数据与 `SOUND.BIN`，随时可一键刷回原厂。

## 这项目能给你什么？

按需选一条路线即可，**刷底包不需要交叉编译器，也不需要克隆其他仓库**：

| 路线 | 获得的能力 | 额外依赖 |
|---|---|---|
| **A. 纯净底包**（默认） | 完整 `E148` v1.1 系统、`SOUND.BIN`、水平仪/加速度计、Wi-Fi 首次直连、蓝牙、**FL-LM3 原生热靴供电**（`CP` 键默认映射至 `+/-` 曝光补偿键） | 仅需 Python 3.8+ 与 `squashfs-tools >= 4.5` |
| **B. `--enhanced` + 插件**（可选） | 在底包基础上免刷机加载 [necrostaz/omkit](https://github.com/necrostaz/omkit)（`LIVEND`、`FILMLOOK`、`CREATPRF`），以及本仓库的一体化纯 RAM 插件 **`SUPEROM5.OMX`**：<br>• Wi-Fi 5 GHz / 802.11ac VHT80<br>• 机械连拍 `10 fps`、ProCap L 全镜头、预拍 `32` 张<br>• `1/320 s` 机械 X-Sync、`±5.0 EV` 闪光补偿、景深合成全镜头（8 张） | 构建 `--enhanced` 底包**仍无额外依赖**；<br>运行插件需下载 OMKit `om5m2/fw1100` 卡包；<br>自行编译 `SUPEROM5.OMX` 需克隆 OMKit 并构建 `mn10300-elf` 工具链 |

### 验证状态（OM-5 Mark I 真机）

| 项目 | 状态 |
|---|---|
| 开机 / 菜单 / 拍摄 / 关机 / 加速度计 / `SOUND.BIN` / 蓝牙 / Wi-Fi 首次直连与原图下载 | ✅ 真机正常 |
| FL-LM3 机身供电闪光灯（底包已内置 `pin 103/104` 输出使能） | ✅ 真机正常 |
| OMKit 加载器（`--enhanced`）+ `CREATPRF` / `FILMLOOK` / `LIVEND`（ND32/ND64） | ✅ 真机正常 |
| `SUPEROM5.OMX`：Wi-Fi 5 GHz VHT80（`433.3 Mbps` PHY）、机械连拍 `10 fps`、ProCap L 全镜头、预拍 `32` 张 | ✅ 真机正常 |
| `SUPEROM5.OMX`：`1/320 s` X-Sync、`±5.0 EV` 闪光补偿、景深合成全镜头（8 张） | ✅ 真机正常 |

## ⚠️ 安全红线

1. **本仓库不含任何官方固件、专有二进制或个人备份**，请自行合法获取。
2. **刷机有变砖风险**，操作前请先备份真机的 `BL_NVRAM.BIN` 与 `SOUND.BIN`。
3. 构建与校验脚本强制保护以下区间：
   - **永不修改/覆盖** `0x40000000..0x40780000`（Bootloader + F1/F2 + NVRAM）
   - **永不修改/覆盖** `0x463c0000..0x469e0000`（真机 `SOUND.BIN`）
   - **始终省略 `0x010e`**（保留 `E144` 原厂）

---

## 路线 A：构建并刷入固件（无需 OMKit / 无需编译器）

### 第 1 步：安装工具并放入 4 个输入文件

安装依赖：
- **macOS**：`brew install squashfs`（Python 3.8+ 仅使用标准库）
- **Ubuntu / Debian / WSL2**：`sudo apt install squashfs-tools python3`

确认 `squashfs-tools >= 4.5`（需支持 `-pseudo-override` 与 LZO）。

将以下 4 个文件放到默认路径：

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

| 文件 | 来源 | SHA-256 |
|---|---|---|
| `OLY_E_148_1100_0000_0000.BIN` | 官方 OM-5 Mark II 固件 v1.1 | `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637` |
| `OLY_E_144_1200_0000_0000.BIN` | 官方 OM-5 Mark I 固件 v1.2 | `a0c91f3ac7caaf0925b2af609e711183cf3b5982b3333224bcef26c0c5943d11` |
| `cyfmac43455-sdio.bin` | [Infineon/ifx-linux-firmware@release-v5.15.58-2023_0901](https://github.com/Infineon/ifx-linux-firmware/blob/release-v5.15.58-2023_0901/firmware/cyfmac43455-sdio.bin) | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| `cyfmac43455-sdio.clm_blob` | [Infineon/ifx-linux-firmware@release-v5.15.58-2023_0901](https://github.com/Infineon/ifx-linux-firmware/blob/release-v5.15.58-2023_0901/firmware/cyfmac43455-sdio.clm_blob) | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |

> `cyfmac43455-sdio.txt`（射频校准）和 `BCM4345C0_003.001.025.0144.0266.hcd`（蓝牙固件）会在构建时自动从 `E144` 官方固件提取，无需手动准备。也可通过 `--e148` / `--e144` / `--ifx-dir` / `--out-dir` 指定自定义路径。

### 第 2 步：构建并离线校验

**二选一**（产物均在 `build/E1449999.BIN`，内部版本号保持真实 `1.1`）：

```bash
# 选项 1：纯净底包（不含 OMKit 加载器）
python3 scripts/build_om5fake2.py
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-no-enhanced

# 选项 2：推荐 — 带 OMKit 加载器（0x0106 保持纯净；不插 OMKit 卡时行为与纯净底包一致）
python3 scripts/build_om5fake2.py --enhanced
python3 scripts/verify_container.py build/E1449999.BIN --expect-clean --expect-enhanced
```

校验输出 `ALL CHECKS PASSED` 后再刷机。

### 第 3 步：Bootloader 刷机

1. 将 `build/E1449999.BIN` 写入 SD 卡 `DCOLYMP/E1449999.BIN` 并核对 SHA-256（macOS 建议用 `cat` 重定向避免 `._*` 伴生文件；Linux 可直接 `cp` + `sync`）：
   ```bash
   mkdir -p "/Volumes/SDCARD/DCOLYMP"
   cat build/E1449999.BIN > "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   rm -f "/Volumes/SDCARD/DCOLYMP/"._* "/Volumes/SDCARD/"._* 2>/dev/null || true
   sync
   shasum -a 256 build/E1449999.BIN "/Volumes/SDCARD/DCOLYMP/E1449999.BIN"
   diskutil eject "/Volumes/SDCARD"
   ```
2. 关机状态下按住 **`OK`** 键并拨至 **ON** 开机：屏幕黑屏，前置指示灯**常亮表示正在刷写**（期间切勿断电或拔卡），**刷写完成后指示灯会持续闪烁**，此时即可关机再正常开机。
3. **刷完后删除 SD 卡上的 `DCOLYMP/E1449999.BIN`。**

### 一键回退原厂（OM-5 Mark I v1.2）

将未修改的 `OLY_E_144_1200_0000_0000.BIN` 写入 SD 卡 **`DCOLYMP/E1449999.BIN`**，同样按住 **`OK` + 开机**刷写，完成后删除该文件。

### 后续通过机内菜单升级

机身已运行 `om5fake2` 后，可用 `--model 1480` 构建并通过 `MENU → 设置（扳手）→ 固件` 升级（放入 `OL_SALES/E1489999.BIN`）：

```bash
python3 scripts/build_om5fake2.py --model 1480 --enhanced
```

---

## 路线 B（可选）：安装 OMKit 与编译 `SUPEROM5.OMX`

> **前置条件**：已刷入路线 A 的 `--enhanced` 固件。  
> **为什么需要外部 OMKit 仓库？** `SUPEROM5.OMX` 是运行在 OMKit 扩展框架上的 `.OMX` 插件，编译时必须调用 OMKit 的 SDK 头文件、`om5m2/fw1100` 符号表与 `mkmod.py` 打包器（本仓库不拷贝第三方仓库源码）。

### 第 1 步：部署 OMKit 卡包

从 [necrostaz/omkit](https://github.com/necrostaz/omkit) 获取 `om5m2/fw1100` 发布卡包，将 `OMKIT/` 目录放到 SD 卡根目录。  
*(仅完成这一步即可使用 `LIVEND`、`FILMLOOK`、`CREATPRF`；不需要下面这些解锁功能的话可以就此停止。)*

### 第 2 步：从源码编译 `SUPEROM5.OMX`

建议在 **Linux 或 WSL2（Debian/Ubuntu）** 中执行（macOS 若已自备 `mn10300-elf` 工具链也可直接跳到第 3 步）：

```bash
# 1. 在 om5fake2 同级目录克隆上游 OMKit
git clone https://github.com/necrostaz/omkit.git ../omkit

# 2. 一次性构建 mn10300-elf 交叉编译器（默认安装到 ~/opt/mn10300，耗时较长）
../omkit/toolchain/build-toolchain.sh

# 3. 编译 SUPEROM5.OMX（产物：build/ext/SUPEROM5.OMX）
# 默认会自动查找同级 ../omkit 与 ~/opt/mn10300/bin/mn10300-elf-
make -C extensions/superom5

# 如路径不同，请传入绝对路径：
# make -C extensions/superom5 OMKIT_DIR=/abs/path/to/omkit TC=/abs/path/to/mn10300/bin/mn10300-elf-
```

### 第 3 步：部署并配置 `OMKIT/OMKIT.INI`

将 `build/ext/SUPEROM5.OMX` 复制到 SD 卡 `OMKIT/EXT/SUPEROM5.OMX`，在 `OMKIT/OMKIT.INI` 中添加以下配置（布尔开关支持 `on`/`off`/`yes`/`no`/`true`/`false`/`1`/`0`；拔卡或设 `SUPEROM5 = off` 即全部恢复原厂）：

```ini
[extensions]
SUPEROM5 = on

[SUPEROM5]
; Wi-Fi 5 GHz / 802.11ac VHT80（仅 E144 双频硬件有效）
wifi_5ghz = on
wifi_country = JP
wifi_channel = 36

; 机械快门与 ProCap
shutter_mech_fps = 10
procap_all_lenses = on
procap_pre_frames = 32

; 闪光灯与景深合成
flash_xsync_320 = on
flash_comp_5ev = on
flash_fllm3_power = off     ; 默认关闭（新版底包已内置 FL-LM3 支持；旧底包可设为 on）
focus_stack_all_lenses = on
```

| 配置项 | 可选值 | 默认值 | 作用说明 |
|---|---|---|---|
| `wifi_5ghz` | `on` \| `off` | `on` | 总开关：开启后覆写国家码与 AP 信道以解锁 Wi-Fi 5 GHz / 802.11ac VHT80（仅 E144 双频硬件有效）；`off` 保持原厂 |
| `wifi_country` | 2 位 ASCII 字母 | `JP` | 覆盖 Wi-Fi 国家码（原厂为受限的 `XZ`），影响可用信道与发射规则；非法值自动回退 `JP` |
| `wifi_channel` | `0` / `1..13` / `36` / `40` / `44` / `48` | `36` | 指定相机热点信道：`36/40/44/48` 为 5 GHz 非 DFS 80 MHz VHT80，`1..13` 为 2.4 GHz，`0` 为原厂自动选频 |
| `shutter_mech_fps` | `6..10` | `10` | 调整机械快门连拍速度上限（fps，E144 出厂标定上限为 `10`）；设 `6` 保持原厂，越界自动钳位 |
| `procap_all_lenses` | `on` \| `off` | `on` | 解除 ProCap L 的 PRO 镜头白名单限制，允许非 PRO / 副厂电子 MFT 镜头使用 |
| `procap_pre_frames` | `14..32` | `32` | 调整 ProCap L/H 预拍张数上限（底层队列共 33 槽）；设 `14` 保持原厂，越界自动钳位 |
| `flash_xsync_320` | `on` \| `off` | `on` | 将机械快门最高闪光同步速度从 `1/250 s` 提到 `1/320 s` 并补全菜单显示（RC 无线模式仍保持 `1/250 s`） |
| `flash_comp_5ev` | `on` \| `off` | `on` | 将闪光曝光补偿范围从 `±3.0 EV` 放宽到 `±5.0 EV`（覆盖 1/3、1/2、1 EV 步进与引导表） |
| `flash_fllm3_power` | `on` \| `off` | `off` | 旧版底包兼容：启动时将 FL-LM3 热靴供电引脚（`pin 103/104`）恢复为输出态；若寄存器已是目标值则自动跳过不做任何写入（新版底包已内置，保持 `off` 即可） |
| `focus_stack_all_lenses` | `on` \| `off` | `on` | 解除景深合成（8 张）的镜头白名单限制，所有电子 MFT 镜头可用（无镜头/哑镜头保持原厂禁用） |

> 全部布尔项使用 OMKit 原生 `cfg_bool` 解析，同时支持 `on`/`off`、`yes`/`no`、`true`/`false`、`1`/`0`。将所有项设为原厂值（`wifi_5ghz = off`、`shutter_mech_fps = 6`、`procap_all_lenses = off`、`procap_pre_frames = 14`、`flash_xsync_320 = off`、`flash_comp_5ev = off`、`flash_fllm3_power = off`、`focus_stack_all_lenses = off`）时不安装任何 hook。

---

## 进阶选项与测试

- **仅重打 `0x0100 + 0x0106`**：`python3 scripts/build_om5fake2.py --only-0100-0106`
- **开启诊断日志**：追加 `--diag`（ARM Linux / 无线日志写入 `C:/ARMS99.TXT` 与 `C:/ARMBOOT.TXT`）
- **（可选）`om-emu` 仿真回归**（需本地 `om-emu` 与真机导出的 `0x620000` 字节 `SOUND.BIN`，预期 `14/14 PASS`）：
  ```bash
  node scripts/verify_emu.mjs \
    --om-emu /path/to/om-emu \
    --fw-dir ./firmware \
    --manifest ./build/build_manifest.json \
    --sound /path/to/E144_SOUND.BIN
  ```

## 文档导航

- [技术总结（`docs/TECHNICAL_SUMMARY.md`）](docs/TECHNICAL_SUMMARY.md) — 每一项改动的动机、原因、设计取舍与已知限制
- [补丁参考（`docs/PATCH_REFERENCE.md`）](docs/PATCH_REFERENCE.md) — 每一项改动的精确地址、偏移、字节、参数与 SHA-256

## 许可协议

本仓库中的脚本与文档采用 [MIT License](LICENSE) 开源；不涵盖任何第三方专有固件二进制文件。