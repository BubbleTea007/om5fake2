# 补丁参考：精确细节与参数

**中文** | [English](PATCH_REFERENCE.en.md)

本文记录每一项改动的**精确地址、偏移、补丁字节、容器/SquashFS 参数与 SHA-256**，对应官方 **`OLY_E_148_1100_0000_0000.BIN`**（SHA-256 `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637`）解扰后的载荷。  
改动动机与原因见 [TECHNICAL_SUMMARY.md](TECHNICAL_SUMMARY.md)。

---

## 1. Flash 分区布局与容器头

| 分区 flags | `E148 v1.1` 装载区间（长度） | `E144 v1.2` 装载区间（长度） | `om5fake2` 输出 |
|---|---|---|---|
| `0x0100` | `0x40780000..0x41f40000` (`0x17bffc0`) | `0x40780000..0x41f40000` (`0x17bffc0`) | `E148` + 37 处 MN10300 补丁（`ver=0x1100` 固定；`--enhanced` 含 §2.5） |
| `0x0101` | `0x42140000..0x42d40000` (`0xbfffc0`) | `0x42140000..0x42ea0000` (`0xd5ffc0`) | 原样保留 `E148` |
| `0x0106` | `0x42d40000..0x455e0000` (`0x289ffc0`) | `0x42ea0000..0x45a40000` (`0x2b9ffc0`) | `E148` + 重打包 `part[9]` SquashFS（纯净，不含 5 GHz 补丁） |
| `0x0102` | `0x45c20000..0x46620000` (`0x9fffc0`) | `0x45cc0000..0x463c0000` (`0x6fffc0`) | `E148` 裁剪空零至 `0x45c20000..0x46360000` (`0x73ffc0`) |
| `0x010e` | `load=0x00000000` (`0x3ffc0`) | `load=0x00000000` (`0x3ffc0`) | **始终省略** |

- 结束地址按 `load + len + 64`（含 32 B 头 + 32 B 尾）计算。
- 默认容器参数：`model=0x1440`（`--model 1480` 用于 `OL_SALES/`）、`--file-ver 9999`、`0x0100 ver=0x1100`。

---

## 2. `0x0100` MN10300 主固件补丁（共 37 处）

RAM 基址：`BASE_RAM = 0x60021020`，文件偏移：`offset = va - BASE_RAM`。  
压缩段（禁止触碰）：`[0x825fe0, 0xc87000)`、`[0xc9d7e0, 0x1284000)`。

### 2.1 加速度计（4 处）

锚点：`ACC_MAIN = 0x60064deb`，`ACC_PROBE = 0x60064f1a`（I2C ch 10，设备 `0x6b`，读 `reg 0x0f` `WHO_AM_I`、写 `reg 0x10` `CTRL1_XL`）。

| 名称 | VA | 偏移 | Before | After | 说明 |
|---|---:|---:|---|---|---|
| `acc_who_am_i_0x6a` | `0x60064f35` | `0x43f15` | `70` | `6a` | `WHO_AM_I` 校验值 |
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

锚点：`SDIF2` 引脚复用寄存器 `0x9b8018d0..0x9b801970`；下拉寄存器 `0x9b8018cc..0x9b80196c`。

| 名称 | VA | 偏移 | 长度 | 操作 |
|---|---:|---:|---:|---|
| `wifi_clk7_noop` | `0x61429def` | `0x1408dcf` | 24 B | 跳过 `clk7` 控制，余字节填 `0xcb` NOP |
| `wifi_pwr_on` | `0x61429e1b` | `0x1408dfb` | 150 B | 按 `V38W(3) → V18W(4) → BT(LPO)(2) → WL_REG_ON` 上电，保留 `E148` `SDIF2` clk 68 / rst 10 / pinmux 168..173 |
| `wifi_pwr_off` | `0x61429edb` | `0x1408ebb` | 161 B | 按逆序下电，清零 `SDIF2` pinmux（`0x9b8018d0..1970`）与 pull-down（`0x9b8018cc..196c`），关闭 rst 10 / clk 68 |
| `bt_on_skip_v18w` | `0x61429fef` | `0x1408fcf` | 13 B | 填 `0xcb` NOP，跳过 `V18W` 置高 |
| `bt_off_skip_v18w` | `0x6142a02c` | `0x140900c` | 12 B | 填 `0xcb` NOP，跳过 `V18W` 拉低 |
| `bt_off_rev_cmp2` | `0x6142a04d` | `0x140902d` | 2 B | `a003` → `a002` |

