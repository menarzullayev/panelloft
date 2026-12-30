/** A V12 made of pulses: twelve per two turns of the crank, looped at the engine's speed. */
const BASE = 3000; // rpm at which the loops play at normal speed

function loop(ctx: AudioContext, cylinders: number, cycles: number, seed: number): AudioBufferSourceNode {
  const cycle = (120 / BASE) * ctx.sampleRate;
  const n = Math.round(cycle * cycles);
  const buffer = ctx.createBuffer(1, n, ctx.sampleRate);
  const a = buffer.getChannelData(0);
  let r = seed;
  const random = () => ((r = (r * 16807) % 2147483647) / 2147483647) * 2 - 1;
  const strength = Array.from({ length: cylinders }, () => 1 + 0.16 * random());
  for (let c = 0; c < cycles * cylinders; c++) {
    const at = Math.round(((c + 0.02 * random()) * cycle) / cylinders);
    const k = strength[c % cylinders] * (1 + 0.1 * random());
    const long = cycle / 3;
    for (let i = 0; i < long; i++) {
      const t = i / ctx.sampleRate;
      const puff = Math.exp(-t * 420) * Math.sin(2 * Math.PI * 190 * t);
      const ring = 0.45 * Math.exp(-t * 260) * Math.sin(2 * Math.PI * 610 * t);
      const hiss = 0.1 * Math.exp(-t * 700) * random();
      a[(((at + i) % n) + n) % n] += k * (puff + ring + hiss);
    }
  }
  const top = a.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
  for (let i = 0; i < n; i++) a[i] /= top;
  const o = ctx.createBufferSource();
  o.buffer = buffer;
  o.loop = true;
  return o;
}

export class Engine {
  on = false;
  private ctx?: AudioContext;
  private banks: AudioBufferSourceNode[] = [];
  private tone?: BiquadFilterNode;
  private out?: GainNode;
  private air?: GainNode;
  private volume = 0.6;

  start(): void {
    this.on = true;
    if (!this.ctx) this.make();
    void this.ctx!.resume();
  }

  stop(): void {
    this.on = false;
    this.out?.gain.setTargetAtTime(0, this.ctx!.currentTime, 0.12);
  }

  loud(v: number): void {
    this.volume = v;
  }

  private make(): void {
    const c = (this.ctx = new AudioContext());
    const bite = c.createWaveShaper();
    bite.curve = Float32Array.from({ length: 513 }, (_, i) => Math.tanh((i / 256 - 1) * 2.6));
    this.tone = new BiquadFilterNode(c, { type: "lowpass", frequency: 800, Q: 0.8 });
    const pipe = new BiquadFilterNode(c, { type: "peaking", frequency: 420, Q: 1.1, gain: 7 });
    const howl = new BiquadFilterNode(c, { type: "peaking", frequency: 1500, Q: 1.4, gain: 5 });
    const floor = new BiquadFilterNode(c, { type: "highpass", frequency: 45 });
    this.out = new GainNode(c, { gain: 0 });
    // All twelve cylinders, and one bank of six for the growl underneath.
    this.banks = [loop(c, 12, 9, 7), loop(c, 6, 7, 91)];
    [0.8, 0.5].forEach((g, i) => this.banks[i].connect(new GainNode(c, { gain: g })).connect(bite));
    bite.connect(pipe).connect(howl).connect(this.tone).connect(floor).connect(this.out);

    const noise = c.createBuffer(1, c.sampleRate * 2, c.sampleRate);
    noise.getChannelData(0).forEach((_, i, a) => (a[i] = Math.random() * 2 - 1));
    const intake = new AudioBufferSourceNode(c, { buffer: noise, loop: true });
    this.air = new GainNode(c, { gain: 0 });
    intake.connect(new BiquadFilterNode(c, { type: "bandpass", frequency: 900, Q: 0.7 }))
      .connect(this.air).connect(this.out);
    this.out.connect(new DynamicsCompressorNode(c, { threshold: -14, ratio: 6 })).connect(new GainNode(c, { gain: 0.7 }))
      .connect(c.destination);
    [...this.banks, intake].forEach((o) => o.start());
  }

  /** rpm, and how far the pedal is down from 0 to 1. */
  set(rpm: number, gas: number): void {
    if (!this.ctx || !this.on) return;
    const t = this.ctx.currentTime;
    const share = Math.min(1, rpm / 9000);
    this.banks[0].playbackRate.setTargetAtTime(rpm / BASE, t, 0.02);
    this.banks[1].playbackRate.setTargetAtTime((rpm / BASE) * 1.003, t, 0.02);
    this.tone!.frequency.setTargetAtTime(500 + 2600 * share + 4200 * gas * share, t, 0.05);
    this.air!.gain.setTargetAtTime(0.02 + 0.22 * gas * share, t, 0.08);
    this.out!.gain.setTargetAtTime(this.volume * (0.3 + 0.35 * share + 0.35 * gas), t, 0.05);
  }
}
