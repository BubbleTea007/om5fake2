# 精确补丁清单与分区参考

**中文** | [English](PATCH_REFERENCE.en.md)

所有偏移与字节均对应官方 **`OLY_E_148_1100_0000_0000.BIN`**（SHA-256 `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637`）解扰（descramble）后的载荷。

---

## 1. Flash 分区布局对比（`E148 v1.1` vs `E144 v1.2` vs `om5fake2`）

| 分区 flags | `E148 v1.1` 装载区间（长度） | `E144 v1.2` 装载区间（长度） | `om5fake2` 处理方式 |
|---|---|---|---|
| `0x0100` | `0x40780000..0x41f40000` (`0x17bffc0`) | `0x40780000..0x41f40000` (`0x17bffc0`) | 使用 `E148` + 37 处 MN10300 补丁 |
| `0x0101` | `0x42140000..0x42d40000` (`0xbfffc0`) | `0x42140000..0x42ea0000` (`0xd5ffc0`) | 原样保留 `E148` |
| `0x0106` | `0x42d40000..0x455e0000` (`0x289ffc0`) | `0x42ea0000..0x45a40000` (`0x2b9ffc0`) | 使用 `E148` + 重打包 `part[9]` SquashFS（`--enhanced` 时另含 4.5 的 `wl_test` / `isc_olnet` 补丁） |
| `0x0102` | `0x45c20000..0x46620000` (`0x9fffc0`) | `0x45cc0000..0x463c0000` (`0x6fffc0`) | `E148` 裁剪空零至 `0x45c20000..0x46360000` (`0x73ffc0`) |
| `0x010e` | `load=0x00000000` (`0x3ffc0`) | `load=0x00000000` (`0x3ffc0`) | **始终省略**（保留 `E144` 原厂） |

> 注：以上结束地址均按容器总长度 `load + len + 64` 计算；`0x0100` 与 `0x0101` 之间为 `LowGuard`（`0x41f40000..0x42140000`），`0x0102` 之后为 `SOUND.BIN`（`0x463c0000..0x469e0000`）。

---

## 2. `0x0100` MN10300 主固件补丁（共 37 处，均在未压缩段）

RAM 基址：`BASE_RAM = 0x60021020`，文件偏移：`offset = va - BASE_RAM`。  
压缩段范围（禁止触碰）：`[0x825fe0, 0xc87000)`、`[0xc9d7e0, 0x1284000)`。

### 2.1 加速度计适配（4 处）

> **重定位锚点与逻辑**：`ACC_MAIN` 位于 `0x60064deb`，`ACC_PROBE` 位于 `0x60064f1a`（经 I2C ch 10 访问设备 `0x6b`）。探测流程为读 `WHO_AM_I (reg 0x0f)`、写 `CTRL1_XL (reg 0x10)`；数据读取 `reg 0x20`（14 字节 `OUT_TEMP + OUTX/Y/Z`）在两代机身间完全一致。

| 名称 | VA | 偏移 | Before | After | 说明 |
|---|---:|---:|---|---|---|
| `acc_who_am_i_0x6a` | `0x60064f35` | `0x43f15` | `70` | `6a` | `WHO_AM_I` 校验改为 `LSM6DS3/L` |
| `acc_ctrl1_xl_0x10` | `0x60064f5c` | `0x43f3c` | `03` | `10` | `CTRL1_XL` 初始化值 |
| `acc_cycle_ms_80_a` | `0x60064e7b` | `0x43e5b` | `1e` | `50` | 轮询周期 30 ms → 80 ms |
| `acc_cycle_ms_80_b` | `0x60064e9c` | `0x43e7c` | `1e` | `50` | 轮询周期 30 ms → 80 ms |

### 2.2 Flash 声音窗口与保护区重定位（18 处）

