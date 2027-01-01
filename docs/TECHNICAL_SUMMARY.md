# 技术总结：OM-5 Mark II (`E148` v1.1) → OM-5 Mark I (`E144`)

**中文** | [English](TECHNICAL_SUMMARY.en.md)

本文记录将 **OM-5 Mark II (`E148` v1.1)** 官方固件移植到 **OM-5 Mark I (`E144`)** 硬件的最终改动点与改动原因。

详细偏移与补丁字节表见 [PATCH_REFERENCE.md](PATCH_REFERENCE.md)。

---

## 1. 移植策略与安全红线

采用**最小差异（minimal-diff）**方案：
- 保留 `E148` 的 `0x0100`（MN10300 主程序与 RTOS）、`0x0101`（资源）、`0x0102`（图像资源，仅裁剪末尾空零）、`0x0106`（**Linux `5.10.197`** 内核与 `brcmfmac v5.15.58` 驱动）。
- 仅修补两代机身之间的硬件与配套固件差异。

### 安全红线
- **永不修改/覆盖**：
  - `0x40000000..0x40780000`（Bootloader + F1/F2 + NVRAM）
  - `0x463c0000..0x469e0000`（真机 `SOUND.BIN`）
  - `0x010e` 分区（始终省略，保留 `E144` 原厂）
- 构建脚本 `scripts/build_om5fake2.py` 与校验脚本 `scripts/verify_container.py` 均强制校验以上边界与 SHA-256。

---

## 2. 六大核心适配模块与可选增强

### 2.1 Flash 分区与 `SOUND.BIN` 地址对齐
- `E144` 的 `SOUND.BIN` 位于 **`0x463c0000..0x469e0000`**，`E148` 默认指向 `0x46620000..0x46c40000`。
- 在 `0x0100` 未压缩段完成 **18 处** 4 字节地址重定位：
  - `0x46620000` → `0x463c0000`（5 处）
  - `0x46c40000` → `0x469e0000`（6 处）
  - 非缓存镜像 `0x86620000` → `0x863c0000`（2 处）
  - 非缓存镜像 `0x86c40000` → `0x869e0000`（5 处）
- 对 `0x0102` 末尾连续空零裁剪：`0x9fffc0` → `0x73ffc0`（装载结束于 `0x46360000`，在 `SOUND.BIN` 之前保留 **384 KiB** 余量）。

### 2.2 加速度计（`acc`）适配
- `E148` 期望 ST `0x70`（`LSM6DSO/DSV`），`E144` 硬件为 `0x6a`（`LSM6DS3/L`）。
- 在 `0x0100` 未压缩段修补 **4 处**：
  - `WHO_AM_I`：`0x70` → `0x6a`（`0x60064f35`）
  - `CTRL1_XL`：`0x03` → `0x10`（`0x60064f5c`）
  - 轮询周期：`0x1e` (30 ms) → `0x50` (80 ms)（`0x60064e7b`、`0x60064e9c`）

### 2.3 Wi-Fi/BT 上电时序与 `SDIF2` 复原
- 对齐 `E144` Type 1MW (`BCM43455`) 上下电顺序，修补 `0x61429def..0x6142a04d` 共 **6 处**：
  - 跳过 `E148` 特有的 `clk7` 控制
  - 按 `E144` 顺序控制 `V38W` / `V18W` / `BT(LPO)` / `WL_REG_ON`
  - 跳过 `bt_on` / `bt_off` 中的 `V18W` 操作，将 `bt_off2` 版本比较 `cmp 3` 改为 `cmp 2`
- **关键点**：`wifi_pwr_on` / `wifi_pwr_off` 中必须保留 `E148` 的 **`SDIF2` 时钟 68、复位 10 与引脚 168..173（`0x9b8018d0..0x9b801970`）配置**，否则 Linux 侧 `mn-sdmmc` 会触发 Data Abort (`0x1406`)。

### 2.4 IO 扩展芯片（`PER_IOEXP`）跨芯片驱动替换
静态反汇编证实两代机身在 I2C ch 12（400 kHz）挂载了完全不同的 IO Expander：

