# 补丁参考：精确细节与参数

**中文** | [English](PATCH_REFERENCE.en.md)

本文记录每一项改动的**精确地址、偏移、补丁字节、容器/SquashFS 参数与 SHA-256**，对应官方 **`OLY_E_148_1100_0000_0000.BIN`**（SHA-256 `9de5d77e1d290fa2ed4ebc7d75cee0ed490befbc89566722467d1d421d66d637`）解扰后的载荷。  
改动动机与原因见 [TECHNICAL_SUMMARY.md](TECHNICAL_SUMMARY.md)。

---

## 1. Flash 分区布局与容器头

| 分区 flags | `E148 v1.1` 装载区间（长度） | `E144 v1.2` 装载区间（长度） | `om5fake2` 输出 |
|---|---|---|---|
| `0x0100` | `0x40780000..0x41f40000` (`0x17bffc0`) | `0x40780000..0x41f40000` (`0x17bffc0`) | `E148` + 39 处 MN10300 补丁（`ver=0x1100` 固定；`--enhanced` 含 §2.6） |
| `0x0101` | `0x42140000..0x42d40000` (`0xbfffc0`) | `0x42140000..0x42ea0000` (`0xd5ffc0`) | 原样保留 `E148` |
| `0x0106` | `0x42d40000..0x455e0000` (`0x289ffc0`) | `0x42ea0000..0x45a40000` (`0x2b9ffc0`) | `E148` + 重打包 `part[9]` SquashFS（纯净，不含 5 GHz 补丁） |
| `0x0102` | `0x45c20000..0x46620000` (`0x9fffc0`) | `0x45cc0000..0x463c0000` (`0x6fffc0`) | `E148` 裁剪空零至 `0x45c20000..0x46360000` (`0x73ffc0`) |
| `0x010e` | `load=0x00000000` (`0x3ffc0`) | `load=0x00000000` (`0x3ffc0`) | **始终省略** |

- 结束地址按 `load + len + 64`（含 32 B 头 + 32 B 尾）计算。
- 默认容器参数：`model=0x1440`（`--model 1480` 用于 `OL_SALES/`）、`--file-ver 9999`、`0x0100 ver=0x1100`。

---

## 2. `0x0100` MN10300 主固件补丁（共 39 处）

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

### 2.5 FL-LM3 热靴供电 GPIO（2 处）

锚点：`E148` 211 引脚启动 GPIO 初始化表 `0x60027a6c`（每项 8 字节：`+0` 控制寄存器值、`+4` 保留/数据初值）。

| 名称 | VA | 偏移 | Before | After | 说明 |
|---|---:|---:|---|---|---|
| `fllm3_gio_pwcntexfl` | `0x60027da4` | `0x6d84` | `00010000` | `00110000` | pin 103 `PER_GIO_PWCNTEXFL`（`0x9b8010b0`）启动配置：开启输出使能（bit 12） |
| `fllm3_gio_exflch` | `0x60027dac` | `0x6d8c` | `00010000` | `00110000` | pin 104 `PER_GIO_EXFLCH`（`0x9b8010d0`）启动配置：开启输出使能（bit 12） |

### 2.6 可选 `--enhanced`：OMKit 加载器补丁（4 处，363 B）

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

### 5.1 `SUPEROM5.OMX`

源码位于 [extensions/superom5/](../extensions/superom5/)，整合原 Wi-Fi 5 GHz、快门/ProCap 与闪光/景深合成三组纯 RAM 扩展，通过 OMKit `tools/mkmod.py --ext` 编译为单个第三方平台扩展：

