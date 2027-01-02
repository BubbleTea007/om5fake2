#!/usr/bin/env node
// Portable om-emu end-to-end verification for OM-5fake2 builds.
// Verifies all 39 MN10300 main patches from build_manifest.json:
//   - Boot, ListMenu, back, SCP, S1 half-press, clean power:off, zero CPU faults
//   - Accelerometer WHO_AM_I=0x6a probed==1, CTRL1_XL=0x10, ACC_MAIN in TTS_WAI (0x4)
//   - Real E144 SOUND.BIN reads hit 0x463c0000, zero reads at old 0x46620000
//   - All 0x0102 reads < 0x46360000
//   - PER_IOEXP ROHM BU18508 (0x0E) I2C initialization & register sequence
//
// Usage:
//   node scripts/verify_emu.mjs \
//     --om-emu /path/to/om-emu \
//     --fw-dir /path/to/stock_bins_dir \
//     --manifest ./build/build_manifest.json \
//     --sound /path/to/SOUND.BIN \
//     [--out-dir ./build/emu_verify_out]
import fs from 'node:fs';
import path from 'node:path';

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const key = a.slice(2);
      const val = argv[i + 1];
      if (!val || val.startsWith('--')) {
        throw new Error(`Missing value for --${key}`);
      }
      out[key] = val;
      i++;
    }
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
const omEmuDir = path.resolve(args['om-emu'] || process.env.OM_EMU_DIR || '');
const fwDir = path.resolve(args['fw-dir'] || process.env.OM_FW_DIR || '');
const manifestPath = path.resolve(args.manifest || './build/build_manifest.json');
const soundPath = args.sound ? path.resolve(args.sound) : (process.env.OM_SOUND_BIN ? path.resolve(process.env.OM_SOUND_BIN) : '');
const outDir = path.resolve(args['out-dir'] || './build/emu_verify_out');
const logPath = path.join(outDir, 'emu_verify.log');

if (!args['om-emu'] && !process.env.OM_EMU_DIR) {
  console.error('ERROR: Specify --om-emu /path/to/om-emu (or OM_EMU_DIR env var)');
  process.exit(1);
}
if (!args['fw-dir'] && !process.env.OM_FW_DIR) {
  console.error('ERROR: Specify --fw-dir /path/to/stock_bins_dir (or OM_FW_DIR env var)');
  process.exit(1);
}
if (!soundPath || !fs.existsSync(soundPath)) {
  console.error('ERROR: Specify --sound /path/to/E144_SOUND.BIN (0x620000 bytes)');
  process.exit(1);
}
if (!fs.existsSync(manifestPath)) {
  console.error(`ERROR: Manifest not found: ${manifestPath}`);
  process.exit(1);
}

process.env.OM_EMU_MODEL = 'E148';
process.env.OM_FW_DIR = fwDir;

fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });

const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
const patchFile = path.join(outDir, 'om5fake2_patch.json');
fs.writeFileSync(
  patchFile,
  JSON.stringify({
    patches: manifest.main_patches.map((p) => ({
      decoded_body_offset: p.offset,
      before: p.before,
      after: p.after,
      label: `${p.name} @ ${p.va}`,
    })),
  }, null, 2)
);

const realSound = new Uint8Array(fs.readFileSync(soundPath));
if (realSound.length !== 0x620000) {
  throw new Error(`Unexpected SOUND.BIN size: 0x${realSound.length.toString(16)} (expected 0x620000)`);
}

const lines = [];
const log = (s) => { console.log(s); lines.push(s); };
const results = [];
const check = (label, cond, detail = '') => {
  results.push({ label, pass: !!cond, detail });
  log(`  [${cond ? 'PASS' : 'FAIL'}] ${label}${detail ? ` (${detail})` : ''}`);
};

const { MODELS } = await import(`${omEmuDir}/emu/src/fw/models.mjs`);
const origSound = { ...MODELS.E148.res_nand.sound };
const origSioDevices = MODELS.E148.sio_devices.map((d) => ({ ...d }));

// In-memory model overrides only (never modifies om-emu/emu/src/)
MODELS.E148.res_nand.sound = {
  load: 0x463c0000,
  guard: [0x463c0000, 0x469e0000],
  end: 0x469e0000,
};
MODELS.E148.sio_devices = MODELS.E148.sio_devices.map((d) =>
  d.channel === 12 ? { ...d, device: 'port-expander-wide' } : d
);

