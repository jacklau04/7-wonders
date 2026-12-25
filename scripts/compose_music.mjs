// Composes the background music. Run "node scripts/compose_music.mjs" (needs ffmpeg) after a
// change to write public/sounds/<name>.mp3, the music of the open-source copy, or "node scripts/compose_music.mjs oasis" for one.
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const RATE = 44100;

// Notes are "degree:beats" in the scale of the piece and bars are split by "|".
// Degree 0 is the root, 7 the octave above and r a rest.
const pieces = {
  lobby: {
    bpm: 69,
    root: 62,
    scale: [0, 2, 3, 5, 7, 9, 10],
    form: ["A lyre", "B ney", "A both"],
    A: [
      [0, 6, 4, 0, 2, 6, 3, 0],
      "7:1.5 6:.5 4:2 | 6:1 5:.5 4:.5 3:2 | 4:1.5 3:.5 1:1 2:1 | 0:3 r:1 | 2:1 4:1 6:1.5 7:.5 | 8:1.5 7:.5 6:2 | 5:1 6:.5 5:.5 3:1 5:1 | 4:3 r:1",
    ],
    B: [
      [2, 3, 0, 4, 2, 6, 4, 0],
      "9:3 8:1 | 7:2 5:2 | 7:1 8:1 9:2 | 8:3 r:1 | 9:1.5 10:.5 11:1 9:1 | 8:2 6:2 | 8:1 7:1 6:.5 5:.5 4:1 | 7:4",
    ],
    drums: "",
  },
  age1: {
    bpm: 88,
    root: 62,
    scale: [0, 2, 4, 5, 7, 9, 10],
    form: ["A lyre", "B ney", "A both", "B lyre", "A ney"],
    A: [
      [0, 6, 3, 0, 0, 6, 4, 0],
      "4:.5 5:.5 4:.5 2:.5 4:2 | 3:.5 4:.5 3:.5 1:.5 3:2 | 5:.5 6:.5 5:.5 3:.5 5:1 7:1 | 4:3 r:1 | 7:.5 8:.5 7:.5 5:.5 4:1 2:1 | 3:1 4:.5 3:.5 1:2 | 4:1 3:.5 2:.5 1:1 -1:1 | 0:3 r:1",
    ],
    B: [
      [3, 0, 3, 4, 3, 0, 6, 0],
      "7:2 8:1 9:1 | 9:1.5 8:.5 7:2 | 5:1 7:1 8:1 7:1 | 8:3 r:1 | 10:1.5 9:.5 8:1 7:1 | 9:1 8:.5 7:.5 5:1 4:1 | 6:1.5 5:.5 4:1 3:1 | 4:4",
    ],
    drums: "D..t..t.D..t..t.",
  },
  age2: {
    bpm: 96,
    root: 64,
    scale: [0, 1, 4, 5, 7, 8, 10],
    form: ["A lyre", "B ney", "A both", "B lyre", "A ney"],
    A: [
      [0, 0, 1, 0, 3, 1, 6, 0],
      "4:1 5:.5 4:.5 2:1 4:1 | 2:.5 3:.5 2:.5 1:.5 0:2 | 1:1 3:.5 5:.5 4:1 3:1 | 2:3 r:1 | 7:1.5 6:.5 5:1 3:1 | 5:1 4:.5 3:.5 1:2 | 3:.5 4:.5 3:.5 1:.5 -1:1 1:1 | 0:3 r:1",
    ],
    B: [
      [3, 3, 1, 0, 3, 6, 1, 0],
      "7:2 9:1 8:1 | 7:.5 8:.5 7:.5 5:.5 3:2 | 8:1.5 7:.5 5:1 3:1 | 4:3 r:1 | 10:1 9:.5 8:.5 7:2 | 8:1 7:.5 6:.5 5:1 3:1 | 5:.5 4:.5 3:.5 1:.5 3:1 1:1 | 2:1 1:.5 2:.5 0:2",
    ],
    drums: "D.T...T.D...T...",
  },
  age3: {
    bpm: 104,
    root: 62,
    scale: [0, 2, 3, 5, 7, 8, 10],
    form: ["A lyre", "B ney", "A both", "B lyre", "A both"],
    A: [
      [0, 0, 5, 6, 0, 2, 3, 0],
      "0:1 2:.5 3:.5 4:2 | 4:.5 5:.5 4:.5 3:.5 2:1 0:1 | 5:1.5 4:.5 2:2 | 3:1 4:.5 3:.5 1:2 | 4:1 7:1 6:.5 5:.5 4:1 | 6:1.5 5:.5 4:2 | 5:1 4:.5 3:.5 2:1 3:1 | 0:3 r:1",
    ],
    B: [
      [5, 6, 0, 4, 5, 2, 3, 0],
      "9:2 8:1 7:1 | 8:1.5 7:.5 6:2 | 7:1 8:.5 9:.5 11:2 | 8:3 r:1 | 9:1 10:.5 9:.5 7:2 | 9:1.5 8:.5 6:2 | 7:1 6:.5 5:.5 3:1 5:1 | 4:2 0:2",
    ],
    drums: "B..t..t.B.t.D.tt",
    marching: true,
  },
  // Players can also choose one of these for the whole evening.
  oasis: {
    bpm: 60,
    root: 57,
    scale: [0, 2, 3, 5, 7, 8, 10],
    form: ["A ney", "B lyre", "A both"],
    shape: [0, 4, 9, 7, 11, 7, 9, 4],
    A: [
      [0, 3, 0, 4, 5, 3, 6, 0],
      "4:3 3:.5 2:.5 | 3:2 0:2 | 2:1.5 3:.5 4:2 | 1:4 | 7:2 6:1 5:1 | 5:1.5 4:.5 3:2 | 6:1 5:1 3:1 1:1 | 0:4",
    ],
    B: [
      [5, 6, 0, 0, 3, 4, 5, 0],
      "9:2 10:1 9:1 | 8:3 6:1 | 7:1 9:1 11:2 | 9:4 | 10:1.5 9:.5 7:2 | 8:2 6:1 4:1 | 7:1 5:1 2:2 | 4:3 r:1",
    ],
    drums: "",
  },
  temple: {
    bpm: 54,
    root: 60,
    scale: [0, 2, 4, 6, 7, 9, 11],
    form: ["A bells", "B ney", "A both"],
    shape: [0, 4, 7, 11, 9, 11, 7, 4],
    toll: true,
    A: [
      [0, 1, 0, 4, 5, 1, 4, 0],
      "4:2 7:2 | 5:3 3:1 | 4:1 2:1 0:2 | 1:4 | 7:2 5:1 2:1 | 3:3 1:1 | 4:1.5 3:.5 1:2 | 0:4",
    ],
    B: [
      [5, 4, 1, 0, 5, 4, 1, 0],
      "9:3 7:1 | 8:2 6:2 | 8:1 10:1 8:2 | 7:4 | 9:1 11:1 9:2 | 8:3 4:1 | 5:1 3:1 1:2 | 2:3 r:1",
    ],
    drums: "",
  },
  market: {
    bpm: 112,
    root: 62,
    scale: [0, 2, 4, 5, 7, 9, 10],
    form: ["A lyre", "A both", "B ney", "A lyre", "B both", "A both"],
    shape: [0, 7, 4, 7, 0, 9, 7, 4],
    A: [
      [0, 0, 3, 0, 6, 3, 4, 0],
      "4:.5 4:.5 5:.5 4:.5 2:1 4:1 | 7:.5 6:.5 4:.5 5:.5 4:2 | 5:.5 5:.5 7:.5 5:.5 3:1 5:1 | 4:.5 2:.5 0:1 2:2 | 6:.5 7:.5 8:.5 6:.5 3:1 6:1 | 5:.5 7:.5 5:.5 3:.5 5:2 | 4:.5 5:.5 4:.5 3:.5 1:1 -1:1 | 0:2 4:1 r:1",
    ],
    B: [
      [3, 0, 6, 0, 3, 0, 4, 0],
      "7:1 10:1 9:.5 8:.5 7:1 | 9:1.5 8:.5 7:2 | 8:.5 8:.5 10:.5 8:.5 6:1 8:1 | 7:3 r:1 | 10:.5 9:.5 8:.5 7:.5 5:1 7:1 | 9:.5 8:.5 7:.5 5:.5 4:2 | 6:1 4:1 5:.5 4:.5 1:1 | 2:.5 1:.5 0:2 r:1",
    ],
    drums: "D.tt..T.D.t.T.t.",
  },
  legion: {
    bpm: 100,
    root: 57,
    scale: [0, 2, 3, 5, 7, 8, 10],
    form: ["A lyre", "A both", "B ney", "B both", "A both"],
    A: [
      [0, 0, 6, 0, 5, 6, 4, 0],
      "0:1 0:.5 2:.5 4:2 | 4:.5 3:.5 2:.5 3:.5 4:2 | 6:1 6:.5 5:.5 3:2 | 4:3 r:1 | 7:1 7:.5 5:.5 2:1 5:1 | 6:1 5:.5 6:.5 8:2 | 4:1 6:.5 4:.5 1:2 | 0:2 0:1 r:1",
    ],
    B: [
      [5, 6, 0, 0, 5, 6, 4, 0],
      "9:2 7:1 9:1 | 8:1.5 10:.5 8:2 | 11:1.5 10:.5 9:1 7:1 | 9:3 r:1 | 12:1 11:.5 9:.5 7:2 | 10:1 9:.5 8:.5 6:2 | 8:1 7:.5 6:.5 4:1 1:1 | 0:3 r:1",
    ],
    drums: "B.tt..t.B.B.D.tt",
    marching: true,
  },
};