- **平台标签 / API 级别**：`om5m2 fw1100`，extension API level `1`（`OMX_THIRD_PARTY` 置位）
- **产物大小 / SHA-256（v1.0 release）**：`6,292` B（`image 5,400`、`bss 1,176`、`res 452`、`relocs 81`、`firmware calls 5`）/ `4353507e27a877ac4b906d8a53da12939c9f3c023be92cd506d9cffbd6f92cbb`
- **声明资源（`res/claims.txt`，共 27 处：24 `word` + 3 `jump`；`memory 16384`）**：
  - **Wi-Fi 5 GHz / VHT80（2 处，`feat_wifi.c` / `feat_wifi.s`）**
    - `word 0x615352c4 0x00005a58` — 国家码字面量 `"XZ\0\0"`（由 `0x6142b6d4` 拷贝至 `0xa277bae5`）
    - `jump 0x6142b606 fc 8f 94 bb 77 a2` — AP 信道写入 `movhu d3, (0xa277bb94)`，返回 `0x6142b60c`（`hookcheck.py rc=0`，6 B 未跨 16 B cache line）；`superom5_wifi_select_ch(d3)` 在 AP 模式（`*(u32 *)0xa277bac8` 为 `2`/`5` 或原值 `0`）下返回 `wifi_channel`
  - **机械快门与 ProCap（7 处，`feat_shutter.c` / `feat_shutter.s`）**
    - `word 0x6050fc0c 0x6050c22a` / `word 0x6050fc14 0x0002000c` — `id=428`（机械连拍速度）指针与长度（原厂 `[10..60]` 12 B → 最高 `[10..100]` 20 B）
    - `word 0x60515508 0x6050d9fc` / `word 0x60515510 0x0002001e` — `id=1191`（ProCap L 预拍）指针与长度（原厂 `[0..14]` 30 B → 最高 `[0..32]` 66 B）
    - `word 0x6051551c 0x6050da1a` / `word 0x60515524 0x0002001e` — `id=1192`（ProCap H 预拍）指针与长度（原厂 `[0..14]` 30 B → 最高 `[0..32]` 66 B）
    - `jump 0x60d07227 08 fa 25 d8 02 f0 f1` — ProCap L 镜头白名单，返回 `0x60d0722e` 并置 `d0 = 1`（`hookcheck.py rc=0`，7 B 位于 `0x60d07220..0x60d0722f`）；commit 后尾调用 `0x60d07213` 刷新 `id=1432`
  - **闪光灯与景深合成（18 处，`feat_flash.c` / `feat_flash.s`）**
    - `word 0x601837e8 0x08002e0b` → `0x08552e0b` — `stb_get_max_xsync_tv` 机械上限 `2048`（`1/250`）→ `2133`（`1/320`）；RC 模式 `0x601837c2` 保持 `1/250`
    - `word 0x6050f680 0x6050c07a` / `word 0x6050f688 0x0002000e` → `0x00020010` — `id=114`（`MODE_STB_SYNC`）7 项 → 8 项
    - `word 0x6118a364 0x00070072` → `0x00080072` / `word 0x6118a368 0x61188168` — UI 标签表 1（前置 `{2133, 0x00f70001, 0x61187c84}` `"1/320"`）
    - `word 0x611e95dc 0x00070072` → `0x00080072` / `word 0x611e95e0 0x611e759c` — UI 标签表 2（前置 `{2133, 0x00f70001, 0x611e70b8}` `"1/320"`）
    - `word 0x6019283c 0x030024fd` → `0x050024fb` — STBD 测光限幅 `-768..+768` → `-1280..+1280`（`±5.0 EV`）
    - `word 0x6050ea8c 0x6050b5d6` / `word 0x6050ea94 0x00020026` → `0x0002003e` — `id=17` 1/3 EV（19 → 31 项）
    - `word 0x6050eaa0 0x6050b5fc` / `word 0x6050eaa8 0x0002001a` → `0x0002002a` — `id=17` 1/2 EV（13 → 21 项）
    - `word 0x6050eab4 0x6050b616` / `word 0x6050eabc 0x0002000e` → `0x00020016` — `id=17` 1 EV（7 → 11 项）
    - `word 0x611c525c 0x00190011` → `0x00290011` / `word 0x611c5260 0x611c4974` / `word 0x611c5264 0x611c4aa0` — `id=17` UI 引导表（25 → 41 项，符号扩展 `i32` 值，`str_va = 0x611c2084`）
    - `jump 0x60d07183 fa 25 14 03 f0 f1` — 景深合成镜头白名单 `mov (788,a1),a1; calls (a1)`（6 B 位于 `0x60d07180..0x60d0718f`；`hookcheck.py rc=3` 仅提示位移间接调用，人工核对与 `om-emu` 实测安全）；当 `*(u8*)0xa26d98be == 1` 时清零 `d0` 并返回 `0x60d07189`；commit 后尾调用 `0x60d0716d` 刷新 `id=1355`
  - **可选 FL-LM3 兼容（0 处 claim，`feat_flash.c`，默认关闭）**
    - 开启 `flash_fllm3_power = on` 时，对 `PER_GIO_PWCNTEXFL`（`pin 103`：`0x9b8010ac`/`0x9b8010b0`）与 `PER_GIO_EXFLCH`（`pin 104`：`0x9b8010cc`/`0x9b8010d0`）按保留位掩码 `0x11070000` 检查目标值 `want = (old & 0x11070000) | 0x00001100`：若已一致则不做任何写入并直接跳过；仅对不一致的引脚先清零数据寄存器（若原非输出态）再写入 `want`
- **`OMKIT.INI` 配置键**（`[extensions]` `SUPEROM5 = on`，`[SUPEROM5]` 段；布尔键使用 `cfg_bool`，支持 `on`/`off`/`yes`/`no`/`true`/`false`/`1`/`0`）：

  | 键 | 合法值 | 默认 | 说明 |
  |---|---|---|---|
  | `wifi_5ghz` | `on` \| `off` | `on` | Wi-Fi 5 GHz 总开关（`off` 保持原厂） |
  | `wifi_country` | 2 位 ASCII 字母 | `JP` | 国家码 |
  | `wifi_channel` | `0` / `1..13` / `36` / `40` / `44` / `48` | `36` | AP 信道（`0` 为原厂自动） |
  | `shutter_mech_fps` | `6..10` | `10` | 机械连拍上限（越界钳位） |
  | `procap_all_lenses` | `on` \| `off` | `on` | ProCap L 全镜头 |
  | `procap_pre_frames` | `14..32` | `32` | ProCap L/H 预拍张数（越界钳位） |
  | `flash_xsync_320` | `on` \| `off` | `on` | 1/320 s 机械 X-Sync |
  | `flash_comp_5ev` | `on` \| `off` | `on` | ±5.0 EV 闪光曝光补偿 |
  | `flash_fllm3_power` | `on` \| `off` | `off` | 旧底包 FL-LM3 热靴供电 GPIO 恢复（新版底包无需开启） |
  | `focus_stack_all_lenses` | `on` \| `off` | `on` | 景深合成全镜头（8 张） |

---

## 6. 保护区清单（`E144_GUARDS`）

| 保护区 | 起始地址 | 结束地址 |
|---|---:|---:|
| `BL+F1+F2+NVRAM` | `0x40000000` | `0x40780000` |
| `LowGuard` | `0x41f40000` | `0x42140000` |
| `SOUND` | `0x463c0000` | `0x469e0000` |
| `HighArea` | `0x469e0000` | `0x50000000` |