const accMod = await import(`${omEmuDir}/emu/src/lab/acc.mjs`);
const resMod = await import(`${omEmuDir}/emu/src/lab/resnand.mjs`);
const portexpMod = await import(`${omEmuDir}/emu/src/lab/portexp.mjs`);
const { openSession } = await import(`${omEmuDir}/emu/host/session.mjs`);

const origBringUp = accMod.Accelerometer.prototype.bring_up;
const origProbeProblem = accMod.Accelerometer.prototype.probe_problem;
const origResBringUp = resMod.ResNand.prototype.bring_up;
const origResNand = resMod.ResNand.prototype._nand;
const origWideRead = portexpMod.WidePortExpander.prototype.read;
const origWideWrite = portexpMod.WidePortExpander.prototype.write;

let capturedRegLog = null;
let capturedProbed = null;
let capturedMainState = null;
let soundReads463c = 0;
let soundReads4662 = 0;
let max0102ReadEnd = 0;
let sound0Desc = null;
const ioexpLog = [];

portexpMod.WidePortExpander.prototype.read = function (addr, n) {
  if (this.ptr === 0x12 && !this.regs.has(0x12)) this.regs.set(0x12, 0x00); // BU18508 POR WRSEL=0x00
  const r = origWideRead.call(this, addr, n);
  ioexpLog.push(['R', `0x${addr.toString(16)}`, `0x${this.log.at(-1)[1].toString(16)}`, `0x${r[0].toString(16)}`]);
  return r;
};
portexpMod.WidePortExpander.prototype.write = function (addr, data) {
  const prevLen = this.log.length;
  origWideWrite.call(this, addr, data);
  if (this.log.length > prevLen) {
    const [, reg, val] = this.log.at(-1);
    ioexpLog.push(['W', `0x${addr.toString(16)}`, `0x${reg.toString(16)}`, `0x${val.toString(16)}`]);
  }
};

accMod.Accelerometer.prototype.bring_up = function (...args) {
  this.regs.set(this.f.who_am_i[0], 0x6a);
  return origBringUp.apply(this, args);
};
accMod.Accelerometer.prototype.probe_problem = function (...args) {
  capturedRegLog = JSON.parse(JSON.stringify(this.reg_log));
  const ok = this.lab.sim.read(this.f.probed, 2);
  capturedProbed = ok[0] | (ok[1] << 8);
  capturedMainState = this.lab.nk.state(this.main_tid);
  const want = [['open', 10, 107], ['read', 15, 0x6a], ['write', 16, 0x10], ['write', 13, 1], ['close', 10]];
  if (JSON.stringify(capturedRegLog) !== JSON.stringify(want)) {
    return `E144 acc reg_log mismatch: ${JSON.stringify(capturedRegLog)}`;
  }
  if (capturedProbed !== 1) return `E144 acc probed=${capturedProbed}`;
  return null;
};
resMod.ResNand.prototype.bring_up = function (...args) {
  this.image = realSound;
  this.window = new Uint8Array(realSound);
  const r = origResBringUp.apply(this, args);
  sound0Desc = this.sound0;
  return r;
};
resMod.ResNand.prototype._nand = function (h, r, prev) {
  const flash = r.a1 >>> 0;
  const n = r.d0 >>> 0;
  const op = r.d1 >>> 0;
  if (flash >= 0x463c0000 && flash < 0x469e0000) soundReads463c++;
  if (flash >= 0x46620000 && flash < 0x46c40000) soundReads4662++;
  if (flash >= 0x45c20000 && flash < 0x46620000 && op === this.f.read) {
    if (flash + n > max0102ReadEnd) max0102ReadEnd = flash + n;
  }
  return origResNand.call(this, h, r, prev);
};

