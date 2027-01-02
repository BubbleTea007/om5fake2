# 技术总结：改动动机与原因

**中文** | [English](TECHNICAL_SUMMARY.en.md)

本文说明将 **OM-5 Mark II (`E148` v1.1)** 官方固件移植到 **OM-5 Mark I (`E144`)** 硬件时**每一项改动的动机、原因与设计取舍**。  
精确地址、偏移、补丁字节、SquashFS 参数与 SHA-256 校验值见 [PATCH_REFERENCE.md](PATCH_REFERENCE.md)。

---

## 1. 移植策略、安全红线与版本号策略

- **最小差异（minimal-diff）**：直接保留 `E148` 的主程序与 RTOS（`0x0100`）、资源（`0x0101`）、图像（`0x0102`）以及 ARM Linux `5.10.197` + `brcmfmac v5.15.58`（`0x0106`），仅修补两代机身之间确证存在的硬件与配套固件差异，以最大限度降低引入新问题的风险。
- **三条安全红线**：
  - 不触碰 `0x40000000..0x40780000`（Bootloader + F1/F2 + NVRAM）：保证机身始终保有未修改的 `E144` 原厂 Bootloader 与校准数据，任何时候都能通过 `OK` + 开机一键回退原厂。
  - 不覆盖 `0x463c0000..0x469e0000`（`SOUND.BIN`）：避免破坏真机声音分区数据。
  - 始终省略 `0x010e`：保留 `E144` 原厂内容，不做无依据的跨机型覆盖。
- **内部版本号锁定 `0x1100`（`Version 1.1`）**：
  - `E144` 原厂 Bootloader（`DCOLYMP/E144????.BIN`）只校验 `model == 0x1440` 与块尾校验和，**不检查**块头 `+16` 的 `ver` 字段。
  - 机内菜单升级（`OL_SALES/E148????.BIN`，`FIRMUP_SRV`）只解析**文件名**里的 4 位十六进制版本号（如 `9999`）与当前运行版本比较，同样**不检查**块头内部 `ver` 字段。
  - 因此将内部 `0x0100 ver` 永久锁定为真实基底版本 `0x1100`（`1.1`），仅通过输出文件名 `--file-ver 9999` 触发刷写，既无需递增小版本号，也能让机身菜单、EXIF 与 `omkit` 等工具始终识别为干净的 `1.1`。

---

## 2. 核心适配的动机与原因

### 2.1 Flash `SOUND.BIN` 窗口对齐与 `0x0102` 裁剪
- **问题**：`E144` 的 `SOUND.BIN` 位于 `0x463c0000..0x469e0000`，而 `E148` 的 `SOUND.BIN` 位于 `0x46620000..0x46c40000`；同时 `E148` 的 `0x0102`（`0x45c20000..0x46620000`）会越界覆盖 `E144` 的 `SOUND.BIN`。
- **原因与取舍**：重定位 `0x0100` 内所有指向声音窗口及其非缓存镜像的 18 处地址，使固件读写正确的 `E144` `SOUND.BIN` 区间；由于 `E148` 的 `0x0102` 末尾连续为纯 `0x00` 填充，仅裁剪空零即可在 `SOUND.BIN` 前留出安全余量，无需改动任何图像资源内容。

### 2.2 加速度计（`acc`）适配
- **问题**：`E148` 期望 ST `LSM6DSO/DSV`（`WHO_AM_I = 0x70`），而 `E144` 硬件搭载的是 ST `LSM6DS3/L`（`WHO_AM_I = 0x6a`）。若不修改，探测失败会导致电子水平仪等依赖加速度计的功能异常。
- **原因与取舍**：两颗芯片的数据读取寄存器（`reg 0x20` 起 14 字节）格式一致，因此只需调整 `WHO_AM_I` 校验、`CTRL1_XL` 初始化值和轮询周期即可完整复用 `E148` 驱动逻辑。

### 2.3 Wi-Fi/BT 电源时序、`SDIF2` 保留与关机防漏电
- **问题**：`E148`（Murata Type 1YN / CYW43439）与 `E144`（Murata Type 1MW / CYW43455）的上下电顺序及 `clk7` / `V18W` 控制逻辑不同。
- **原因与取舍**：
  - 将上下电顺序对齐到 `E144` 硬件要求（跳过 `clk7`，按 `E144` 顺序控制 `V38W`/`V18W`/`BT(LPO)`/`WL_REG_ON`，跳过 `bt_on`/`bt_off` 的 `V18W` 操作并修正版本比较）。
  - **保留 `E148` 的 `SDIF2` 时钟、复位与引脚配置**：若照搬旧代配置，Linux 侧 `mn-sdmmc` 驱动会触发 Data Abort（`0x1406`）。
  - **`wifi_pwr_off` 中清零 `SDIF2` 引脚复用与下拉**：确保无线关闭和整机关机时信号线不处于悬空/反灌状态，配合 `PER_IOEXP` 修复消除关机后的待机漏电。