### 2.4 `PER_IOEXP` IO 扩展芯片（9 处）

I2C ch 12（400 kHz）：`TCA6408A`（8-bit `0x40`，`0x00..0x03`）→ `BU18508`（8-bit `0x1C`，`0x04=RESET`、`0x08=INTEN`、`0x10=GPI`、`0x11=GPO`、`0x12=WRSEL(0x1C)`、`0x13=XPD(0xFF)`）。

| 名称 | VA | 偏移 | 长度 | 操作 |
|---|---:|---:|---:|---|
| `ioexp_addr_0x1c` | `0x6006f9ce` | `0x4e9ae` | 2 B | `8040` → `801c` |
| `ioexp_check_reg_0x12` | `0x6006e9c8` | `0x4d9a8` | 2 B | `8003` → `8012`（读 `WRSEL`） |
| `ioexp_check_cmp_0x1c` | `0x6006ea6d` | `0x4da4d` | 2 B | `a503` → `a51c`（比较 `WRSEL == 0x1c`） |
| `ioexp_hw_init` | `0x6006ea86` | `0x4da66` | 51 B | 写 `WRSEL(0x12)=0x1C`、`XPD(0x13)=0xFF` |
| `ioexp_poll_regs` | `0x6006f3f3` | `0x4e3d3` | 119 B | 轮询 `INTEN(0x08)`、`GPI(0x10)`、`GPO(0x11)` |
| `ioexp_async_read` | `0x6006edbc` | `0x4dd9c` | 14 B | 异步读取 `0x10`/`0x11` |
| `ioexp_write_gpo` | `0x6006ee0a` | `0x4ddea` | 55 B | 写 `GPO(0x11)`（保留 bit0/1） |
| `ioexp_input_irq` | `0x6006ef41` | `0x4df21` | 13 B | 中断读取 `GPI(0x10)` |
| `ioexp_sleep_inten` | `0x6006ecc0` | `0x4dca0` | 75 B | 遍历 `wake_list`（`0x1223` → bit 0，`0x0400` → bit 1）写 `INTEN(0x08)`（关机 `0x02`、休眠 `0x03`，对齐 `E144 0x6006dde3`） |

完整逐字节定义见 [scripts/build_om5fake2.py](../scripts/build_om5fake2.py) 中的 `E148_MAIN_PATCHES`。

### 2.5 可选 `--enhanced`：OMKit 加载器补丁（4 处，363 B）

来自 `om5m2/fw1100` release `patch.json`，全部位于未压缩区且与 `E148_MAIN_PATCHES` 零重叠：

| 名称 | VA | 偏移 | 长度 | Before | After |
|---|---:|---:|---:|---|---|
| `omk_site_hook` | `0x601b1362` | `0x190342` | 5 B | `cf20f8fefc` | `dc5ee13f00` |
| `omk_site_trampoline` | `0x605af4c0` | `0x58e4a0` | 42 B | `ff` × 42 | `cff8f2e4...821ec0ff` |
| `omk_hook` | `0x605af510` | `0x58e4f0` | 312 B | `ff` × 312 | `fccc4200...4e007200` |
| `omk_data` | `0x615ee7c0` | `0x15cd7a0` | 4 B | `ffffffff` | `00000000` |