let seed = 7;
const random = () =>
  ((seed = (Math.imul(seed, 1103515245) + 12345) >>> 0) >>> 8) / 2 ** 24;
const noise = () => random() * 2 - 1;

// Struck bronze: partials that are not in tune with each other, high ones short.
function bell(freq, seconds) {
  const out = new Float32Array(Math.round(seconds * RATE));
  for (const [ratio, gain, last] of [[0.5, 0.35, 1], [1, 1, 0.8], [1.19, 0.35, 0.6], [2, 0.6, 0.45], [2.74, 0.35, 0.3], [4.07, 0.2, 0.18]])
    for (let i = 0; i < out.length; i++) {
      const t = i / RATE;
      out[i] += 0.4 * gain * Math.sin(2 * Math.PI * freq * ratio * t) * Math.exp((-5 * t) / (seconds * last)) * Math.min(1, i / 90) * Math.min(1, (out.length - i) / 2000);
    }
  return out;
}

function compose({ bpm, root, scale, form, drums, marching, toll, shape = [0, 4, 7, 9, 11, 9, 7, 4], ...tunes }) {
  const beat = 60 / bpm,
    bars = 4 + 8 * form.length,
    length = Math.ceil((bars * 4 * beat + 5) * RATE);
  const mix = () => [new Float32Array(length), new Float32Array(length)];
  const dry = mix(),
    wet = mix();
  const pitch = (d) =>
    440 *
    2 **
      ((root - 69 + 12 * Math.floor(d / 7) + scale[((d % 7) + 7) % 7]) / 12);
  // Place one rendered note at a time, pan it and send part to the hall.
  function place(sound, time, gain, pan, hall) {
    const at = Math.max(0, Math.round(time * RATE)),
      sides = [Math.cos(((pan + 1) * Math.PI) / 4), Math.sin(((pan + 1) * Math.PI) / 4)];
    for (let i = 0; i < sound.length && at + i < length; i++)
      for (const k of [0, 1]) {
        const v = sound[i] * gain * sides[k];
        dry[k][at + i] += v;
        wet[k][at + i] += v * hall;
      }
  }
  // A plucked string: a burst of noise circulating in a tuned, damped loop.
  function string(freq, seconds, bright) {
    const out = new Float32Array(Math.round(seconds * RATE)),
      period = RATE / freq - 0.5,
      size = Math.ceil(period) + 2,
      loop = new Float32Array(size),
      keep = 0.001 ** (1 / (freq * seconds * 0.85));
    let soft = 0;
    const burst = Array.from({ length: Math.floor(period) }, () => (soft += bright * (noise() - soft)));
    const pick = Math.floor(period * 0.23);
    burst.forEach((v, i) => (loop[i] = v - 0.8 * (burst[i - pick] ?? 0)));
    let write = Math.floor(period),
      last = 0;
    for (let i = 0; i < out.length; i++) {
      const read = write - period + size,
        whole = Math.floor(read),
        part = read - whole;
      const v = loop[whole % size] * (1 - part) + loop[(whole + 1) % size] * part;
      loop[write % size] = keep * 0.5 * (v + last);
      last = v;
      write = (write + 1) % size;
      out[i] = v * Math.min(1, i / 40) * Math.min(1, (out.length - i) / 2000);
    }
    return out;
  }
  // A reed flute: few harmonics, breath, and vibrato that grows with the note.
  function flute(freq, seconds) {
    const total = seconds + 0.16,
      out = new Float32Array(Math.round(total * RATE));
    let phase = 0,
      low = 0,
      band = 0;
    // No two notes are blown quite alike.
    const breath = 0.09 + 0.05 * random(),
      speed = 4.7 + 0.8 * random(),
      strength = 0.88 + 0.16 * random();
    const f = 2 * Math.sin((Math.PI * Math.min(freq * 2, 6000)) / RATE);
    for (let i = 0; i < out.length; i++) {
      const t = i / RATE,
        swell = Math.min(1, t / 0.11) ** 1.5 * Math.min(1, (total - t) / 0.18),
        depth = 0.006 * Math.min(1, Math.max(0, t - 0.25) / 0.5);
      const bend = 1 - 0.018 * Math.exp(-t / 0.045);
      phase += (2 * Math.PI * freq * bend * (1 + depth * Math.sin(2 * Math.PI * speed * t))) / RATE;
      const high = noise() - low - 0.35 * band;
      band += f * high;
      low += f * band;
      out[i] =
        strength *
        swell *
        (Math.sin(phase) + 0.3 * Math.sin(2 * phase) + 0.14 * Math.sin(3 * phase) + 0.04 * Math.sin(4 * phase) + (breath + 0.25 * Math.exp(-t / 0.06)) * band) *
        (0.92 + 0.08 * Math.sin(2 * Math.PI * speed * t));
    }
    return out;
  }
  // Low strings: detuned saws behind a gentle filter.
  function bowed(freq, seconds, cut, attack) {
    const total = seconds + 0.9,
      out = new Float32Array(Math.round(total * RATE)),
      phases = [0.1, 0.5, 0.8],
      k = 1 - Math.exp((-2 * Math.PI * cut) / RATE);
    let a = 0,
      b = 0;
    for (let i = 0; i < out.length; i++) {
      const t = i / RATE;
      let v = 0;
      for (let j = 0; j < 3; j++) {
        phases[j] = (phases[j] + (freq * (1 + (j - 1) * 0.0032)) / RATE) % 1;
        v += 2 * phases[j] - 1;
      }
      a += k * (v / 3 - a);
      b += k * (a - b);
      out[i] = b * Math.min(1, t / attack) * Math.min(1, (total - t) / 0.9);
    }
    return out;
  }
  function drum(kind) {
    const [from, to, decay, skin, click] = {
      B: [92, 48, 0.55, 1, 0.12],
      D: [120, 74, 0.3, 0.8, 0.12],
      T: [310, 250, 0.07, 0.25, 0.55],
      t: [340, 290, 0.04, 0.1, 0.3],
    }[kind];
    const out = new Float32Array(Math.round(decay * 5 * RATE));
    let phase = 0,
      low = 0,
      slow = 0;
    for (let i = 0; i < out.length; i++) {
      const t = i / RATE;
      phase += (2 * Math.PI * (to + (from - to) * Math.exp(-t / 0.035))) / RATE;
      const n = noise();
      low += 0.42 * (n - low);
      slow += 0.09 * (n - slow);
      out[i] =
        Math.min(1, i / 60) *
        (skin * Math.sin(phase) * Math.exp(-t / decay) +
          click * (low - slow) * Math.exp(-t / Math.min(0.045, decay)));
    }
    return out;
  }
  const human = (amount) => noise() * amount;
  const pluck = (d, time, seconds, gain, pan, bright = 0.45) =>
    place(string(pitch(d), seconds, bright), time + human(0.007), gain * (0.92 + human(0.09)), pan, 0.32);

  const start = (bar) => bar * 4 * beat;
  function accompany(bar, chord, energy) {
    const base = chord > 3 ? chord - 14 : chord - 7;
    if (toll) place(bell(pitch(base + 7), 5), start(bar), 0.16 * energy, 0.2, 0.7);
    shape.forEach((step, i) =>
      pluck(base + step, start(bar) + (i * beat) / 2, 2.6, (i ? 0.2 : 0.3) * energy, 0.28, 0.3),
    );
    for (const [step, gain] of [[0, 0.12], [4, 0.06], [9, 0.04]])
      place(bowed(pitch(base + step), 4 * beat, 520, 0.7), start(bar), gain * energy, step ? -0.35 : 0, 0.5);
    if (marching)
      for (let i = 0; i < 8; i++)
        place(bowed(pitch(base - 0), beat * 0.22, 700, 0.02), start(bar) + (i * beat) / 2, (i % 4 ? 0.07 : 0.12) * energy, 0.1, 0.25);
  }
  function rhythm(bar, energy) {
    [...drums].forEach((kind, i) => {
      if (kind !== ".")
        place(drum(kind), start(bar) + (i * beat) / 4 + human(0.004), { B: 0.5, D: 0.4, T: 0.2, t: 0.13 }[kind] * energy * (0.92 + human(0.1)), kind === "t" ? 0.25 : -0.05, 0.22);
    });
  }
  function sing(line, bar, voice, gain) {
    line.split("|").forEach((text, k) => {
      let time = start(bar + k);
      for (const note of text.trim().split(/\s+/)) {
        const [degree, beats] = note.split(":"),
          seconds = Number(beats) * beat,
          d = Number(degree);
        if (degree !== "r" && voice === "lyre") {
          if (seconds > beat && random() < 0.4) pluck(d + 1, time - 0.07, 0.5, gain * 0.45, -0.2, 0.5);
          pluck(d, time, Math.max(1.6, seconds * 1.7), gain * (d > 6 ? 0.85 : 1), -0.2, 0.48);
        } else if (degree !== "r" && voice === "bells") {
          place(bell(pitch(d + 7), Math.max(3, seconds * 1.5)), time, gain * 0.4, -0.15, 0.6);
        } else if (degree !== "r")
          place(flute(pitch(d), seconds * 0.94), time + human(0.01), gain * 0.3, 0.08, 0.6);
        time += seconds;
      }
    });
  }
  accompany(0, 0, 0.7);
  accompany(1, 0, 0.85);
  form.forEach((part, k) => {
    const [name, voice] = part.split(" "),
      [chords, line] = tunes[name],
      bar = 2 + 8 * k;
    chords.forEach((chord, j) => {
      accompany(bar + j, chord, 1);
      if (drums) rhythm(bar + j, k === 0 ? 0.6 : 1);
    });
    if (voice === "bells") sing(line, bar, "bells", 0.9);
    if (["lyre", "both"].includes(voice)) sing(line, bar, "lyre", 0.62);
    if (["ney", "both"].includes(voice)) sing(line, bar, "ney", voice === "both" ? 0.62 : 0.9);
  });
  accompany(bars - 2, 0, 0.7);
  pluck(-7, start(bars - 1), 4.5, 0.4, 0, 0.35);
  pluck(0, start(bars - 1) + 0.04, 4.5, 0.35, 0.1, 0.35);
  pluck(4, start(bars - 1) + 0.09, 4.5, 0.3, -0.1, 0.35);

  // The hall: parallel combs, then all-pass filters, slightly longer on the right.
  return [0, 1].map((k) => {
    let tail = new Float32Array(length);
    for (const size of [1557, 1617, 1491, 1422, 1277, 1356]) {
      const n = size + 23 * k + 400,
        line = new Float32Array(n);
      let damp = 0;
      for (let i = 0; i < length; i++) {
        const v = line[i % n];
        damp += 0.65 * (v - damp);
        line[i % n] = wet[k][i] + damp * 0.86;
        tail[i] += v / 6;
      }
    }
    for (const size of [225, 556, 441, 341]) {
      const n = size + 23 * k,
        line = new Float32Array(n);
      for (let i = 0; i < length; i++) {
        const v = line[i % n],
          x = tail[i];
        line[i % n] = x + v * 0.5;
        tail[i] = v - x * 0.5;
      }
    }
    return dry[k].map((v, i) => Math.tanh((v + tail[i] * 0.9) * 0.9));
  });
}