| 项 | `E148`（OM-5 Mk2） | `E144`（OM-5 Mk1） |
|---|---|---|
| 芯片型号 | TI `TCA6408A` | ROHM `BU18508` |
| 8-bit 地址（7-bit） | `0x40`（`0x20`） | **`0x1C`（`0x0E`）** |
| 寄存器 | `0x00=IN`, `0x01=OUT`, `0x02=POL`, `0x03=CFG(0x03)` | `0x04=RESET`, `0x08=INTEN(0x03)`, `0x10=GPI`, `0x11=GPO`, `0x12=WRSEL(0x1C)`, `0x13=XPD(0xFF)` |
| 引脚分配 | — | `0=FnLever`, `1=USB`, `2=BT(LPO)`, `3=V38W`, `4=V18W` |

在 `0x6006ecc0..0x6006f9ce` 完成 **9 处** MN10300 补丁，以匹配 `E144` 硬件上的 `BU18508`，确保 Wi-Fi SDIO 与蓝牙电源/时钟控制正常工作。

### 2.5 ARM Linux `0x0106` SquashFS 无线固件适配
- **固件混搭原因**：保留 `E148` 的 `Linux 5.10.197` 内核与 `brcmfmac v5.15.58`，该驱动要求配套的 `7.45.265` 固件 ABI 与 `.clm_blob`（来自官方 **Infineon FMAC `release-v5.15.58-2023_0901`** 的 `cyfmac43455-sdio.{bin,clm_blob}`）；而 NVRAM（`.txt`）绑定 `E144` 板级射频参数、`.hcd` 绑定 `BCM4345C0` 芯片 ROM，因此需从 `E144` initrd 提取原厂 `cyfmac43455-sdio.txt` 与 `BCM4345C0_003.001.025.0144.0266.hcd`。
- 创建 2 个符号链接以兼容 `E148` 用户态硬编码路径：
  - `/lib/firmware/cypress/cyfmac43439-sdio.txt -> cyfmac43455-sdio.txt`（供 `isc_olnet` 运行时动态写入 MAC/地区码）
  - `/lib/firmware/CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd -> BCM4345C0_003.001.025.0144.0266.hcd`（供 `/usr/bin/blebridge` 调用 `bsa_server` 的硬编码路径）
- `/etc/init.d/wifi` 中 `HCD_FILE` 指向 `BCM4345C0_003.001.025.0144.0266.hcd`。
- **SquashFS 重打包不变量**：
  1. 使用 `squashfs-tools >= 4.5` 与 LZO 128 KiB block（`-no-tailends -exports`）；
  2. 通过 `-all-root -pseudo-override -pf` 完整保留全部 **203** 个静态设备节点与 **3** 处特殊权限/属主覆盖；
  3. 清除宿主机 xattr，确保超块 `flags=0x00c0`、`xattr_id_table_start=0xffffffffffffffff`；
  4. `sub[5].size`（位于 `part[9]+0x74`）按 4 KiB 对齐，且不超过上限 `0x00c8f000`。

### 2.6 蓝牙 `blebridge` 超时补丁
- **改动原因**：
  - `E148` 配套的 `CYW4343A2` `.hcd` 仅 **`6,768` B（30 条命令）**，而 `E144` 配套的 `BCM4345C0` `.hcd` 为 **`60,997` B（308 条命令，约 10 倍体积）**。
  - `E148` 的 `usr/bin/blebridge` 在 `oly_ble_mgt_open()` 中将每 100 ms 的重试上限设为 **`cmp r3, #9`（10 次 = 1.0 s）**（偏移 `0xa870`），低于 `E144` 的 **`cmp r3, #49`（50 次 = 5.0 s）**（偏移 `0x10ac8`）。
  - `BCM4345C0` `.hcd` 经 `/dev/ttyS1` 下载耗时超过 1.0 s 时会提前触发超时，调用 `oly_ble_bsa_server_cont(2)`（`kill -TERM` + 删除 PID 文件）终止 `bsa_server`，导致蓝牙无法被搜索、断开连接卡死、蓝牙图标闪烁及拨钮无法关机。
- **改动点**：仅修补 **4 字节 ARM 指令**（`/usr/bin/blebridge @ 0xa870`）：`090053e3` → `310053e3`（`cmp r3, #49`），恢复与 `E144` 一致的 5.0 s 等待上限。