完整逐字节定义见 [scripts/build_om5fake2.py](../scripts/build_om5fake2.py) 中的 `OMKIT_LOADER_PATCHES`；`build_manifest.json` 在 `--enhanced` 模式下记录顶层 `enhanced_enabled: true` 及 `omkit_loader`（`platform`、`build`、`patch_count`、`total_bytes`）。

---

## 3. `0x0102` 裁剪几何

- 原始长度：`0x9fffc0`（装载基址 `0x45c20000`）
- 裁剪长度：`0x73ffc0`（校验 `[0x73ffc0, 0x9fffc0)` 全为 `0x00`）
- 容器结束：`0x45c20000 + 0x73ffc0 + 0x40 = 0x46360000`
- 距 `SOUND.BIN`（`0x463c0000`）余量：`0x60000`（384 KiB）

---

## 4. `0x0106` 分区与 ARM SquashFS 补丁

### 4.1 `part[9]` 子表与重打包参数

`part[9]` 位于 `E148 0x0106` 解扰载荷偏移 `0x18fffe0`（Flash `0x44640000`，总长 `0x00efffc0`）：

| 子项 | 表项偏移（相对 `part[9]`） | Flash 地址 | 原始长度 | 用途 |
|---|---|---:|---:|---|
| `sub[0]` | `+0x20` | `0x44640800` | `0x800` | 引导元数据 |
| `sub[1]` | `+0x30` | `0x44641000` | `0x12000` | 二级引导 / stub |
| `sub[2]` | `+0x40` | `0x44653000` | `0x800` | 头/参数表 |
| `sub[3]` | `+0x50` | `0x44653800` | `0x25b800` | ARM Linux `5.10.197` `zImage` |
| `sub[4]` | `+0x60` | `0x448af000` | `0x1000` | DTB |
| `sub[5]` | `+0x70` | `0x448b0000` | `0x8bd000`（原始） | SquashFS rootfs（偏移 `0x1b6ffe0`） |

- `sub[5].size` 位于 `0x18fffe0 + 0x74`（4 KiB 对齐），最大允许 `0x00c8f000`（末尾留 `0x1000`）。
- `mksquashfs` 参数：`version 4.0`、`lzo`、`-b 131072`、`-no-tailends`、`-exports`、`-all-root`、`-pseudo-override -pf`；超块 `flags=0x00c0`、`xattr_id_table_start=0xffffffffffffffff`；203 个设备节点、3 处权限/属主覆盖。
- `E144 v1.2` `0x0106` 内 gzipped cpio initrd 偏移：`0x1ED1FE0`；提取文件：
  - `lib/firmware/bcm943455wlsagb_Type1MW_Common_MP_olympus.txt`
  - `lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd`

### 4.2 `usr/bin/blebridge` 补丁

| 偏移 | Before | After | 补丁后 SHA-256 |
|---:|---|---|---|
| `0xa870` | `090053e3`（`cmp r3, #9`） | `310053e3`（`cmp r3, #49`） | `f8ca1a877de06612c8352478ca45d80958f83b4e44a72ca5342834a96714a696` |

### 4.3 无线固件文件与符号链接

| 路径 | 类型 / 权限 | 大小 / 目标 | SHA-256 |
|---|---|---|---|
| `/lib/firmware/cypress/cyfmac43455-sdio.bin` | 文件 `0644` | `609,309` B | `d608f866582519c0a28d86db43040f4f1b98dd1d153e72e9752586546b4a36c3` |
| `/lib/firmware/cypress/cyfmac43455-sdio.clm_blob` | 文件 `0644` | `4,733` B | `c45b8bca36686d00e816bb8983fe6b4c054952dfcca117ba3adb6056a7d8b577` |
| `/lib/firmware/cypress/cyfmac43455-sdio.txt` | 文件 `0644` | `2,560` B | `c3a6aa0f1df27f43b4eaedf7fbccf1842c08d235771f81f1cfdfca2fac3ebe5b` |
| `/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd` | 文件 `0644` | `60,997` B | `ba1c2e419bf5a75ce6884cd0275fdc7025648bb7f33e139ea1655d3396b2aab7` |
| `/lib/firmware/cypress/cyfmac43439-sdio.txt` | 符号链接 | `cyfmac43455-sdio.txt` | — |
| `/lib/firmware/CYW4343A2_001.003.016.0068.0000_Generic_UART_37_4MHz_wlbga_BU_OMDS_Type1YN_dl_signed.hcd` | 符号链接 | `BCM4345C0_003.001.025.0144.0266.hcd` | — |