let s = null;
let summary = null;
try {
  log('=== OM-5fake2 (E148 -> E144) E2E Emulator Verification ===');
  log(`Patches applied: ${manifest.main_patches.length} (from ${path.basename(manifestPath)})`);
  log(`Real E144 SOUND.BIN injected at 0x463c0000..0x469e0000 (${realSound.length} B)`);
  log('E144 acc WHO_AM_I injected: 0x6a (106)');

  s = await openSession({
    model: 'E148',
    patch: [patchFile],
    sleep: 'on',
    nvram: 'off',
    cpuFaults: 'strict',
    settle: 800,
    out: outDir,
    say: () => {},
  });

  const boot = s.step('wait:500');
  check('Boot running', boot.ok && boot.phase === 'running', `gui=${boot.gui}`);

  const sim = s.player?.session?.lab?.sim;
  const pin103Cfg = sim ? (sim.u32(0x60027da4) >>> 0) : null;
  const pin104Cfg = sim ? (sim.u32(0x60027dac) >>> 0) : null;
  check(
    'FL-LM3 boot GPIO table (pin 103/104 = 0x1100)',
    pin103Cfg === 0x00001100 && pin104Cfg === 0x00001100,
    `pin103=0x${(pin103Cfg ?? 0).toString(16)} pin104=0x${(pin104Cfg ?? 0).toString(16)}`
  );

  s.step('menu');
  const menuWait = s.step('wait:400');
  check('ListMenu opened', menuWait.ok && /MENU/i.test(menuWait.gui ?? ''), `gui=${menuWait.gui}`);
  s.step('right');
  s.step('down');
  s.step('wait:300');
  const menuBack = s.step('menu');
  s.step('wait:400');
  check('Returned from ListMenu', menuBack.ok, `gui=${menuBack.gui}`);

  s.step('ok');
  const scpWait = s.step('wait:400');
  log(`  SCP state: gui=${scpWait.gui}`);
  s.step('right');
  s.step('wait:200');
  s.step('ok');
  s.step('wait:300');

  const s1 = s.step('s1');
  const s1Wait = s.step('wait:400');
  check('S1 half-press responsive', s1.ok && s1Wait.ok, `gui=${s1Wait.gui}`);

  const off = s.step('power:off');
  check('Clean power:off', off.ok && (off.phase === 'off' || off.phase === 'poweroff' || off.phase === 'stopped' || !off.running), `phase=${off.phase} ok=${off.ok}`);
} catch (e) {
  log(`  [ERROR] ${e?.stack || String(e)}`);
  results.push({ label: 'No uncaught exception', pass: false, detail: String(e) });
} finally {
  try { summary = s?.close?.() ?? null; } catch (e) { log(`  close err: ${e}`); }
  accMod.Accelerometer.prototype.bring_up = origBringUp;
  accMod.Accelerometer.prototype.probe_problem = origProbeProblem;
  resMod.ResNand.prototype.bring_up = origResBringUp;
  resMod.ResNand.prototype._nand = origResNand;
  portexpMod.WidePortExpander.prototype.read = origWideRead;
  portexpMod.WidePortExpander.prototype.write = origWideWrite;
  MODELS.E148.res_nand.sound = origSound;
  MODELS.E148.sio_devices = origSioDevices;
}

check('summary.ok', summary?.ok === true, `ok=${summary?.ok}`);
const faults = summary?.cpu_faults;
const noFaults = !faults || (Array.isArray(faults) ? faults.length === 0 : Object.keys(faults).length === 0);
check('Zero CPU faults', noFaults, `cpu_faults=${JSON.stringify(faults ?? null)}`);
check('ACC probed == 1 (0x6a, reg 0x10=0x10)', capturedProbed === 1, `probed=${capturedProbed} reg_log=${JSON.stringify(capturedRegLog)}`);
check('ACC_MAIN in TTS_WAI (0x4)', capturedMainState === 4, `state=0x${(capturedMainState ?? -1).toString(16)}`);
check('res_loader read real E144 SOUND.BIN at 0x463c0000', soundReads463c > 0, `soundReads463c=${soundReads463c} sound0=${JSON.stringify(sound0Desc?.map((x) => '0x' + x.toString(16)))}`);
check('Zero reads at old E148 sound addr 0x46620000', soundReads4662 === 0, `soundReads4662=${soundReads4662}`);
check('All 0x0102 reads < 0x46360000', max0102ReadEnd < 0x46360000, `max0102ReadEnd=0x${max0102ReadEnd.toString(16)}`);
log(`  IOEXP log (${ioexpLog.length} ops): ${JSON.stringify(ioexpLog)}`);
const lastIoexp = ioexpLog.at(-1);
check(
  'IOEXP power:off writes INTEN(0x08)=0x02 (USB only, matches E144)',
  JSON.stringify(lastIoexp) === JSON.stringify(['W', '0xe', '0x8', '0x2']),
  `last=${JSON.stringify(lastIoexp ?? null)}`
);

const passed = results.filter((r) => r.pass).length;
log(`\nResult: ${passed}/${results.length} PASS`);
fs.writeFileSync(logPath, lines.join('\n') + '\n');
process.exit(passed === results.length ? 0 : 1);