### 2.7 可选固件增强 `--enhanced`：Wi-Fi 5 GHz / 802.11ac VHT80 解锁（默认关闭）
- **硬件前提（仅限 OM-5 Mark I / E144）**：此增强能够生效的根本原因是 E144 机身搭载的 **Murata Type 1MW / Infineon CYW43455（BCM43455）** 本身支持双频 5 GHz 与 802.11ac；E144 NVRAM 也包含 `aa2g=1`/`aa5g=1`、`rxchain=1`/`txchain=1`、`mcsbw805g*`、`btc_mode=1` 等双频 1×1 80 MHz 射频参数。对比之下，**OM-5 Mark II（E148）原机使用 Murata Type 1YN / CYW43439，仅支持 2.4 GHz 802.11n，没有 5 GHz 射频前端；因此本增强仅适用于 E148 固件移植到 E144 硬件的组合，不适用于 E148 原机，也不保证在其他硬件上生效**。

| 机身 | 无线模块 / 芯片 | Wi-Fi 硬件能力 |
|---|---|---|
| OM-5 Mark I（E144） | Murata Type 1MW / Infineon CYW43455（BCM43455） | 2.4/5 GHz 双频，802.11a/b/g/n/ac，1×1 SISO，20/40/80 MHz，最高 433.3 Mbps PHY |
| OM-5 Mark II（E148） | Murata Type 1YN / CYW43439 | 仅 2.4 GHz，802.11b/g/n；无 5 GHz 射频，不适用本增强 |

- **背景**：E148 的 `isc_olnet` 本身已包含完整的 5 GHz hostapd 生成分支：当 AP 信道 `> 14` 时，`ap_conf_add_channel` 会输出 `ieee80211d=1`、`ieee80211h=1`、`country_code=JP`、`hw_mode=a`、`channel=%d`、`vht_oper_chwidth=1`、`vht_oper_centr_freq_seg0_idx=%d`，`ap_conf_add_misc` 追加 `ht_capab=[HT40-][HT40+][SHORT-GI-20][SHORT-GI-40]` 与 `vht_capab=[SHORT-GI-80]`，`ap_conf_add_if` 无条件写入 `ieee80211n=1`/`ieee80211ac=1`/`wmm_enabled=1`。
- **阻塞原因**：
  1. 主固件下发的 352 字节 Wi-Fi 配置中 `channel=0`，`isc_olnet` 于是执行 `/usr/bin/wl_test ch_sel` 并以其**退出码**作为 AP 信道；原厂 `wl_test` 只在 2.4 GHz 的 1/6/11 中扫描选择。
  2. 主固件配置中的 `ccode=XZ` / `regrev=0` 会被原厂 `ol_wifi_nvram_country_set()` 追加写入 NVRAM（运行在 overlay 可写层，不写 Flash）；`XZ` 在 43455 CLM 中会让 5 GHz 信道显示为 `Restricted, Passive`，固件随之拒绝启动 AP：`brcmf_cfg80211_start_ap: SET SSID error (-52)` → `AP-DISABLED`。
- **改动（仅 `0x0106` SquashFS，默认关闭；后续增强统一归入 `--enhanced`）**：
  1. 原 `/usr/bin/wl_test` 保留为 `/usr/bin/wl_test.orig`；`/usr/bin/wl_test` 替换为 `0755` shell 包装脚本。`ch_sel` 时先 `wl down/up`，用 `wl chan_info` 过滤出 36/40/44/48 中处于活动状态（`A Band` 且非 `Restricted/Passive`）的信道，再 `wl scan -c ...` 并用 `wl scanresults` 统计各信道 AP 数，选最空闲者以退出码返回；若没有可用 5 GHz 信道或扫描失败，则 `exec /usr/bin/wl_test.orig ch_sel`，回退原厂 2.4 GHz 1/6/11 逻辑。其他参数透传给 `wl_test.orig`。
  2. 等长替换 `/usr/bin/isc_olnet` 的两处 `fprintf` 格式串：`0xf860` 的 `ccode=%s\r\n` → `ccode=JP\r\n`，`0xf86c` 的 `regrev=%d\r\n` → `regrev=0\r\n`，使运行时追加的 NVRAM 区域码固定为 `JP/0`，与 hostapd 模板原有的 `country_code=JP` 一致。