| 名称 | VA | 偏移 | Before | After |
|---|---:|---:|---|---|
| `guard_sound_lo_1` | `0x6002175f` | `0x73f` | `00006246` | `00003c46` |
| `guard_sound_lo_2` | `0x600218d2` | `0x8b2` | `00006246` | `00003c46` |
| `res_loader_sound_lo` | `0x60178d58` | `0x157d38` | `00006246` | `00003c46` |
| `sound_fn_lo_1` | `0x60179dd5` | `0x158db5` | `00006246` | `00003c46` |
| `sound_fn_lo_2` | `0x60179de9` | `0x158dc9` | `00006246` | `00003c46` |
| `guard_sound_hi_1` | `0x60021769` | `0x749` | `0000c446` | `00009e46` |
| `guard_sound_hi_2` | `0x6002178c` | `0x76c` | `0000c446` | `00009e46` |
| `guard_sound_hi_3` | `0x600217eb` | `0x7cb` | `0000c446` | `00009e46` |
| `guard_sound_hi_4` | `0x600218da` | `0x8ba` | `0000c446` | `00009e46` |
| `guard_sound_hi_5` | `0x6002191e` | `0x8fe` | `0000c446` | `00009e46` |
| `nand_scan_hi` | `0x6005b7ed` | `0x3a7cd` | `0000c446` | `00009e46` |
| `guard_sound_lo_uc_1` | `0x60021774` | `0x754` | `00006286` | `00003c86` |
| `guard_sound_lo_uc_2` | `0x600218e5` | `0x8c5` | `00006286` | `00003c86` |
| `guard_sound_hi_uc_1` | `0x6002177e` | `0x75e` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_2` | `0x6002179a` | `0x77a` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_3` | `0x60021800` | `0x7e0` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_4` | `0x600218ed` | `0x8cd` | `0000c486` | `00009e86` |
| `guard_sound_hi_uc_5` | `0x6002192e` | `0x90e` | `0000c486` | `00009e86` |

### 2.3 Wi-Fi/BT 电源时序（6 处）

> **重定位锚点与逻辑**：围绕 `SDIF2` 引脚复用寄存器 `0x9b8018d0..0x9b801970` 可快速定位该组函数。`wifi_pwr_on` 跳过 `E148` 特有 `clk7`，按 `E144` 顺序拉高 `V38W` (bit 3) → `V18W` (bit 4) → `BT(LPO)` (bit 2) → `WL_REG_ON`，同时**保留 `E148` 的 `SDIF2` 时钟 68 / 复位 10 / 引脚 168..173 配置**；`wifi_pwr_off` 按相反顺序下电并复位/关闭 `SDIF2`；`bt_on` / `bt_off` 跳过 `V18W` 操作。

| 名称 | VA | 偏移 | 长度 | 说明 |
|---|---:|---:|---:|---|
| `wifi_clk7_noop` | `0x61429def` | `0x1408dcf` | 24 B | 跳过 `clk7` 控制，余字节填 `0xcb` NOP |
| `wifi_pwr_on` | `0x61429e1b` | `0x1408dfb` | 150 B | `E144` 上电顺序 + 保留 `E148` `SDIF2` 时钟 68 / 复位 10 / 引脚 168..173 |
| `wifi_pwr_off` | `0x61429edb` | `0x1408ebb` | 161 B | `E144` 下电顺序 + `SDIF2` 引脚复用/下拉清零（`0x9b8018d0..1970`、`0x9b8018cc..196c`）+ 复位/关时钟 |
| `bt_on_skip_v18w` | `0x61429fef` | `0x1408fcf` | 13 B | 跳过 `V18W` 置高（填 `0xcb` NOP） |
| `bt_off_skip_v18w` | `0x6142a02c` | `0x140900c` | 12 B | 跳过 `V18W` 拉低（填 `0xcb` NOP） |
| `bt_off_rev_cmp2` | `0x6142a04d` | `0x140902d` | 2 B | `a003` → `a002` |

### 2.4 `PER_IOEXP` IO 扩展芯片替换（9 处）

> **重定位锚点与逻辑**：位于 I2C ch 12（400 kHz）驱动内，将 TI `TCA6408A`（8-bit `0x40`，寄存器 `0x00=IN, 0x01=OUT, 0x02=POL, 0x03=CFG`）替换为 ROHM `BU18508`（8-bit `0x1C`，寄存器 `0x04=RESET, 0x08=INTEN, 0x10=GPI, 0x11=GPO, 0x12=WRSEL(0x1C), 0x13=XPD(0xFF)`）。引脚映射：`0=FnLever, 1=USB, 2=BT(LPO), 3=V38W, 4=V18W`。

| 名称 | VA | 偏移 | 长度 | 说明 |
|---|---:|---:|---:|---|
| `ioexp_addr_0x1c` | `0x6006f9ce` | `0x4e9ae` | 2 B | `8040` → `801c`（I2C 8-bit 地址） |
| `ioexp_check_reg_0x12` | `0x6006e9c8` | `0x4d9a8` | 2 B | `8003` → `8012`（读 `WRSEL`） |
| `ioexp_check_cmp_0x1c` | `0x6006ea6d` | `0x4da4d` | 2 B | `a503` → `a51c`（比较 `WRSEL == 0x1c`） |
| `ioexp_hw_init` | `0x6006ea86` | `0x4da66` | 51 B | 写 `WRSEL(0x12)=0x1C`、`XPD(0x13)=0xFF` |
| `ioexp_poll_regs` | `0x6006f3f3` | `0x4e3d3` | 119 B | 轮询 `INTEN(0x08)`、`GPI(0x10)`、`GPO(0x11)` |
| `ioexp_async_read` | `0x6006edbc` | `0x4dd9c` | 14 B | 异步读取 `0x10`/`0x11` |
| `ioexp_write_gpo` | `0x6006ee0a` | `0x4ddea` | 55 B | 写 `GPO(0x11)`（保留 bit0/1） |
| `ioexp_input_irq` | `0x6006ef41` | `0x4df21` | 13 B | 中断读取 `GPI(0x10)` |
| `ioexp_sleep_inten` | `0x6006ecc0` | `0x4dca0` | 75 B | 遍历 `wake_list`（`0x1223` FnLever → bit 0，`0x0400` USB → bit 1）写 `INTEN(0x08)`（关机 `0x02`、休眠 `0x03`，对齐 `E144 0x6006dde3`） |

完整逐字节定义以 [scripts/build_om5fake2.py](../scripts/build_om5fake2.py) 中的 `E148_MAIN_PATCHES` 为准。

---

## 3. `0x0102` 裁剪几何

- 原始长度：`0x9fffc0`（装载基址 `0x45c20000`）
- 裁剪长度：`0x73ffc0`（校验裁剪区间 `[0x73ffc0, 0x9fffc0)` 全为 `0x00`）
- 容器结束地址：`0x45c20000 + 0x73ffc0 + 0x40 = 0x46360000`
- 距离 `SOUND.BIN`（`0x463c0000`）安全余量：`0x60000`（384 KiB）

---

## 4. `0x0106` 分区与 ARM SquashFS 补丁

### 4.1 `part[9]` 子表结构与 SquashFS 几何参数

`part[9]` 位于 `E148 0x0106` 解扰载荷偏移 `0x18fffe0`（Flash 地址 `0x44640000`，总长 `0x00efffc0`）：

| 子项 | 表项偏移（相对 `part[9]`） | Flash 地址 | 原始长度 | 用途 |
|---|---|---:|---:|---|
| `sub[0]` | `+0x20` | `0x44640800` | `0x800` | 引导元数据 |
| `sub[1]` | `+0x30` | `0x44641000` | `0x12000` | 二级引导 / stub |
| `sub[2]` | `+0x40` | `0x44653000` | `0x800` | 头/参数表 |
| `sub[3]` | `+0x50` | `0x44653800` | `0x25b800` | ARM Linux `5.10.197` `zImage` |
| `sub[4]` | `+0x60` | `0x448af000` | `0x1000` | Device Tree Blob (DTB) |
| `sub[5]` | `+0x70` | `0x448b0000` | `0x8bd000`（原始） | SquashFS rootfs（偏移 `part[9]+0x270000 = 0x1b6ffe0`） |

- `sub[5].size` 位于 `0x18fffe0 + 0x74`（4 KiB 对齐），最大允许对齐长度：`0x00c8f000`（末尾留 `0x1000` 边界）。
- SquashFS 参数：`version 4.0`、`lzo`、`-b 131072`、`-no-tailends`、`-exports`、`flags=0x00c0`、`xattr_id_table_start=0xffffffffffffffff`、203 个设备节点与 3 处权限/属主覆盖。
- `E144 v1.2` `0x0106` 内 gzipped cpio initrd 起始偏移：`0x1ED1FE0`；构建脚本自动从中提取：
  - `lib/firmware/bcm943455wlsagb_Type1MW_Common_MP_olympus.txt`
  - `lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd`

### 4.2 `usr/bin/blebridge` 补丁

| 偏移 | Before | After | 说明 |
|---:|---|---|---|
| `0xa870` | `090053e3` (`cmp r3, #9`) | `310053e3` (`cmp r3, #49`) | `oly_ble_mgt_open()` 重试上限从 10 次 (1.0 s) 恢复为 50 次 (5.0 s)，与 `E144` `0x10ac8` 一致；补丁后 SHA-256 `f8ca1a877de06612c8352478ca45d80958f83b4e44a72ca5342834a96714a696` |