const folder = mkdtempSync(join(tmpdir(), "music-"));
const wanted = process.argv.slice(2);
for (const [name, piece] of Object.entries(pieces)) {
  if (wanted.length && !wanted.includes(name)) continue;
  const [left, right] = compose(piece);
  const raw = join(folder, name + ".f32"),
    data = new Float32Array(left.length * 2);
  left.forEach((v, i) => ((data[2 * i] = v), (data[2 * i + 1] = right[i])));
  writeFileSync(raw, Buffer.from(data.buffer));
  // Bring every piece to the same loudness, well under full scale.
  execFileSync("ffmpeg", [
    ..."-y -loglevel error -f f32le -ar 44100 -ac 2 -i".split(" "),
    raw,
    ..."-af highpass=f=35,loudnorm=I=-20:TP=-3:LRA=11 -ar 44100 -b:a 96k -map_metadata -1".split(" "),
    `public/sounds/${name}.mp3`,
  ]);
  console.log(name, Math.round(left.length / RATE) + "s");
}
// Two strokes that call a player who keeps the others waiting.
if (!wanted.length || wanted.includes("bell")) {
  const ring = new Float32Array(1.6 * RATE);
  for (const [freq, at] of [[880, 0], [1174.7, 0.22]])
    bell(freq, 1.3).forEach((v, i) => (ring[Math.round(at * RATE) + i] += v));
  writeFileSync(join(folder, "bell.f32"), Buffer.from(ring.buffer));
  execFileSync("ffmpeg", [
    ..."-y -loglevel error -f f32le -ar 44100 -ac 1 -i".split(" "),
    join(folder, "bell.f32"),
    ..."-af volume=0.6 -ar 22050 -map_metadata -1 public/sounds/bell.wav".split(" "),
  ]);
}
rmSync(folder, { recursive: true });