- **真机验证（E144）**：NVRAM 末尾为 `ccode=JP` / `regrev=0`；`wl chan_info` 中 36/40/44/48 为 `A Band`（非 Restricted/Passive）；`/etc/hostapd.conf` 含 `hw_mode=a`、`channel=36`、`ieee80211ac=1`、`vht_oper_chwidth=1`、`vht_oper_centr_freq_seg0_idx=42`、`vht_capab=[SHORT-GI-80]`；日志出现 `AP-ENABLED`，不再出现 `SET SSID error (-52)`；手机连接与 OI.Share 控制正常。
- **注意与限制**：
  - 区域码目前固定为 `JP`，信道仅自动使用非 DFS 的 36/40/44/48；它们在多数地区可用，但室内使用/发射功率合规要求因国家而异，正式发布前应做区域自适应配置。
  - rootfs 未带签名 `regulatory.db`，内核日志会有 `cfg80211: failed to load regulatory.db`，当前不影响 brcmfmac 自定义 regdomain + 固件 NVRAM `ccode=JP` 的路径。
  - hostapd 启动后约 8 秒处于 `HT_SCAN`，之后才 `AP-ENABLED`。
  - OI.Share 完整原图下载卡住问题尚待定位（连接、控制与看图正常；需区分是 `lighttpd`/`isc_file`/FastCGI 文件服务还是大流量链路问题）。

---

## 3. 硬件差异总览与后续研究方向

| 类别 | 模块 | 说明 |
|---|---|---|
| 已适配差异 | Flash `SOUND.BIN` 窗口 | 18 处地址重定位 + `0x0102` 裁剪（留 384 KiB 余量） |
| 已适配差异 | 加速度计（`acc`） | ST `LSM6DSO/DSV 0x70` → `LSM6DS3/L 0x6a`（4 处） |
| 已适配差异 | Wi-Fi/BT 上下电 & `SDIF2` | 对齐 `E144` 上下电顺序并保留 `E148` `SDIF2` 配置（6 处） |
| 已适配差异 | IO 扩展芯片（`PER_IOEXP`） | TI `TCA6408A (0x40)` → ROHM `BU18508 (0x1C)`（9 处） |
| 已适配差异 | ARM 无线固件与 `blebridge` | Infineon `v5.15.58` + `E144` NVRAM/`.hcd` + 2 个符号链接 + `blebridge` 5.0 s 超时上限 |
| 兼容共用 | Linux 内核 / DTB / 驱动 | `Linux 5.10.197` + DTB 与 `brcmfmac v5.15.58` 直接复用 |
| 兼容共用 | USB-C / PD 软件栈 | 两代均沿用 TruePic IX / OM-1 族 `PC_PD_COM` / `USB_PD` 软件框架 |
| 可选增强（`--enhanced`） | Wi-Fi 5 GHz / 802.11ac VHT80 | 动态选择 36/40/44/48（2.4 GHz 回退）+ `isc_olnet` NVRAM `ccode=JP/regrev=0`（仅 `0x0106`，仅适用于 E144 Type 1MW / 43455 硬件；区域码/合规与下载问题见 2.7） |
| 待研究 / 长期观察 | `Micro-USB` vs `USB-C` | 物理无 PD 控制器时的充电、供电与 MTP/PTP 边界行为 |
| 待研究 / 长期观察 | 物理 `CP` 按键映射 | `E144` 无独立 `CP` 物理键，可进一步核对按键表与自定义 Fn 映射 |
| 待研究 / 长期观察 | 传感器标定与续航 | 电子水平仪精度/轴向、高速连拍及蓝牙长期休眠唤醒功耗 |
| 待研究 / 长期观察 | 新版本与生态集成 | 跟踪未来 `E148` v1.2+ 重定位适配，以及与 `omkit` 等社区项目的整合 |

- 仓库中的 `scripts/build_om5fake2.py` **默认输出纯净正式版**（不包含任何诊断日志脚本，`--enhanced` 也默认关闭）；后续研究若需采集 ARM Linux 或无线运行时信息，可传入 `--diag` 输出 `C:/ARMS99.TXT`（`uname`/`lsmod`/目录/`dmesg`）与 `C:/ARMBOOT.TXT`（`ps`/`ifconfig`/`hostapd_cli`/`hostapd.conf`/`wl_test.log`/`wl chan_info`/`wl status`/NVRAM 末尾/`dmesg` 末尾/`ble.log`/`syslog`）。