### 2.4 IO 扩展芯片（`PER_IOEXP`）跨芯片驱动替换与关机唤醒掩码
- **问题**：两代机身在 I2C ch 12 上挂载了完全不同的 IO Expander，寄存器布局与地址均不兼容：

  | 项 | `E148`（OM-5 Mk2） | `E144`（OM-5 Mk1） |
  |---|---|---|
  | 芯片型号 | TI `TCA6408A` | ROHM `BU18508` |
  | 8-bit 地址（7-bit） | `0x40`（`0x20`） | `0x1C`（`0x0E`） |
  | 核心职能 | 开关/USB 唤醒与无线电源控制 | `0=FnLever`, `1=USB`, `2=BT(LPO)`, `3=V38W`, `4=V18W` |

- **原因与取舍**：必须将 `PER_IOEXP` 的地址、探测、初始化、轮询、异步读取、GPO 写入和中断读取全部适配到 `BU18508`，才能正常控制 Wi-Fi/BT 电源与开关机信号。
- **关机漏电根因**：`ioexp_sleep_inten` 必须对齐原厂 `E144` 逻辑遍历 `wake_list`（关机仅使能 USB 唤醒 `0x02`，休眠才同时使能 FnLever 与 USB `0x03`）；若无条件写入 `0x03`，关机后 FnLever 唤醒仍处于武装状态，会引发整夜待机耗电。