### 4.3 无线固件文件与符号链接

| 路径 | 类型 | 大小 / 目标 | SHA-256 |
|---|---|---|---|
| `/lib/firmware/cypress/cyfmac43455-sdio.bin` | 文件 `0644` | `609,309` B | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| `/lib/firmware/cypress/cyfmac43455-sdio.clm_blob` | 文件 `0644` | `4,733` B | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |
| `/lib/firmware/cypress/cyfmac43455-sdio.txt` | 文件 `0644` | `2,560` B | `c3a6aa0f1df27f43b4eaedf7fbccf1842c08d235771f81f1cfdfca2fac3ebe5b` |
| `/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd` | 文件 `0644` | `60,997` B | `ba1c2e419bf5a75ce6884cd0275fdc7025648bb7f33e139ea1655d3396b2aab7` |
| `/lib/firmware/cypress/cyfmac43439-sdio.txt` | 符号链接 | `cyfmac43455-sdio.txt` | — |
| `/lib/firmware/CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd` | 符号链接 | `BCM4345C0_003.001.025.0144.0266.hcd` | — |

### 4.4 `/etc/init.d/wifi` 与 `/etc/init.d/S99oly`
- 默认纯净模式：
  - `/etc/init.d/S99oly`：保持官方原样。
  - `/etc/init.d/wifi`：仅将 `HCD_FILE` 改为 `/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd`，保留原厂 `bsa_server`（`-b` 与 `-all=0`）与 `blebridge` 启动方式。