### 4.4 `/etc/init.d/wifi` 与 `/etc/init.d/S99oly`

- 默认纯净模式：
  - `/etc/init.d/S99oly`：保持原样。
  - `/etc/init.d/wifi`：仅 2 处修改：
    1. `HCD_FILE="/lib/firmware/BCM4345C0_003.001.025.0144.0266.hcd"`；
    2. `wifi_func()` 中 `\tmodprobe mn-sdmmc\n` → `#\tmodprobe mn-sdmmc\n`。
- `--diag` 模式（可选）：
  - `S99oly` 追加写入 `C:/ARMS99.TXT`（`uname -a`、`lsmod`、固件目录、`dmesg`）。
  - `wifi` 将 `blebridge` 重定向至 `/tmp/ble.log`，并在 `+8s` 写入 `C:/ARMBOOT.TXT`（`ps`、`ifconfig -a`、`hostapd_cli status`、`/etc/hostapd.conf`、`hostapd` 运行状态、`wl_test*` 与 `/tmp/wl_test.log`、`wl status/chan_info/bss`、NVRAM 末尾、`/proc/net/wireless`、`dmesg` 末尾、`/tmp/ble.log`、`syslog`）。

### 4.5 `usr/bin/wl_test` 与 `usr/bin/isc_olnet`（保持原厂未修改）

`--enhanced` 已不再修改 `0x0106` SquashFS；离线校验器强制确认：

- 不存在 `/usr/bin/wl_test.orig`；
- `/usr/bin/wl_test` 为原厂 ELF（SHA-256 `0536ab417a91bb600aa92f0b1852e16ad8ce7b7139fe473c3e4b320f76d0b19b`）；
- `/usr/bin/isc_olnet` 偏移 `0x0f860` 保持 `ccode=%s\r\n\0\0`，偏移 `0x0f86c` 保持 `regrev=%d\r\n\0`。

---

## 5. 平台扩展规格（OMX）

### 5.1 `WIFI5G.OMX`

源码位于 [extensions/wifi5g/](../extensions/wifi5g/)，通过 OMKit `tools/mkmod.py --ext` 编译为第三方平台扩展：

- **平台标签 / API 级别**：`om5m2 fw1100`，extension API level `1`（`OMX_THIRD_PARTY` 标志置位）
- **文件大小 / SHA-256（v1.0 release）**：`1,696` B / `4f37bc1da6351a38d298f85fb3f732cf4cfc12a99fb0762acce12437437abc12`
- **声明资源（`res/claims.txt`）**：
  - `word 0x615352c4 0x00005a58` — 国家码字面量 `"XZ\0\0"`（由 `0x6142b6d4` 拷贝至 `0xa277bae5`）
  - `jump 0x6142b606 fc 8f 94 bb 77 a2` — AP 信道写入 `movhu d3, (0xa277bb94)`，返回地址 `0x6142b60c`（`hookcheck.py rc=0`，6 B 未跨 16 B cache line）
  - `memory 8192`
- **运行时行为**：
  - `wifi5g_select_ch(d3)` 在 `channel != 0` 且处于 AP 模式（`*(u32 *)0xa277bac8` 为 `2` 或 `5`，或原值 `d3 == 0`）时返回配置信道；
  - `channel >= 35` 时原厂 `0x6142a87c` 自动将频段标志 `*(u8 *)0xa277bb99` 置 `1`；`channel != 0` 时原厂 `isc_olnet` 跳过 `/usr/bin/wl_test ch_sel` 并原生生成 802.11ac VHT80（`seg0=42`）`hostapd.conf`。