### 2.5 ARM Linux `0x0106` 无线固件替换与 `mn-sdmmc` 延迟加载
- **混搭无线固件的动机**：
  - 保留 `E148` 的 `Linux 5.10.197` 与 `brcmfmac v5.15.58`，驱动要求匹配的 `7.45.265` 固件 ABI 与 `.clm_blob`，因此主固件与 CLM 取自官方 [Infineon/ifx-linux-firmware](https://github.com/Infineon/ifx-linux-firmware/tree/release-v5.15.58-2023_0901)（`release-v5.15.58-2023_0901`，`cyfmac43455-sdio.{bin,clm_blob}`）。
  - 射频校准 NVRAM（`.txt`）绑定 `E144` 板级天线/功率参数，蓝牙 `.hcd` 绑定 `BCM4345C0` ROM，因此这两份文件必须直接从原厂 `E144` initrd 提取。
- **符号链接动机**：`E148` 用户态程序硬编码了 `cyfmac43439-sdio.txt`（`isc_olnet` 运行时写入 MAC/地区码）与 `CYW4343A2...hcd`（`blebridge` 传递给 `bsa_server`），用相对符号链接重定向可避免直接修改这些闭源二进制。
- **SquashFS 重打包约束动机**：内核与启动脚本依赖静态设备节点、特定权限/属主覆盖、无 xattr 的 LZO 超块以及 4 KiB 对齐的 `sub[5].size`，任一项破坏都可能导致无法挂载或外设节点缺失。
- **延迟加载 `mn-sdmmc` 的动机（修复开机首次 Wi-Fi 连接超时）**：
  - `E144` 开机时 `WL_REG_ON=0`。原版 `/etc/init.d/wifi` 在开机阶段提前执行 `modprobe mn-sdmmc`，驱动会扫描尚未上电的 SDIO 槽位并常驻内存（该驱动无轮询机制）。
  - 首次连接 Wi-Fi 时，`WL_ON` 拉高 `WL_REG_ON=1` 后，`isc_olnet` 的 `Load_FMAC_Module()` 再次调用 `insmod mn-sdmmc.ko` 会静默报 `-EEXIST` 且不重新枚举 SDIO 卡，导致 `get_mac - 19` 循环重试约 22 秒超时（直到断开时 `rmmod`，第二次连接才会恢复）。
  - 注释掉 `/etc/init.d/wifi` 中的 `modprobe mn-sdmmc`（与原厂 `S99oly` 一致），把模块加载延迟到 `WL_ON` 上电之后，即可让开机首次连接一次成功。

### 2.6 蓝牙 `blebridge` 超时上限补丁
- **问题**：`E148` 的 `CYW4343A2` `.hcd` 仅约 `6.8 KB`（30 条命令），而 `E144` 的 `BCM4345C0` `.hcd` 约 `61 KB`（308 条命令，约 10 倍体积）。
- **原因与取舍**：`E148` 的 `usr/bin/blebridge` 在 `oly_ble_mgt_open()` 中将 100 ms 轮询上限缩短到了 1.0 s，导致 `BCM4345C0` `.hcd` 经 `/dev/ttyS1` 尚未下载完毕就被判定超时并终止 `bsa_server`，表现为蓝牙搜不到、断开连接卡死、蓝牙图标闪烁及拨钮无法关机。将其恢复为与 `E144` 一致的 5.0 s 上限即可根治，且仅需修改 4 字节。

### 2.7 FL-LM3 热靴供电 GPIO 方向恢复
- **问题**：官方规格中 OM-5 Mark II 不再兼容机身供电的 **FL-LM3** 闪光灯，因为 Mark II 硬件取消了热靴供电电路。但反汇编对比证实，`E148` 固件完整保留了全部 `STBD` / `EXTCOM`（`PER_SIO ch11`）驱动、`charge_type == 2` 充电状态机以及相同的 GPIO 映射（`190=EXFLCNDS`、`103=PWCNTEXFL`、`104=EXFLCH`），未新增任何型号拒绝逻辑。
- **根因与取舍**：`E148` 在 211 引脚启动初始化表（`0x60027a6c`）中将 `pin 103`（`PER_GIO_PWCNTEXFL`）与 `pin 104`（`PER_GIO_EXFLCH`）的控制寄存器初值从 `E144` 的 `0x00001100`（GPIO 输出使能，bit 12）改为了 `0x00000100`（输入态）；而运行时 `stb_gio_set()` 调用的 `PER_GIO_Write` 只写数据寄存器（`+0`），不会修改方向寄存器（`+4`）。在底包启动表中将这两项恢复为 `0x00001100`，即可从开机起原生恢复 `E144` 热靴供电与 FL-LM3 支持，无需依赖 SD 卡插件（已先通过 `FLLM3.OMX` 在真机确认寄存器 `0x00000100 → 0x00001100` 及闪光功能正常）。

---

## 3. 可选增强（`--enhanced`）：OMKit 加载器与 `SUPEROM5.OMX`

> 默认关闭，仅在传参 `--enhanced` 时生效，不影响最小差异默认构建。所有纯 RAM 扩展功能已统一收口至单一插件 **`SUPEROM5.OMX`**，通过 `OMKIT.INI` 的 `[SUPEROM5]` 段独立开关和配置；全部设为原厂值时插件不安装任何 hook。

- **为什么将 `--enhanced` 留给 OMKit 而不在 Flash 中改写 `0x0106`**：
  - 早期方案需要在 `0x0106` SquashFS 中替换 `/usr/bin/wl_test` 并就地修补 `/usr/bin/isc_olnet`，不仅增加了 Flash 定制项，也难以按需开关或调整国家码/信道。
  - 改为仅在 `0x0100` 未压缩区嵌入 **OMKit (`om5m2/fw1100` release)** SD 卡插件加载器，保持 `0x0106` 完全纯净。拔出 SD 卡或关闭配置即恢复纯净 `om5fake2`，零额外 Flash 风险。
  - 经核对，OMKit 的 30 处指纹、4 处加载器位置及 80 处运行时 hook/数据区与 `om5fake2` 的 39 处底层硬件适配补丁**零重叠、零冲突**；其 `DSP`、`KEY_OK`/`KEY_INFO` 亦完全一致，`CP` 键在 `E144` 上默认映射至曝光补偿键（`+/-`），可直接驱动 `LIVEND`（最高 ND64）、`FILMLOOK` 与 `CREATPRF`。

- **Wi-Fi 5 GHz / 802.11ac VHT80（`wifi_5ghz` / `wifi_country` / `wifi_channel`）**：
  - **硬件前提**：依赖 `E144` 原机搭载的 **Murata Type 1MW / CYW43455** 双频 802.11ac 硬件，不适用于仅支持 2.4 GHz 的 **OM-5 Mark II（`E148`）** 原机。

    | 机身 | 无线模块 / 芯片 | 射频能力 |
    |---|---|---|
    | OM-5 Mark I（`E144`） | Murata Type 1MW / CYW43455 | 2.4/5 GHz 双频，802.11a/b/g/n/ac，1×1 SISO，最高 80 MHz / 433.3 Mbps PHY |
    | OM-5 Mark II（`E148`） | Murata Type 1YN / CYW43439 | 仅 2.4 GHz，802.11b/g/n；无 5 GHz 射频 |

  - **原厂阻塞点**：`E148` 主固件下发 `ccode=XZ`（导致 43455 CLM 将 5 GHz 信道标记为 `Restricted, Passive`）且 AP `channel=0`（触发 `isc_olnet` 调用 `/usr/bin/wl_test ch_sel`，而后者在 `brcmfmac` 上遇到 `wl scanresults` 缓冲溢出后固定回退 2.4 GHz 信道 11）。
  - **无痛绕过机制**：`SUPEROM5.OMX` 启动时仅通过 OMKit hook broker 在 RAM 中做两件事：(1) 将国家码字面量从 `XZ` 改为 `wifi_country` 配置值（默认 `JP`）；(2) 在主固件写入 AP 信道时将其设为 `wifi_channel`（默认 `36`）。当 `wifi_channel >= 35` 时，原厂主固件会自动置位 5 GHz 频段标志；当 `wifi_channel != 0` 时，原厂 `isc_olnet` **直接跳过 `wl_test ch_sel`** 并原生生成 `hw_mode=a` + `ieee80211ac=1` + `vht_oper_chwidth=1`（VHT80）的 `hostapd` 配置。

- **机械连拍 `10 fps` 与 ProCap 解锁（`shutter_mech_fps` / `procap_all_lenses` / `procap_pre_frames`）**：
  - **机械连拍 `10 fps`（`id=428`）**：`E144` 物理机械快门出厂标定为 `10 fps`。`E148` 已将机械连拍统一收口到驱动模式 `val=11`，且完整保留了 `1..10 fps` 弹窗文案、引擎 `10.0 fps` 上限，以及在目标帧率达到 `9–10 fps`（或 `0` 最大值）时自动升级到高速连拍状态 `burst_mode = 2` 的逻辑，仅在 `id=428` 的值域描述符中将可选上限截断在 `6 fps`。直接扩展该描述符即可无损恢复原厂 `10 fps`，且不会造成驱动模式图标缺失。
  - **ProCap L 全镜头解锁（`id=1432`）**：原厂 `E148` 仅通过单处 PRO 镜头白名单检查决定是否放行 ProCap L。在 RAM 中保留原厂镜头查询调用、仅覆写判定返回值并在启动后刷新一次状态，即可让松下、适马及奥巴非 PRO 镜头全部使用 ProCap L（全电子快门，零机械损耗）。
  - **ProCap 预拍张数上限（`id=1191` / `1192`）**：原厂菜单将预拍张数限制在 `14` 张，但底层 `zero_time_buffering_queue` 开机已分配 `33` 个槽位，弹窗表已内置 `0..99` 字符串，且入队逻辑每帧会动态查询真实剩余 DRAM 图像缓存并按上限淘汰旧帧，不会因调高而 OOM。将其扩展至最高 `32` 张即可安全吃满现有缓冲池。
  - **安全边界与回退**：代码内硬钳位 `shutter_mech_fps <= 10`（绝不超频机械帘幕）和 `procap_pre_frames <= 32`；拔出 SD 卡或设 `SUPEROM5 = off`（或将各子开关恢复原厂值）后描述符立即恢复原厂。
  - **未纳入项**：防震快门 `0s` / 电子前帘（`id=166`）已被 `E148` 从复合驱动模式 `id=3265` 的配置列中彻底移除，且底层快门时序引用大幅精简，改动面与不确定性过高，故暂不纳入。

- **闪光灯与景深合成解锁（`flash_xsync_320` / `flash_comp_5ev` / `focus_stack_all_lenses` / `flash_fllm3_power`）**：
  - **`1/320 s` 机械快门 X-Sync（`id=114`）**：原厂 `stb_get_max_xsync_tv` 将机械闪光同步上限限制在 `1/250 s`（`2048`）。插件将其提升至 `1/320 s`（`2133`，RC 无线模式仍保持 `1/250 s`），扩展 `id=114` 描述符并同步补全两张 UI 标签表（复用 ROM 内建 `"1/320"` 字符串避免菜单显示空白）。*已通过 `E144` 真机测试；实际同步余量仍可能因闪光灯/引闪器型号略有差异。*
  - **`±5.0 EV` 闪光曝光补偿（`id=17`）**：放宽 STBD 测光限幅（`-768..+768` → `-1280..+1280`），扩展 `1/3`、`1/2`、`1 EV` 三组值域描述符并重建 41 项 UI 引导表。
  - **景深合成全镜头（`id=1355`）**：在 `0x60d07183` 保留原厂镜头能力查询后，若检测到电子 MFT 镜头在位（`*(u8*)0xa26d98be == 1`）则清零拒绝标志，无镜头/哑镜头保持原行为；启动后立即刷新一次 `id=1355`。
  - **景深合成 15 张（`id=1495`）未纳入原因**：`E148` 在 BSS 中将 `u8 order_table[8]` 与 `u16 focus_pos_table[8]` 紧贴 `total_shots` 编译为固定 8 槽，且拆分表 `0x607d5459` 仅含 `N=3..8` 六项；插件强改 15 张会直接越界破坏 BSS 并崩溃，故不纳入。
  - **FL-LM3 兼容开关（`flash_fllm3_power`，默认 `off`）**：新版底包已在启动表中原生恢复 `pin 103/104` 输出使能，因此插件内默认关闭；仍保留该可选 MMIO 开关（已含幂等保护，目标值已对则跳过），方便尚未重刷底包的旧版 `om5fake2` 机身启用 FL-LM3。

- **已知限制**：
  - 当前预设非 DFS 信道为 `36/40/44/48`（共用 80 MHz `seg0=42` 频块），国家码默认为 `JP`；不同国家/地区的室内使用与发射功率合规要求不同，可在 `OMKIT.INI` 中自行调整或设 `wifi_channel = 0` 回退原厂自动选择。
  - rootfs 未内置签名 `regulatory.db`，内核日志会有 `failed to load regulatory.db` 警告，但不影响 `brcmfmac` + NVRAM 国家码路径。
  - `hostapd` 启动后约需 8 秒完成 `HT_SCAN` 才进入 `AP-ENABLED`。

---

## 4. 硬件差异总览与后续研究方向

| 类别 | 模块 | 结论 |
|---|---|---|
| 已适配 | Flash `SOUND.BIN` 窗口 & `0x0102` | 地址重定位 + 末尾空零裁剪，防止越界覆盖 |
| 已适配 | 加速度计（`acc`） | 对齐 `LSM6DS3/L 0x6a` 探测与轮询参数 |
| 已适配 | Wi-Fi/BT 电源 & `SDIF2` | 对齐 `E144` 上下电顺序、保留 `SDIF2` 配置、关机清零引脚防漏电 |
| 已适配 | IO 扩展芯片（`PER_IOEXP`） | 替换驱动至 `BU18508`，按 `wake_list` 设置关机唤醒掩码防漏电 |
| 已适配 | FL-LM3 热靴供电 GPIO | 恢复 `pin 103`/`104` 启动方向为输出使能（`0x1100`），原生兼容 FL-LM3 |
| 已适配 | ARM 无线固件、`blebridge` 与 `mn-sdmmc` | 混搭固件解决驱动/射频 ABI，加长超时适配大 `.hcd`，延迟 `modprobe` 修复首次连接超时 |
| 兼容共用 | Linux 内核 / DTB / `brcmfmac` / USB-C PD 栈 | 直接复用 `E148` 实现 |
| 兼容映射 | 物理 `CP` 按键 | 在 `E144` 上默认映射至曝光补偿键（`+/-`），可正常使用 |
| 可选（`--enhanced`） | OMKit 加载器 + `SUPEROM5.OMX` | 纯 RAM 加载 `CREATPRF`/`FILMLOOK`/`LIVEND`、5 GHz VHT80、快门/ProCap、闪光灯与景深合成全镜头解锁，`0x0106` 保持纯净 |
| 后续方向 | `Micro-USB` vs `USB-C` | 核对无物理 PD 控制器时的充电与 MTP/PTP 边界行为 |
| 后续方向 | 传感器标定与长期功耗 | 电子水平仪精度/轴向、高速连拍与蓝牙休眠唤醒功耗 |
| 后续方向 | 插件生态与新版本 | 跟踪未来 `E148` v1.2+ 适配，探索更多 `.OMX` 插件能力 |

> 后续研究如需采集 ARM Linux 或无线运行时信息，可在构建时追加 `--diag` 开启非阻塞 SD 卡日志输出（`C:/ARMS99.TXT` 与 `C:/ARMBOOT.TXT`）。