- `--diag` 诊断模式（可选）：
  - 在 `S99oly` 追加 `C:/ARMS99.TXT` 输出。
  - 在 `wifi` 将 `blebridge` 重定向至 `/tmp/ble.log` 并在 `+8s` 输出 `C:/ARMBOOT.TXT`；其中额外采集 `/etc/hostapd.conf`、`hostapd` PID/运行目录、`wl_test*` 与 `/tmp/wl_test.log`、`wl status/chan_info/bss`、NVRAM 末尾、`/proc/net/wireless` 与 `dmesg` 末尾。

### 4.5 可选固件增强 `--enhanced`：Wi-Fi 5 GHz 补丁（默认关闭）

> 仅在使用 `--enhanced` 构建时生效，`0x0100` 主固件 37 处补丁与 `0x0102`/`0x010e` 均不受影响；默认构建完全保持原厂行为。  
> **硬件前提**：本补丁仅适用于 **OM-5 Mark I（E144）** 的 Murata Type 1MW / Infineon CYW43455 双频 802.11ac 硬件（2.4/5 GHz、1×1、20/40/80 MHz、最高 433.3 Mbps PHY）；**OM-5 Mark II（E148）** 原机为 Murata Type 1YN / CYW43439（仅 2.4 GHz 802.11n，无 5 GHz 射频），**不适用**。

