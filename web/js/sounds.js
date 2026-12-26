// Music, effects and the Leaders' voices, decoded as whole files.
const sound = {
  on: true,
  voices: true,
  // Quiet until someone asks for them in this browser.
  music: false,
  effects: false,
  volume: 0.5,
  track: "follow",
};
try {
  Object.assign(sound, JSON.parse(localStorage.getItem("sound")));
} catch {}
const tracks = {
  follow: ["Follow the game", "A new piece when an Age begins"],
  oasis: ["Moonlit oasis", "Slow harp and flute, very calm"],
  temple: ["Temple dawn", "Bells and long low strings"],
  market: ["Harbor market", "Quick lyre with hand drums"],
  legion: ["Legion march", "Drums and a steady beat"],
  ...supplied({
    council: ["Quiet council", "Soft piano, good for thinking"],
    voyage: ["Open sea", "Sweeping strings and a steady wind"],
  }),
};
let speakers, musicLevel, playing;
const clips = {};
function clip(file) {
  return (clips[file] ??= fetch("/sounds/" + file)
    .then((r) => r.arrayBuffer())
    .then((data) => speakers.decodeAudioData(data))
    .catch((err) => {
      delete clips[file];
      throw err;
    }));
}
// Browsers only allow sound after a click or key press.
function openSpeakers() {
  if (!sound.on) return false;
  if (!speakers) {
    speakers = new AudioContext();
    musicLevel = speakers.createGain();
    musicLevel.gain.value = 0;
    musicLevel.connect(speakers.destination);
  }
  if (speakers.state === "suspended") speakers.resume();
  return true;
}
async function playEffect(name) {
  if (!sound.effects || !openSpeakers()) return;
  try {
    const buffer = await clip(name + ".wav"),
      level = speakers.createGain(),
      call = name === "bell",
      now = speakers.currentTime;
    level.gain.value = call ? Math.max(0.7, sound.volume) * 1.7 : sound.volume;
    level.connect(speakers.destination);
    // A call rings twice, and the music steps back until it is over.
    for (const wait of call ? [0, 0.7] : [0]) {
      const source = speakers.createBufferSource();
      source.buffer = buffer;
      source.connect(level);
      source.start(now + wait);
    }
    if (call) {
      musicLevel.gain.setTargetAtTime(musicVolume() * 0.2, now, 0.08);
      musicLevel.gain.setTargetAtTime(musicVolume(), now + 2.8, 0.5);
    }
  } catch {}
}
// One Leader at a time. A new one interrupts the last.
let speaking, lastSpeaker;
async function speak(name) {
  if (!leaderLines[name]) return;
  if (!sound.on || !sound.voices || !openSpeakers()) return;
  lastSpeaker = name;
  try {
    const buffer = await clip(`../voices/${name.toLowerCase()}.mp3`),
      level = speakers.createGain(),
      now = speakers.currentTime;
    speaking?.stop();
    speaking = speakers.createBufferSource();
    speaking.buffer = buffer;
    level.gain.value = Math.max(0.5, sound.volume) * 1.5;
    speaking.connect(level).connect(speakers.destination);
    speaking.start();
    musicLevel.gain.setTargetAtTime(musicVolume() * 0.35, now, 0.1);
    musicLevel.gain.setTargetAtTime(musicVolume(), now + buffer.duration, 0.5);
  } catch {}
}
const musicVolume = () => sound.volume * 0.7;
// Where each piece stopped, so that it goes on from there, also after a reload.
let places = {};
// The piece that follows the game, and the game and Age it was chosen in.
let following = { piece: "", game: "", age: 0 };
try {
  places = JSON.parse(sessionStorage.getItem("music")) || {};
  following = JSON.parse(sessionStorage.getItem("following")) || following;
} catch {}
// Opening another page never changes the music. Only a new Age does.
function pieceFor() {
  if (sound.track !== "follow" && tracks[sound.track]) return sound.track;
  const { piece } = following;
  if (state?.phase === "playing" && state.age) {
    const game = state.code + state.round;
    if (!piece || (game === following.game && state.age !== following.age)) following.piece = "age" + state.age;
    Object.assign(following, { game, age: state.age });
  }
  following.piece ||= "lobby";
  sessionStorage.setItem("following", JSON.stringify(following));
  return following.piece;
}
function keepPlace() {
  if (!playing?.round) return;
  const { name, began, round } = playing;
  places[name] = Math.max(0, speakers.currentTime - began) % round;
  sessionStorage.setItem("music", JSON.stringify(places));
}
function stopMusic(seconds) {
  if (!playing) return;
  keepPlace();
  const { sources, level } = playing;
  level.gain.setTargetAtTime(0, speakers.currentTime, seconds / 3);
  for (const source of sources) source.stop(speakers.currentTime + seconds);
  playing = null;
}
// With the game open in two tabs, only the one used last plays music.
const otherTabs = "BroadcastChannel" in window && new BroadcastChannel("music");
let elsewhere = false;
if (otherTabs)
  otherTabs.onmessage = () => {
    elsewhere = true;
    updateMusic();
  };