- **`OMKIT.INI` 配置键**：
  - `[extensions]` `WIFI5G = on`
  - `[WIFI5G]` `ccode = JP`（2 位 ASCII 字母，默认 `JP`）
  - `[WIFI5G]` `channel = 36`（支持 `0` / `1..13` / `36` / `40` / `44` / `48`，默认 `36`）

### 5.2 `SHUTTER.OMX`

源码位于 [extensions/shutter/](../extensions/shutter/)，通过 OMKit `tools/mkmod.py --ext` 编译为第三方平台扩展：

- **平台标签 / API 级别**：`om5m2 fw1100`，extension API level `1`（`OMX_THIRD_PARTY` 标志置位）
- **文件大小 / SHA-256（v1.0 release）**：`2,340` B / `c38b42b243f7da5422ba753ee6d42e3129895868fda5cf54740023405c2b1d21`
- **声明资源（`res/claims.txt`，共 7 处）**：
  - `word 0x6050fc0c 0x6050c22a` / `word 0x6050fc14 0x0002000c` — `id=428`（机械连拍速度）值数组指针与 `elem_size=2, byte_len`（原厂 `[10..60]` 12 B → 最高 `[10..100]` 20 B）
  - `word 0x60515508 0x6050d9fc` / `word 0x60515510 0x0002001e` — `id=1191`（ProCap L 预拍张数）值数组指针与 `elem_size=2, byte_len`（原厂 `[0..14]` 30 B → 最高 `[0..32]` 66 B）
  - `word 0x6051551c 0x6050da1a` / `word 0x60515524 0x0002001e` — `id=1192`（ProCap H 预拍张数）值数组指针与 `elem_size=2, byte_len`（原厂 `[0..14]` 30 B → 最高 `[0..32]` 66 B）
  - `jump 0x60d07227 08 fa 25 d8 02 f0 f1` — ProCap L 镜头白名单检查 `clr d2; mov (728,a1),a1; calls (a1)`，返回 `0x60d0722e` 并置 `d0 = 1`（`hookcheck.py rc=0`，7 B 位于单一 16 B icache line `0x60d07220..0x60d0722f`）
  - `memory 8192`
- **运行时行为**：
  - `0x602c4b04..0x602c4b22` 在 `target_fps >= 90` 或 `0`（最大值 `100`，来自 `0x602c6201`）时自动将 `burst_mode` 从 `1`（Seq L）升至 `2`（Seq H）；
  - `hook_commit()` 后若启用 `procap_all_lens`，尾调用 `0x60d07213` 立即刷新 `id=1432`（`MODE_ZERO_TIME_LAG_ENABLED_LENS`）；
  - `zero_time_buffering_queue`（`0x620d0d80`）分配 `33` 槽，`0x602b894f` 每帧经 `0x602bc5e0()` 动态按可用 DRAM 图像缓存钳位。
- **`OMKIT.INI` 配置键**：
  - `[extensions]` `SHUTTER = on`
  - `[SHUTTER]` `mech_fps = 10`（`6..10`，越界自动钳位）
  - `[SHUTTER]` `procap_all_lens = 1`（`0` | `1`）
  - `[SHUTTER]` `procap_pre = 32`（`14..32`，越界自动钳位）

---

## 6. 保护区清单（`E144_GUARDS`）

| 保护区 | 起始地址 | 结束地址 |
|---|---:|---:|
| `BL+F1+F2+NVRAM` | `0x40000000` | `0x40780000` |
| `LowGuard` | `0x41f40000` | `0x42140000` |
| `SOUND` | `0x463c0000` | `0x469e0000` |
| `HighArea` | `0x469e0000` | `0x50000000` |