#### 4.5.1 `/usr/bin/wl_test` 动态信道选择包装脚本

- 原 `/usr/bin/wl_test`（ELF 32-bit ARM PIE，`9,516` B，SHA-256 `0536ab417a91bb600aa92f0b1852e16ad8ce7b7139fe473c3e4b320f76d0b19b`）改名为 `/usr/bin/wl_test.orig` 保留（`0755`）。
- `/usr/bin/wl_test` 替换为 `0755` shell 脚本：
  1. `ch_sel` 时先执行 `wl down` / `wl up`；
  2. 用 `wl chan_info` 过滤 36/40/44/48 中处于活动状态（`A Band` 且非 `Restricted/Passive`）的信道；
  3. 对这些信道执行 `wl scan -c <列表>`，等待 1 秒后用 `wl scanresults` 统计各信道 AP 数，选 AP 最少者并以其作为**进程退出码**返回给 `isc_olnet`；
  4. 若无可用 5 GHz 信道或扫描失败，则 `exec /usr/bin/wl_test.orig ch_sel` 回退原厂 2.4 GHz 1/6/11 逻辑；
  5. 其他参数透传 `wl_test.orig`。
- 脚本 SHA-256：干净版 `5b72c92fa17eef988b26667486595fe47caf54c3a60f0579701984714b57aba1`；`--diag` 版因启用 `log()` 写入 `/tmp/wl_test.log` 为 `5699a23be4e2fee89e994fcac5945f767ca806852efbaa344c7e3cf2a722e754`。

#### 4.5.2 `/usr/bin/isc_olnet` NVRAM 区域码补丁

| 偏移 | Before | After | 说明 |
|---:|---|---|---|
| `0x0f860` | `63636f64653d25730d0a0000`（`ccode=%s\r\n\0\0`） | `63636f64653d4a500d0a0000`（`ccode=JP\r\n\0\0`） | `ol_wifi_nvram_country_set()` 固定写入 `ccode=JP` |
| `0x0f86c` | `7265677265763d25640d0a00`（`regrev=%d\r\n\0`） | `7265677265763d300d0a0000`（`regrev=0\r\n\0\0`） | 固定写入 `regrev=0`（与原主固件值一致） |

- 两处补丁后 `/usr/bin/isc_olnet` SHA-256：`ecc2bddd87dccb1742e072c00ad3962c4296ee0b27af039c2a6e1f00874d4539`。
- 由此 `/etc/hostapd.conf` 走 `isc_olnet` 原有 5 GHz 分支，生成包含以下关键项的配置：`interface=wlan0`、`driver=nl80211`、`ieee80211n=1`、`ieee80211ac=1`、`wmm_enabled=1`、`ieee80211d=1`、`ieee80211h=1`、`country_code=JP`、`hw_mode=a`、`channel=<36|40|44|48>`、`vht_oper_chwidth=1`、`vht_oper_centr_freq_seg0_idx=42`、`ht_capab=[HT40-][HT40+][SHORT-GI-20][SHORT-GI-40]`、`vht_capab=[SHORT-GI-80]`。
- `build_manifest.json` 顶层记录 `enhanced_enabled`，`squashfs_repack.wifi_5g` 记录脚本/ELF/`isc_olnet` 哈希与补丁前后 hex。

---

## 5. 保护区清单（`E144_GUARDS`）

| 保护区 | 起始地址 | 结束地址 |
|---|---:|---:|
| `BL+F1+F2+NVRAM` | `0x40000000` | `0x40780000` |
| `LowGuard` | `0x41f40000` | `0x42140000` |
| `SOUND` | `0x463c0000` | `0x469e0000` |
| `HighArea` | `0x469e0000` | `0x50000000` |