// The music goes on in a background tab. A new piece fades in over the old one.
async function updateMusic() {
  const video = document.querySelector("#video");
  if (!sound.on || !sound.music || elsewhere || (video && !video.paused)) {
    if (playing) stopMusic(0.6);
    return;
  }
  if (!openSpeakers()) return;
  musicLevel.gain.setTargetAtTime(musicVolume(), speakers.currentTime, 0.2);
  const name = pieceFor();
  if (playing?.name === name) return;
  stopMusic(3);
  otherTabs?.postMessage(name);
  const turn = (playing = { name, level: speakers.createGain(), sources: [] });
  turn.level.connect(musicLevel);
  let buffer;
  try {
    buffer = await clip(name + ".mp3");
  } catch {
    if (playing === turn) playing = null;
    return;
  }
  if (playing !== turn) return;
  // Only the piece in use stays decoded, because each one takes 40 MB.
  for (const file of Object.keys(clips))
    if (file.endsWith(".mp3") && file !== name + ".mp3") delete clips[file];
  // The last seconds are a fading tail, so the next round starts inside them.
  // Rounds are planned on the audio clock, which a hidden tab does not slow down.
  turn.round = buffer.duration - 2;
  const from = Math.min(places[name] || 0, turn.round - 1);
  turn.began = speakers.currentTime - from;
  let rounds = 0;
  const plan = () => {
    if (playing !== turn) return;
    const source = speakers.createBufferSource();
    source.buffer = buffer;
    source.connect(turn.level);
    source.start(turn.began + rounds * turn.round + (rounds ? 0 : from), rounds ? 0 : from);
    source.onended = plan;
    turn.sources = [...turn.sources.slice(-1), source];
    rounds++;
  };
  plan();
  plan();
  if (from) {
    turn.level.gain.value = 0;
    turn.level.gain.setTargetAtTime(1, speakers.currentTime, 0.5);
  }
}
function saveSound() {
  localStorage.setItem("sound", JSON.stringify(sound));
  updateMusic();
}
function soundPanel() {
  const box = (name, title, about) =>
    `<label><input type="checkbox" name="${name}" ${sound.on && sound[name] ? "checked" : ""}><span><b>${title}</b>${about}</span></label>`;
  modal(`<form id="sound-form" method="dialog"><h2>Sound</h2>${box("music", "Music", "Keeps playing when you open another page or tab")}
 <fieldset class="music-list" ${sound.on && sound.music ? "" : "disabled"}>${map(Object.entries(tracks), ([k, [title, about]]) => `<label><input type="radio" name="track" value="${k}" ${k === (tracks[sound.track] ? sound.track : "follow") ? "checked" : ""}><span><b>${title}</b>${about}</span></label>`)}</fieldset>
 ${box("effects", "Effects", "Cards, coins, shields and a bell when someone waits for you")}
 ${box("voices", "Leaders speak", "A few words when you recruit one")}
 <label class="volume"><b>Volume</b><input type="range" name="volume" min="0" max="1" step="0.05" value="${sound.volume}"></label></form>`);
  $("#sound-form").oninput = (e) => {
    const form = e.currentTarget.elements;
    sound.music = form.music.checked;
    sound.effects = form.effects.checked;
    sound.voices = form.voices.checked;
    sound.volume = Number(form.volume.value);
    sound.track = form.track.value;
    sound.on = sound.music || sound.effects || sound.voices;
    $(".music-list").disabled = !sound.music;
    elsewhere = false;
    saveSound();
    if (e.target.name === "effects") playEffect("place");
    if (e.target.name === "voices" && sound.voices) speak("Caesar");
  };
}
addEventListener("pagehide", keepPlace);
for (const event of ["pointerdown", "keydown"])
  document.addEventListener(event, () => {
    elsewhere = false;
    updateMusic();
  });
