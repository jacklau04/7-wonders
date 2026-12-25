const $ = (s) => document.querySelector(s),
  main = $("main"),
  dialog = $("dialog"),
  root = document.documentElement;
let state,
  busy = false,
  timer,
  code = /^#[A-Z2-9]{5}$/i.test(location.hash)
    ? location.hash.slice(1).toUpperCase()
    : "";
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const map = (list, fn) => list.map(fn).join("");
const txt = (s) =>
  esc(s).replaceAll("Victory pts", "VP").replaceAll("Victory pt", "VP");
const btn = (label, cmd, cl = "", disabled = false) =>
  `<button type="button" class="${cl}" data-cmd="${esc(cmd)}" ${disabled ? "disabled" : ""}>${label}</button>`;
const picture = (n) => `url("/art/r-${String(n).padStart(2, "0")}.jpg")`;
const cityName = (w) => w?.split(/ of | in /).pop() || "Random";
const scene = (w) =>
  ({
    Alexandria: 2,
    Giza: 3,
    Halicarnassus: 4,
    Ephesus: 5,
    Olympia: 6,
    Rhodes: 7,
    Babylon: 8,
  })[cityName(w)] || 1;
const vistas = {
  Rome: "/pieces/l472.png",
  "Abu Simbel": "/pieces/l519.png",
  Petra: "/art/petra-day.jpg",
  Byzantium: "/art/byzantium-day.jpg",
  "The Great Wall": "/art/great-wall-day.jpg",
  Stonehenge: "/art/stonehenge-day.jpg",
  "Manneken Pis": "/art/brussels-day.jpg",
  Carthage: "/art/carthage-day.jpg",
  Ur: "/art/ur-day.jpg",
  Catan: "/art/catan-day.jpg",
  Siracusa: "/art/syracuse-day.jpg",
};
const nights = {
  Alexandria: "alexandria",
  Giza: "giza",
  Halicarnassus: "halicarnassus",
  Ephesus: "ephesus",
  Olympia: "olympia",
  Rhodes: "rhodes",
  Babylon: "babylon",
  Rome: "rome",
  Petra: "petra",
  Byzantium: "byzantium",
  "The Great Wall": "great-wall",
  Stonehenge: "stonehenge",
  "Manneken Pis": "brussels",
  Carthage: "carthage",
  Ur: "ur",
  Catan: "catan",
  Siracusa: "syracuse",
};
const boardArt = (w, side = "A") =>
  !printedArt && (scene(w) > 1 || ["Rome", "Abu Simbel", "Catan"].includes(cityName(w)))
    ? `url("/art/${ownBoards[cityName(w)] || nights[cityName(w)] + "-night"}.jpg")`
    :  side === "B" && nights[cityName(w)]
    ? `url("/art/${nights[cityName(w)]}-night.jpg")`
    : vistas[cityName(w)]
      ? `url("${vistas[cityName(w)]}")`
      : picture(scene(w));
// Small pictures show the scenery alone. The printed boards already carry a
// resource badge, which would stand beside the one on the tile.
const cleanViews = ["Alexandria", "Giza", "Halicarnassus", "Ephesus", "Olympia", "Rhodes", "Babylon", "Abu Simbel"];
const boardScenery = (w, side = "A") =>
  printedArt && cleanViews.includes(cityName(w)) && (side === "A" || !nights[cityName(w)])
    ? `url("/art/${cityName(w).toLowerCase().replace(" ", "-")}-view.jpg")`
    : boardArt(w, side);
const sceneryStyle = (w) => `style='--image:${boardScenery(w)}'`;
const day = (s) => (s === "A" ? "Day" : "Night");
const expand = {
  base: "Base game",
  cities: "Cities",
  leaders: "Leaders",
  wonderpack: "Wonder Pack",
  edifice: "Edifice",
  promos: "Promos",
  babel: "Tower of Babel",
  armada: "Armada",
};
// Cities and Armada each add a card to every hand.
const handSize = (modules) => 7 + modules.includes("cities") + modules.includes("armada");
const names = ["", "I", "II", "III"];
const promptText = {
  play: "Your turn · Choose a card",
  loss: "Coin loss",
  victory: "Return a victory token",
  recruit: "Recruit a Leader",
  draft: "Keep one Leader",
  tile: "Keep one Babel tile",
  last_card: "Bonus turn · Play the remaining card",
  discard_build: "Build from the discard pile",
  leader_build: "Extra Leader",
  entomb_leader: "Bury a Leader",
  copy_leader: "Copy a Leader",
  penalty: "Edifice penalty",
  choice: "Make a choice",
};
function notify(s) {
  $("#notice").textContent = s;
  clearTimeout(timer);
  timer = setTimeout(() => ($("#notice").textContent = ""), 4500);
}
function modal(html) {
  hidePeek();
  delete dialog.dataset.edited;
  $("article").innerHTML = html;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
$("#close").onclick = () => dialog.close();
dialog.addEventListener("close", () => $("#film")?.pause());
// Clicking beside a dialog closes it, unless that would throw away typed changes.
const clickedOutside = (e) => {
  const r = dialog.getBoundingClientRect();
  return (
    e.target === dialog &&
    (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
  );
};
let pressedBeside = false;
dialog.addEventListener("pointerdown", (e) => (pressedBeside = clickedOutside(e)));
dialog.addEventListener("click", (e) => {
  if (!pressedBeside || !clickedOutside(e)) return;
  if (dialog.dataset.edited == null) return dialog.close();
  const box = dialog.querySelector(".error");
  box.textContent = "Save your changes, or close this with the × button.";
  box.scrollIntoView({ block: "nearest" });
});
dialog.addEventListener("input", (e) => {
  if (e.target.form?.querySelector(".error")) dialog.dataset.edited = "";
});
const paths = {
  ship: "M11 1h2v3l8 9h-8v2h10l-3 7H4l-3-7h10v-2H3l8-9Z",
  profile:
    "M12 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10M2 22v-2a7 7 0 0 1 7-6h6a7 7 0 0 1 7 6v2Z",
  lobby:
    "M1 8V6L12 1l11 5v2ZM3 10h3v8H3Zm7.5 0h3v8h-3Zm7.5 0h3v8h-3ZM1 20h22v3H1Z",
  create:
    "M12 1a11 11 0 1 0 0 22 11 11 0 0 0 0-22M10.6 5h2.8v5.6H19v2.8h-5.6V19h-2.8v-5.6H5v-2.8h5.6Z",
  ranks:
    "M6 2h12v2h5v3c0 4-3 7-7 7l-2 2v3h4v3H6v-3h4v-3l-2-2C4 14 1 11 1 7V4h5ZM3 6c0 3 1 5 4 6L6 6Zm15 0-1 6c3-1 4-3 4-6Z",
  history:
    "M4 5A11 11 0 1 1 2 16l3-1a8 8 0 1 0 1-8l3 3H1V2Zm7 2h2v5l4 3-1.5 1.7L11 13Z",
  score:
    "M2 2h20v20H2Zm3 3v3h4V5Zm6 0v3h3V5Zm5 0v3h3V5ZM5 10v3h4v-3Zm6 0v3h3v-3Zm5 0v3h3v-3ZM5 15v4h4v-4Zm6 0v4h3v-4Zm5 0v4h3v-4Z",
  library: "M1 4Q6 2 11 5v16Q6 18 1 20Zm22 0Q18 2 13 5v16q5-3 10-1Z",
  rules:
    "M5 2h14a4 4 0 0 1 4 4v2h-4v9H8v2a3 3 0 0 0 2 3H5a4 4 0 0 1-4-4v-2h3V6q0-3-2-3Zm3 5v2h8V7Zm0 5v2h7v-2Zm2 7h12a3 3 0 0 1-3 3h-6a3 3 0 0 1-3-3Z",
  logout: "M10.5 1h3v11h-3ZM7 3l1 3a7 7 0 1 0 8 0l1-3a10 10 0 1 1-10 0Z",
  chat: "M10 2a9 8 0 1 1-5 15l-5 2 2-5A9 8 0 0 1 10 2M21 9q6 6 1 10l2 4-5-2q-6 2-9-1 10-1 11-11",
  lock: "M5 10V8a7 7 0 1 1 14 0v2h2v12H3V10Zm3 0h8V8a4 4 0 1 0-8 0Z",
  refresh:
    "M3 7a10 10 0 0 1 16-2l3-3v8h-8l3-3A7 7 0 0 0 6 9Zm18 10a10 10 0 0 1-16 2l-3 3v-8h8l-3 3a7 7 0 0 0 11-2Z",
  plus: "M10 3h4v7h7v4h-7v7h-4v-7H3v-4h7Z",
  resume:
    "M12 1a11 11 0 1 0 0 22 11 11 0 0 0 0-22M9.5 6.5l8 5.5-8 5.5Z",
  options:
    "M1 4h12V2h4v2h6v3h-6v2h-4V7H1Zm0 7h4V9h4v2h14v3H9v2H5v-2H1Zm0 7h13v-2h4v2h5v3h-5v2h-4v-2H1Z",
  dice: "M3 2h18v20H3ZM6 5v3h3V5Zm9 0v3h3V5Zm-4.5 5.5v3h3v-3ZM6 16v3h3v-3Zm9 0v3h3v-3Z",
  sun: "M12 0l3 5 6-2-2 6 5 3-5 3 2 6-6-2-3 5-3-5-6 2 2-6-5-3 5-3-2-6 6 2Zm0 7a5 5 0 1 0 .01 0",
  moon: "M16 1a11 11 0 1 0 7 15A11 11 0 0 1 16 1Z",
  bell: "M12 1a2 2 0 0 1 2 2v.6A7 7 0 0 1 19 10v6l2 2v1H3v-1l2-2v-6a7 7 0 0 1 5-6.4V3a2 2 0 0 1 2-2M9 20h6a3 3 0 0 1-6 0",
  sound: "M1 8h5l7-6v20l-7-6H1Zm15-2q6 6 0 12l2 2q8-8 0-16Z",
  magnify:
    "M10 2a8 8 0 1 0 4.9 14.3l5.7 5.7 1.4-1.4-5.7-5.7A8 8 0 0 0 10 2m0 2a6 6 0 1 1 0 12 6 6 0 1 1 0-12M9 6h2v3h3v2h-3v3H9v-3H6V9h3Z",
  react:
    "M12 1a11 11 0 1 0 0 22 11 11 0 1 0 0-22m0 2a9 9 0 1 1 0 18 9 9 0 1 1 0-18M7 8h3v3H7zm7 0h3v3h-3zM6 14h12a6.5 6.5 0 0 1-12 0",
  train:
    "M7 6.8 10.2 9A3.6 3.6 0 0 1 13.8 9L17 6.8A3 3 0 1 1 18.2 8.5L15.1 10.7a3.6 3.6 0 0 1 0 2.6l3.1 2.2A3 3 0 1 1 17 17.2L13.8 15a3.6 3.6 0 0 1-3.6 0L7 17.2A3 3 0 1 1 5.8 15.5l3.1-2.2a3.6 3.6 0 0 1 0-2.6L5.8 8.5A3 3 0 1 1 7 6.8Z",
  credits: "M12 21.5 3 12.6A6 6 0 0 1 12 4.7a6 6 0 0 1 9 7.9Z",
  linkedin:
    "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z",
  x: "M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z",
  instagram:
    "M7 1h10a6 6 0 0 1 6 6v10a6 6 0 0 1-6 6H7a6 6 0 0 1-6-6V7a6 6 0 0 1 6-6m0 2a4 4 0 0 0-4 4v10a4 4 0 0 0 4 4h10a4 4 0 0 0 4-4V7a4 4 0 0 0-4-4Zm5 3a6 6 0 1 1 0 12 6 6 0 0 1 0-12m0 2a4 4 0 1 0 0 8 4 4 0 0 0 0-8m6.2-3.4a1.4 1.4 0 1 1 0 2.8 1.4 1.4 0 0 1 0-2.8",
  github:
    "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12",
  time: "M9 1h6v3H9ZM12 5a9 9 0 1 0 .01 0M11 8h2v6h-2Z",
};
const icon = (k) =>
  `<svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor" fill-rule="evenodd"><path d="${paths[k]}"/></svg>`;
let hub,
  page = "boot",
  filter = "open",
  sort = "Newest",
  offset = 0,
  chatCode = "",
  stamp = "",
  fail = false;
const tabs = { open: "Open", full: "Full", playing: "In progress" };
const modes = {
  random: "Random",
  choice: "Choose from",
  pick: "Free pick",
  draft: "Draft",
};
const sideNames = { free: "Player’s choice", A: "Day", B: "Night" };
const paces = {
  off: "No timer",
  blitz: "Fast",
  normal: "Normal",
  casual: "Slow",
};
const titles = {
  profile: "Profile",
  lobby: "Lobby",
  create: "Create game",
  ranks: "Leaderboard",
  history: "My games",
  library: "Rulebooks",
  rules: "How to play",
  train: "Train an AI",
  sound: "Sound",
  credits: "Credits",
  logout: "Log out",
};
const heading = (k, subtitle, action = "") =>
  `<div class="topline"><div><h1>${icon(k)}${titles[k]}</h1>${subtitle && `<div>${subtitle}</div>`}</div>${action}</div>`;
const panelError = (message) => {
  const box = dialog.open
    ? dialog.querySelector(".error")
    : main.querySelector(".error");
  if (box) box.textContent = message;
  else {
    dialog.close();
    notify(message);
  }
};
// The game you are in or left open. The menu offers it instead of a new one.
let lastGame = "";
function unfinishedGame() {
  if (state && !state.watching) return state.phase === "finished" ? "" : state.code;
  const open = hub.rooms?.find((r) => r.mine && !["finished", "closed"].includes(r.status) && r.deleted_at == null);
  return lastGame || open?.code || "";
}
function navigation() {
  const game = unfinishedGame();
  $("#rail").innerHTML = map(Object.entries(titles), ([k, n]) => {
    const resume = k === "create" && game;
    if (resume) n = "Resume";
    const active = resume ? state?.code === game : k === page;
    return `<button type="button" aria-label="${resume ? "Resume game" : n}" class="${active ? "active" : ""}" data-cmd="${resume ? "open:" + game : "nav:" + k}">${k === "profile" ? avatar(hub.avatar) : icon(resume ? "resume" : k)}<span>${n}</span></button>`;
  });
  $("#talk").hidden = false;
  $("#talk").innerHTML = icon("chat");
}
function screen(key) {
  hidePeek();
  dialog.close();
  $("#chat").hidden = true;
  if (!["playing", "finished"].includes(key)) $("#game-log").hidden = true;
  page = key;
  document.title = "7 Wonders";
  document.body.className = key;
  window.scrollTo(0, 0);
  if (hub) navigation();
}
function releaseDate(r, includeTime = false) {
  return new Date(r.date).toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...(includeTime
      ? { hour: "numeric", minute: "2-digit", timeZoneName: "short" }
      : {}),
  });
}
// A link to one chapter, such as #rules-edifice, opens How to play at that chapter.
let linkedChapter = location.hash.match(/^#rules-(\w+)$/)?.[1];
function openChapter() {
  go("rules");
  $("#rules-" + linkedChapter)?.scrollIntoView();
  linkedChapter = null;
}
function versionLink() {
  const latest = releases[0];
  return `<div class="version-link">${btn("Version history · v" + esc(latest.version), "releases", "link")} <span>Updated ${esc(releaseDate(latest))}</span></div>`;
}
function showReleases() {
  modal(`<section class="releases">
    <h2>Version history</h2>
    ${map(
      releases,
      (r, i) => `<details${i < 3 ? " open" : ""}>
      <summary><h3>${esc(r.title)}</h3>
      <span class="release-label"><b>v${esc(r.version)}</b>${i ? "" : "<strong>Current</strong>"}<time datetime="${esc(r.date)}">${esc(releaseDate(r, true))}</time></span></summary>
      <ul>${map(r.notes, (note) => `<li>${esc(note)}</li>`)}</ul>
    </details>`,
    )}
  </section>`);
}
function signUp(register = false) {
  hub = null;
  state = null;
  chat.innerHTML = "";
  $("article").innerHTML = "";
  screen("auth");
  $("#talk").hidden = true;
  $("#rail").innerHTML = "";
  const label = register ? "Create account" : "Log in";
  const note = [code && "Invitation to room " + esc(code), register && "Choose a password you do not use anywhere else."].filter(Boolean).join(" · ");
  main.innerHTML = `<div class="signin"><img class="crest" src="logo.png" alt=""><h1>7 Wonders</h1>
 <div class="ornament">Play with friends</div>
 <form id="signin"><div class="authtabs">${btn("Log in", "loginTab", register ? "" : "selected")}${btn("Sign up", "signupTab", register ? "selected" : "")}</div>
 <label>Username<input name="name" required minlength="2" maxlength="20" autocomplete="username"></label>
 <label>Password<input type="password" name="password" required minlength="8" maxlength="128" autocomplete="${register ? "new" : "current"}-password" ${register ? 'placeholder="At least 8 characters"' : ""}></label>
 ${register ? '<label>Confirm password<input name="confirm" type="password" required autocomplete="new-password"></label>' : ""}
 <div class="error" role="alert"></div><button class="primary wide">${label}</button>
 </form>${note && `<p>${note}</p>`}</div>`;
  $("#signin").onsubmit = (e) => {
    e.preventDefault();
    const { name, password, confirm } = Object.fromEntries(
      new FormData(e.target),
    );
    if (register && password !== confirm)
      return panelError("The passwords do not match.");
    api(register ? "register" : "login", { name, password });
  };
}
function go(key) {
  lastGame = state ? unfinishedGame() : lastGame;
  state = null;
  held?.abort();
  polling = false;
  code = "";
  root.removeAttribute("data-unread");
  history.replaceState(null, "", location.pathname);
  screen(key);
  if (key === "create") createGame();
  else if (key === "lobby") directory();
  else if (key === "history" || key === "ranks" || key === "profile") records();
  else if (key === "train") main.innerHTML = heading(key, "Teach a neural network to play 7 Wonders, on your own computer", `<a class="button" target="_blank" rel="noopener" href="${kitGuide}">Full guide ↗</a>`) + trainPage();
  else if (key === "credits") {
    main.innerHTML = heading(key, "") + creditsPage();
    creditsPictures();
  }
  else library();
}
const practiceSetup = { capacity: 3, strategy: "greedy", all: false };
function startPractice() {
  Object.assign(practiceSetup, {
    capacity: +$("#practice-players").value,
    strategy: $("#practice-level").value,
    all: $("#practice-cards").value === "1",
  });
  const { all, ...setup } = practiceSetup;
  return api("practice", { ...setup, expansions: all ? Object.keys(expand).slice(1) : [] });
}
function directory() {
  main.innerHTML =
    heading(
      "lobby",
      '<span id="counts"><span id="online"></span><span id="in-lobby"></span></span>',
      btn(icon("plus") + " Create game", "nav:create", "primary"),
    ) +
    `
 <section class="lobby-play" aria-label="Play now">
 <div class="practice"><div><h2>Play against bots</h2>
 <p>No timer, not ranked${hub.expert_bot ? ", with a coach" : ""}</p>
 <div class="practice-options">
 <select id="practice-players" aria-label="Players">${map([3, 4, 5, 6, 7], (n) => `<option value="${n}" ${n === practiceSetup.capacity ? "selected" : ""}>${n} players</option>`)}</select>
 <select id="practice-level" aria-label="Level of the bots">${map(Object.entries(botLevels).filter(([id]) => id !== "neural" || hub.expert_bot), ([id, label]) => `<option value="${id}" ${id === practiceSetup.strategy ? "selected" : ""}>${label} bots</option>`)}</select>
 <select id="practice-cards" aria-label="Expansions">${map(["Base game", "All expansions"], (label, all) => `<option value="${all}" ${all === +practiceSetup.all ? "selected" : ""}>${label}</option>`)}</select>
 <button type="button" id="practice" class="primary"></button></div></div></div>
 <form id="quick"><label for="room-code">Join by code</label>
 <div><input id="room-code" required aria-label="Room code" name="code" placeholder="ABCDE" minlength="5" maxlength="5" autocomplete="off" autocapitalize="characters" spellcheck="false"><button>Join</button></div></form>
 </section>
 <div class="filters"><div>${map(Object.entries(tabs), ([key, n]) => `<button type="button" data-cmd="filter:${key}" aria-pressed="${key === filter}" class="${key === filter ? "selected" : ""}">${n}</button>`)}</div>
 <div><label for="sort">Sort by</label><select id="sort">${map(["Newest", "Name", "Players"], (n) => `<option ${sort === n ? "selected" : ""}>${n}</option>`)}</select><button type="button" aria-label="Refresh" title="Refresh" data-cmd="refresh">${icon("refresh")}</button></div></div>
 <div id="rooms"></div>
 ${versionLink()}`;
  $("#quick").onsubmit = (e) => {
    e.preventDefault();
    api("inspect", {
      code: new FormData(e.target).get("code").trim().toUpperCase(),
    });
  };
  $("#sort").onchange = (e) => {
    sort = e.target.value;
    roomList();
  };
  roomList();
}
function showCounts() {
  $("#online").textContent = `${hub.online} online · ${hub.playing} playing`;
  $("#in-lobby").textContent = ` · ${hub.online - hub.playing} in lobby`;
}
function roomList() {
  showCounts();
  const practice = hub.rooms.find((r) => r.solo && r.mine && r.status === "playing");
  const launch = $("#practice");
  launch.dataset.cmd = practice ? "open:" + practice.code : "practice";
  launch.textContent = practice ? "Resume practice" : "Play now";
  launch.parentElement.classList.toggle("resume", Boolean(practice));
  let rooms = hub.rooms.filter((r) => r !== practice && r.status === filter);
  if (sort === "Name") rooms.sort((a, b) => a.title.localeCompare(b.title));
  if (sort === "Players") rooms.sort((a, b) => b.count - a.count);
  const mine = hub.rooms.filter(
    (r) =>
      r.mine &&
      r !== practice &&
      r.status !== filter &&
      !["finished", "closed"].includes(r.status),
  );
  const listing =
    (rooms.length
      ? map(rooms, roomRow)
      : `<div class="empty">${filter === "open" ? "No open games. Create a game to invite friends." : "No " + tabs[filter].toLowerCase() + " games."}</div>`) +
    (mine.length ? "<h3>Your other games</h3>" + map(mine, roomRow) : "");
  if ($("#rooms").lastListing !== listing) {
    $("#rooms").innerHTML = listing;
    $("#rooms").lastListing = listing;
  }
}
function roomRow(r) {
  const trashed = r.deleted_at != null;
  const closed = r.status === "closed";
  const label = r.mine
    ? r.status === "finished"
      ? "Results"
      : "Resume"
    : r.status === "open"
      ? "Join"
      : r.status === "playing"
        ? "Watch"
        : tabs[r.status];
  const open = closed || (r.status === "finished" && !r.mine)
    ? ""
    : btn(label, "open:" + r.code, r.status === "playing" && !r.mine ? "" : "primary", !r.mine && r.status === "full");
  const remove = r.manage
    ? btn("Delete", "deleteRoom:" + r.code, "admin-only")
    : "";
  const actions = trashed
    ? btn("Restore", "restoreRoom:" + r.code, "admin-only") +
      btn("Delete forever", "purgeRoom:" + r.code, "admin-only")
    : open + remove + (hub.admin && !closed && r.status !== "finished" ? btn("Close", "closeRoom:" + r.code, "admin-only") : "");
  return `<div class="roomline"><div><h3>${r.locked ? icon("lock") : ""}${esc(r.title)}</h3>${esc(r.host)} · ${r.code}
 <div>${trashed ? "Deleted " + new Date(r.deleted_at * 1000).toLocaleDateString() : closed ? "Closed room" : [modes[r.mode], r.pace === "off" ? "" : paces[r.pace], r.teams && "Teams", ...r.expansions.filter((x) => x !== "base").map((x) => expand[x])].filter(Boolean).join(" · ")}</div></div>
 <b>${r.count} / ${r.capacity}</b><span class="room-actions">${actions}</span></div>`;
}
function manageGame(op, roomCode) {
  const list = op === "delete" ? hub.rooms : hub.deleted;
  const room = list?.find((r) => r.code === roomCode);
  if (!room?.manage) return notify("This game is no longer available.");
  const request = {
    code: room.code,
    created: room.created,
    version: room.manage.version,
  };
  if (op === "restore") return api(op, request);
  const permanent = op === "purge";
  const results = room.manage.results;
  const effect = permanent
    ? "The saved game, room chat, scores and game logs of every game in this room will be erased from this server. This cannot be undone."
    : "This removes the room for everyone, including all its games and leaderboard results. You can restore it from My games → Deleted games.";
  const warning =
    !permanent && room.status === "playing"
      ? "<p><b>This game is in progress. It will end for everyone.</b></p>"
      : "";
  modal(`<h2>${permanent ? "Delete forever?" : "Delete game?"}</h2>
    <p><b>${esc(room.title)}</b> · ${room.code} · ${room.count} ${room.count === 1 ? "player" : "players"}</p>
    ${warning}<p>${effect}</p>
    ${results ? `<p>${results} completed ${results === 1 ? "game" : "games"} in this room.</p>` : ""}
    <form id="manage-game">
      <label>Type DELETE to confirm<input name="confirm" autocomplete="off" autocapitalize="characters" spellcheck="false" required maxlength="6"></label>
      <div class="error" role="alert"></div>
      <div class="actions">${btn("Cancel", "cancelManage")}<button class="confirm-delete">${permanent ? "Delete forever" : "Delete game"}</button></div>
    </form>`);
  $("#manage-game").onsubmit = (event) => {
    event.preventDefault();
    request.confirm = event.target.elements.confirm.value.trim().toUpperCase();
    if (request.confirm !== "DELETE") return panelError("Type DELETE to confirm.");
    api(op, request);
  };
  $("#manage-game input").focus();
}
// People without a seat can follow a game. They see what everyone at the table sees.
let watchPassword = "";
function watchGame(room, password = "", seat = 0) {
  watchPassword = password;
  api("watch", { code: room, password, seat, version: null });
}
function invitation(r) {
  if (r.mine) return api("sync", { code: r.code, version: null });
  const late = r.status === "playing";
  if (r.status !== "open" && !late)
    return notify("This game is full. You can watch it when it starts.");
  if (!r.locked) return late ? watchGame(r.code) : api("join", { code: r.code });
  modal(
    `<h2>${icon("lock")} ${esc(r.title)}</h2><p>Hosted by ${esc(r.host)} · ${r.code}</p><form id="join"><label>Room password<input name="password" type="password" autocomplete="off" required></label><div class="error" role="alert"></div><button class="primary">${late ? "Watch" : "Join game"}</button></form>`,
  );
  $("#join").onsubmit = (e) => {
    e.preventDefault();
    const password = new FormData(e.target).get("password");
    if (late) watchGame(r.code, password);
    else api("join", { code: r.code, password });
  };
  $("#join input").focus();
}
// Every choice is a tile of one size. Ticking one changes its color and nothing else.
function options(name, values, descriptions, selected) {
  return `<div class="options">${map(Object.entries(values), ([k, v], i) =>
    tile(name === "expansions" ? "checkbox" : "radio", name, k, [].concat(selected).includes(k), v, descriptions[i],
      name === "expansions" ? `<a href="#rules-${k}" target="_blank" title="How ${v} works" aria-label="How ${v} works, opens a new tab">?</a>` : ""))}</div>`;
}
const tile = (type, name, value, on, title, about, extra = "") =>
  `<label class="tile"><input type="${type}" name="${name}" value="${value}" ${on ? "checked" : ""}><div><i class="tick"></i><span><b>${title}</b>${about}</span></div>${extra}</label>`;
function changePassword() {
  const field = (name, label, complete) =>
    `<label>${label}<input name="${name}" type="password" autocomplete="${complete}" required maxlength="128"></label>`;
  modal(
    `<h2>Change password</h2><form id="new-password"><input hidden name="username" autocomplete="username" value="${esc(hub.name)}">${field("current", "Current password", "current-password")}${field("password", "New password, at least 8 characters", "new-password")}<div class="error" role="alert"></div><button class="primary">Change password</button></form>`,
  );
  $("#new-password").onsubmit = (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    api("password", {
      current: fd.get("current"),
      password: fd.get("password"),
    });
  };
}
// The rulebook suggests Day sides and random boards for the first few games.
const presets = {
  first: {
    name: "Beginner",
    about: "Day sides, no expansions, no timer",
    sides: "A",
    expansions: [],
  },
  classic: {
    name: "Base game",
    about: "Choose Day or Night, no expansions",
    sides: "free",
    expansions: [],
  },
  full: {
    name: "All expansions",
    about: "Every card and all 18 Wonders",
    sides: "free",
    expansions: ["leaders", "cities", "wonderpack", "edifice", "promos", "babel", "armada"],
  },
};
function usePreset(key) {
  const form = $("#game-form"),
    p = presets[key];
  form.elements.mode.value = "random";
  form.elements.pace.value = "off";
  form.elements.sides.value = p.sides;
  for (const box of form.elements.expansions)
    box.checked = p.expansions.includes(box.value);
  form.onchange();
}
const leaderCount = (g) =>
  34 +
  15 * g.expert +
  6 * (g.expansions.includes("cities") && g.bonus) +
  g.expansions.includes("promos") * (5 + g.expansions.includes("babel"));
const defaults = {
  title: "",
  capacity: 7,
  mode: "random",
  choice_count: 2,
  sides: "free",
  pace: "off",
  seating: "random",
  expansions: [],
  expert: true,
  bonus: true,
  teams: false,
};
const teamSeats = (g) => g.expansions.includes("armada") && [4, 6].includes(g.capacity);
// The host gets the same form again in the room, filled with its settings.
// Every row is always there. One that does not apply is dimmed and says why.
function gameForm(g, room) {
  const row = (name, fields, note = "") =>
    `<div class="setting"><div>${name}</div><div>${fields}${note && `<p class="setting-note" id="${note}" aria-live="polite"></p>`}</div></div>`;
  const seats = map([3, 4, 5, 6, 7], (n) => `<label><input type="radio" name="capacity" value="${n}" ${n === g.capacity ? "checked" : ""}><div>${n}</div></label>`);
  const group = (symbol, title, rows) => `<section class="settings"><h3>${icon(symbol)}${title}</h3>${rows}</section>`;
  return `<form id="game-form">
 <section class="presets"><b>Quick setup</b>${map(Object.entries(presets), ([k, p]) => btn(`<b>${p.name}</b>${p.about}`, "preset:" + k))}</section>
 ${group("lobby", "Room",
   row("Name", `<input aria-label="Game name" name="title" placeholder="Family game" maxlength="36" value="${esc(g.title)}">`) +
   row("Password", `<input aria-label="Room password" type="password" name="password" placeholder="${room?.locked ? "Leave empty to keep the password" : "Leave empty for an open game"}" autocomplete="new-password" maxlength="72">${room?.locked ? '<label class="unlock"><input type="checkbox" name="unlock"> Remove the password</label>' : ""}`) +
   row("Players", `<div class="seats">${seats}</div>`, "seat-note") +
   row("Seat order", options("seating", { random: "Random", fixed: "As they joined" }, ["New neighbors every game", "The host can shuffle"], g.seating)) +
   row("Turn timer", options("pace", paces, ["Take as long as you like", "5s + 3s per card", "10s + 5s per card", "30s + 15s per card"], g.pace), "timer-info"))}
 ${group("library", "Expansions",
   row(`Add to the game${filmFolder ? btn("▶ Watch", "film:leaders", "link") : ""}`, options("expansions", { leaders: "Leaders", cities: "Cities", wonderpack: "Wonder Pack", edifice: "Edifice", promos: "Promos", babel: "Tower of Babel", armada: "Armada" }, ["Draft people with powers", "Black cards and debt", "Three more Wonders", "Projects you build together", "Extra guilds and Leaders", "Tiles that change the rules", "Ships, islands and sea battles"], g.expansions)) +
   row("Extra Leaders", `<div class="options" id="leader-options">${tile("checkbox", "expert", "on", g.expert, "Expert", "15 more cards")}${tile("checkbox", "bonus", "on", g.bonus, "Cities", "6 more cards")}</div>`, "leader-note") +
   row("Teams", `<div class="options" id="team-options">${tile("checkbox", "teams", "on", g.teams, "Teams of two", "Partners add up their points")}</div>`, "team-note"))}
 ${group("ranks", "Wonders",
   row("How to choose", options("mode", { random: "Random", choice2: "Choose from 2", choice3: "Choose from 3", pick: modes.pick, draft: modes.draft }, ["One is dealt to you", "Two that only you see", "Three that only you see", "Claim any that is left", "Keep one of three"], g.mode === "choice" ? "choice" + g.choice_count : g.mode), "offer-limit") +
   row("Sides", options("sides", sideNames, ["Each player decides", "Day for everyone", "Night for everyone"], g.sides)) +
   '<div class="available-boards"></div>')}
 <div class="error" role="alert"></div><div class="actions create-actions"><p id="game-summary" aria-live="polite"></p>${room ? btn("Cancel", "closePanel") : btn("Cancel", "nav:lobby")}<button class="primary">${room ? "Save changes" : icon("plus") + " Create game"}</button></div>
 ${room ? "<p>Guests are asked to get ready again after a rule change.</p>" : ""}</form>`;
}
function readForm(form) {
  const fd = new FormData(form);
  const seats = { capacity: Number(fd.get("capacity")), expansions: fd.getAll("expansions") };
  const [, mode, count] = fd.get("mode").match(/^(\D+)(\d?)$/);
  return {
    ...Object.fromEntries(fd),
    ...seats,
    mode,
    choice_count: Number(count) || 2,
    teams: fd.has("teams") && teamSeats(seats),
    expert: fd.has("expert"),
    bonus: fd.has("bonus"),
    unlock: fd.has("unlock"),
  };
}
function watchForm(op, seated = 0) {
  const form = $("#game-form");
  let desiredSeats = Number(form.elements.capacity.value);
  const applies = (id, on, note, why) => {
    $(id).inert = !on;
    $(note).textContent = on ? "" : why;
  };
  function updateOptions(e) {
    if (e?.target.name === "capacity") desiredSeats = Number(e.target.value);
    const g = readForm(form),
      modules = g.expansions.sort().join(",");
    const [base, each] = { blitz: [5, 3], normal: [10, 5], casual: [30, 15] }[g.pace] || [];
    $("#timer-info").textContent = base
      ? `The first turn lasts ${base + each * handSize(modules)} seconds. When time runs out, the game plays for you.`
      : "The game waits for everyone.";
    applies("#leader-options", modules.includes("leaders"), "#leader-note", "Needs the Leaders expansion.");
    form.elements.bonus.closest("label").inert = !modules.includes("cities");
    const boards = hub.board_pools?.[modules];
    const pool = boards?.length ?? 7;
    const strip = map(boards || [], (w) => `<span ${sceneryStyle(w)}>${esc(cityName(w))}</span>`);
    const label = `See all ${pool} Wonders`;
    if ($(".available-boards summary")?.textContent !== label) {
      const open = $(".available-boards details")?.open;
      $(".available-boards").innerHTML = `<details ${open ? "open" : ""}><summary>${label}</summary><div class="board-strip">${strip}</div></details>`;
    }
    const three = [...form.elements.mode].find((m) => m.value === "choice3");
    three.disabled = pool < 9;
    if (three.disabled && three.checked) {
      form.elements.mode.value = "choice2";
      return updateOptions(e);
    }
    const limit = g.mode === "choice" ? Math.min(7, Math.floor(pool / g.choice_count)) : 7;
    for (const seat of form.elements.capacity) {
      const n = Number(seat.value);
      seat.disabled = n > limit || n < seated;
      seat.checked = n === Math.min(desiredSeats, limit);
    }
    applies("#team-options", teamSeats(readForm(form)), "#team-note", "Needs Armada, and 4 or 6 players.");
    $("#seat-note").textContent = limit < 7 ? `Up to ${limit}, so that everyone gets ${g.choice_count} of the ${pool} Wonders to choose from.` : "Bots can fill empty seats.";
    $("#offer-limit").textContent = pool < 9 ? "Choosing from 3 needs more Wonders. Add an expansion that has some." : `${pool} Wonders are in the game.`;
    $("#game-summary").innerHTML =
      `<b>${form.elements.capacity.value} players</b> · ${g.expansions.length === form.querySelectorAll("[name=expansions]").length ? "All expansions" : g.expansions.map((k) => expand[k]).join(", ") || "Base game"}${readForm(form).teams ? " · Teams of two" : ""} · ${paces[g.pace]}`;
    for (const [k, p] of Object.entries(presets))
      $(`[data-cmd="preset:${k}"]`).classList.toggle(
        "selected",
        g.mode === "random" &&
          g.pace === "off" &&
          g.sides === p.sides &&
          modules === [...p.expansions].sort().join(","),
      );
  }
  form.onchange = updateOptions;
  updateOptions();
  form.onsubmit = (e) => {
    e.preventDefault();
    api(op, readForm(form));
  };
}
function createGame() {
  main.innerHTML =
    heading("create", "") +
    gameForm(defaults);
  watchForm("create");
}
function changeSettings(s) {
  modal(`<h2>Game options</h2>${gameForm(s, s)}`);
  watchForm("settings", s.players.length);
}
// What this room plays with. Everyone sees it and the host can change it.
function roomOptions(s) {
  const chip = (symbol, text) => `<span>${icon(symbol)}${text}</span>`;
  return `<section class="game-options"><div><b>${icon("options")}Game options</b><div class="chips">
 ${chip("library", s.expansions.length > 1 ? s.expansions.slice(1).map((x) => expand[x]).join(", ") : "Base game")}
 ${s.expansions.includes("leaders") ? chip("ranks", leaderCount(s) + " Leaders") : ""}
 ${chip("dice", modes[s.mode] + (s.mode === "choice" ? " " + s.choice_count : ""))}
 ${chip(s.sides === "B" ? "moon" : "sun", s.sides === "free" ? "Day or Night" : day(s.sides) + " sides")}
 ${chip("time", paces[s.pace])}${chip("profile", s.capacity + " players" + (s.seating === "random" ? " · random order" : ""))}${s.teams ? chip("react", "Teams of two") : ""}${s.locked ? chip("lock", "Password") : ""}</div></div>
 ${s.me === 0 && s.drafting == null ? btn("Change", "settings") : ""}</section>`;
}
function records() {
  const mine = hub.rooms.filter((r) => r.mine);
  const others = hub.rooms.filter((r) => !r.mine && ["finished", "closed"].includes(r.status)); // admins only
  const since = page === "ranks" && hub.ranks_since;
  main.innerHTML = heading(
    page,
    since
      ? `Games since ${new Date(since * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}`
      : "",
    page === "ranks" && hub.admin
      ? `<div class="actions">${since ? btn("Count all games", "allRanks", "admin-only") : ""}${btn("Reset", "resetRanks", "admin-only", !hub.leaders.length)}</div>`
      : "",
  );
  if (page === "ranks") {
    main.innerHTML += hub.leaders.length
      ? leaderboard(hub.leaders)
      : '<div class="empty">Finish a game to see the rankings.</div>';
    return;
  }
  if (page === "profile") {
    main.innerHTML += profileCard();
    return;
  }
  main.innerHTML +=
    "<h3>Your games</h3>" +
    (map(mine, roomRow) || '<div class="empty">No games yet.</div>') +
    (others.length ? "<h3>Finished games of other players</h3>" + map(others, roomRow) : "") +
    (hub.deleted?.length
      ? `<h3>Deleted games · ${hub.deleted.length}</h3>${map(hub.deleted, roomRow)}`
      : "") +
    "<h3>Match history</h3>" +
    (map(
      hub.records,
      (r) =>
        `<div class="record"><b>${esc(r.title)} · Game ${r.round}</b> · ${new Date(r.ended * 1000).toLocaleDateString()}<p>${map(r.scores, (p) => esc(p.name) + " " + p.vp + (p.won ? " ★" : "") + " &nbsp; ")}</p>${teamLine(r.scores)}${savedScores(r)}${r.review ? `<div class="actions">${btn("Watch replay", "replay:" + r.code + "," + r.round)}${btn("Game log", "review:" + r.code + "," + r.round)}</div>` : ""}</div>`,
    ) || '<div class="empty">No completed games yet.</div>');
}
function library() {
  main.innerHTML =
    heading(page, "", btn("Card guide", "catalog", "primary")) +
    (page === "rules"
      ? rulesPage()
      : filmList() + `<div class="books">${map(
          Object.entries({
            ...supplied({
              "Base rules": "reference/rules.pdf",
              "Cards and chains": "reference/cards.pdf",
              Effects: "reference/effects.pdf",
            }),
            ...Object.assign({}, ...Object.values(rulebooks)),
          }),
          ([v, link]) =>
            `<a class="roomline" target="_blank" rel="noopener" href="${link}">${icon("library")}<h3>${v}</h3><span>PDF ↗</span></a>`,
        )}</div>`);
}
const clientProtocol = 2;
const offlineMessage = "Connection lost. Reconnecting…";
async function post(data, signal) {
  const r = await fetch("/api", {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ...data, clientProtocol,
      as: hub?.name,
      build: root.dataset.build,
    }),
  });
  if (!r.ok) throw Error("Server unavailable");
  return r.json();
}
// Seconds the server holds a refresh until something changes at the table.
const holdFor = 20;
let serial = 0,
  polling = false,
  held;
async function api(op, props = {}, background = false) {
  if (busy || (background && polling)) return;
  // Explicit input always wins over an in-flight background refresh.
  const request = ++serial;
  held?.abort();
  held = background ? new AbortController() : null;
  if (background) polling = true;
  else {
    busy = true;
    polling = false;
    root.dataset.busy = "";
  }
  let after, responseReceived = false;
  try {
    const target = props.code ?? code;
    const s = await post({
      op,
      code: target,
      directoryVersion: op === "directory" && background ? hub?.directoryVersion : undefined,
      version: state?.version,
      step: state?.step,
      round: state?.round,
      playing: atTable(),
      legacy: target
        ? sessionStorage[target] || localStorage[target]
        : undefined,
      ...props,
    }, held?.signal);
    if (request !== serial) return;
    responseReceived = true;
    if (s.refresh) {
      panelError(s.error);
      return;
    }
    if (fail) {
      fail = false;
      for (const box of document.querySelectorAll(".error"))
        if (box.textContent === offlineMessage) box.textContent = "";
      notify("Reconnected");
    }
    if (s.accountChanged) return location.reload();
    if (s.signedOut) {
      if (op === "logout") {
        code = "";
        history.replaceState(null, "", location.pathname);
      }
      signUp();
      return;
    }
    if (s.error) {
      if (op === "sync" || (op === "watch" && state)) {
        go("lobby");
        after = refresh;
      } else if (op === "inspect") history.replaceState(null, "", location.pathname);
      panelError(s.error);
      return;
    }
    if (s.unchanged) {
      if (op === "directory") {
        hub.online = s.online;
        hub.playing = s.playing;
        if (page === "lobby") showCounts();
      }
      return;
    }
    if (s.left || (!s.watching && s.players?.[s.me].away === "left")) {
      state = null;
      go("lobby");
      after = refresh;
      return;
    }
    if (s.rooms) {
      if (["delete", "restore", "purge"].includes(op)) {
        dialog.close();
        $("#game-log").hidden = true;
        notify(
          {
            delete: "Game moved to Deleted games",
            restore: "Game restored",
            purge: "Game permanently deleted",
          }[op],
        );
      }
      if (["profile", "password", "ranks"].includes(op)) {
        hub = s;
        dialog.close();
        navigation();
        records();
        if (op === "password") notify("Password changed.");
        if (op === "profile") notify("Profile saved.");
        if (op === "ranks")
          notify(hub.ranks_since ? "Leaderboard reset." : "All games count again.");
        return;
      }
      if (page === "boot" || page === "auth") {
        hub = s;
        const invite = code;
        if (linkedChapter) openChapter();
        else go("lobby");
        if (invite) {
          // Keep the link, so a refresh before the room opens still leads to it.
          history.replaceState(null, "", "#" + invite);
          after = () => api("inspect", { code: invite });
        }
      } else {
        if (hub.name !== s.name) {
          hub = s;
          go("lobby");
        }
        const changed =
          JSON.stringify([s.rooms, s.records, s.leaders, s.deleted]) !==
          JSON.stringify([hub.rooms, hub.records, hub.leaders, hub.deleted]);
        const before = unfinishedGame();
        hub = s;
        lastGame = "";
        if (unfinishedGame() !== before) navigation();
        if (page === "lobby") roomList();
        else if (changed && ["history", "profile", "ranks"].includes(page))
          records();
      }
      return;
    }
    if (s.review) {
      archivedLog = s.review;
      archivedLog.about = props.about;
      if (props.replay) return openReplay(archivedLog, props.about);
      $("#chat").hidden = true;
      $("#game-log").hidden = false;
      renderLog(archivedLog, "all");
      return;
    }
    if (s.room) {
      after = () => invitation(s.room);
      return;
    }
    if (
      state?.step !== s.step ||
      state?.phase !== s.phase ||
      (state?.drafting == null) !== (s.drafting == null) ||
      // Another player's pick must not close the Wonder you are reading about.
      (s.drafting && !s.offer.includes(state?.offer[0])) ||
      !["sync", "watch"].includes(op)
    )
      dialog.close();
    const previous = state;
    if (!s.can_freeze || previous?.step !== s.step) freezing = false;
    if (s.pick >= s.actions?.length) {
      s.pick -= s.actions.length;
      freezing = true;
    }
    state = s;
    if (previous?.phase !== s.phase)
      screen(["lobby", "setup"].includes(s.phase) ? "table" : s.phase);
    else if (op === "pick" && previous.step !== s.step) window.scrollTo(0, 0);
    code = s.code;
    history.replaceState(null, "", "#" + code);
    if (s.phase === "lobby" && previous?.drafting != null && s.drafting == null)
      notify("Someone left, so the draft will start over.");
    if (atTable() && previous?.code === s.code && previous.round === s.round)
      announceAbsence(s, previous);
    offset = s.now * 1000 - Date.now();
    const peeking = peekTarget !== null;
    hidePeek();
    // Drawing the table again must not send keyboard players back to the top of the page.
    const focused = main.contains(document.activeElement) && document.activeElement.dataset.cmd;
    main.innerHTML =
      s.phase === "lobby"
        ? lobby(s)
        : s.phase === "setup"
          ? sideSetup(s)
          : game(s, previous);
    if (focused) main.querySelector(`[data-cmd="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
    const myTurn =
      s.phase === "lobby"
        ? !!s.drafting?.includes(s.me)
        : s.phase === "setup"
          ? !s.players[s.me].side
          : s.actions.length > 0 && s.pick == null;
    document.title = (myTurn ? "● Your turn · " : "") + "7 Wonders";
    if (op === "ping") notify("Pinged " + s.players[props.seat].name);
    showPing(s);
    if (playing) updateMusic();
    if (s.cities) {
      if (!$("#game-log").hidden) renderLog(s);
      fitBoard();
      effects(s, previous);
      keepPeek(peeking);
      document.fonts.ready.then(fitBoard);
    }
    if (s.deadline) {
      main
        .querySelector("h2")
        .insertAdjacentHTML("beforeend", ' <span id="clock"></span>');
      tick();
    }
  } catch (err) {
    if (request !== serial || err.name === "AbortError") return;
    console.error(err);
    if (responseReceived) {
      // The server may have committed a move. Never retry a write on a
      // display failure. Reloading the room only reads the saved table.
      if (op === "create" && state?.code) {
        const form = $("#game-form");
        if (form)
          form.onsubmit = (e) => {
            e.preventDefault();
            location.reload();
          };
      }
      panelError(
        op === "create" && state?.code
          ? "Room " + state.code + " was created. Refresh to open it."
          : "The page could not display the latest update. Refresh this tab.",
      );
    } else {
      fail = true;
      (background ? notify : panelError)(offlineMessage);
    }
  } finally {
    // A newer request may have replaced this one and still be running.
    if (background && request === serial) polling = false;
    if (!background) {
      busy = false;
      delete root.dataset.busy;
    }
    if (after) after();
    else if (request === serial && !fail) setTimeout(watch, 100);
  }
}
// Someone is waiting for you. Say so once, also when this tab is in the background.
let lastPing = 0;
function showPing(s) {
  if (!s.ping || s.ping.time <= lastPing) return;
  lastPing = s.ping.time;
  notify(s.ping.by + " is waiting for you");
  playEffect("bell");
  navigator.vibrate?.(200);
  if (!document.hidden) return;
  const title = document.title;
  const blink = setInterval(() => {
    const plain = !document.hidden || state?.ping?.time !== lastPing;
    document.title = plain || document.title !== title ? title : `🔔 ${s.ping.by} is waiting`;
    if (plain) clearInterval(blink);
  }, 1000);
}
// Say when a bot starts or stops covering for someone.
function announceAbsence(s, previous) {
  if (s.back) notify("Welcome back. A bot covered for you while you were away.");
  s.players.forEach((p, i) => {
    const was = previous.players[i]?.away;
    if (i === s.me || !was === !p.away) return;
    notify(
      p.away
        ? `${p.name} ${p.away === "left" ? "left" : "is offline"}. A bot is playing for them.`
        : `${p.name} is back.`,
    );
  });
}
// Runs in the background, because clicks are ignored during a foreground request.
function refresh() {
  polling = false;
  return api("directory", {}, true);
}
function tick() {
  if ($("#clock"))
    $("#clock").textContent =
      Math.max(
        0,
        Math.ceil((state.deadline * 1000 - Date.now() - offset) / 1000),
      ) + "s";
}
setInterval(tick, 500);
const chat = $("#chat");
const lastRead = {};
let unreadTeam = false;
const newest = (list) => JSON.stringify(list.at(-1) ?? null);
// Partners also share a private chat, once the teams are fixed.
const teamCode = (s) => (s?.teams && s.phase !== "lobby" && !s.players[mateOf(s, s.me)].bot ? s.code + ":team" : null);
const atTable = () => ["playing", "setup"].includes(state?.phase) && !state.watching;
const askChat = (channel, message, latest = false) =>
  post({
    op: "chat",
    code: channel.split(":")[0],
    team: channel.endsWith(":team"),
    message,
    latest,
    playing: atTable(),
  });
// Mark the chat button when a room message arrives while the chat is closed.
async function checkUnread() {
  const code = state.code,
    channels = [code, teamCode(state)].filter(Boolean);
  try {
    const answers = await Promise.all(channels.map((c) => askChat(c, undefined, true)));
    if (answers.some((s) => !s.messages) || code !== state?.code || !chat.hidden) return;
    const unread = channels.filter((c, i) => (lastRead[c] ??= newest(answers[i].messages)) !== newest(answers[i].messages));
    unreadTeam = unread.includes(teamCode(state));
    root.toggleAttribute("data-unread", unread.length > 0);
  } catch {
    // The room sync already reports a lost connection.
  }
}
async function messages(message) {
  const channel = chatCode;
  try {
    const s = await askChat(channel, message);
    if (channel !== chatCode || chat.hidden) return;
    if (s.signedOut) return signUp();
    if (!s.messages) return;
    lastRead[channel] = newest(s.messages);
    root.removeAttribute("data-unread");
    const list = $("#messages"),
      html =
        map(
          s.messages,
          (m) => `<div><b>${esc(m.name)}</b> ${esc(m.body)}</div>`,
        ) || "<p>No messages yet.</p>";
    if (html !== stamp) {
      stamp = html;
      list.innerHTML = html;
      list.scrollTop = list.scrollHeight;
    }
  } catch {
    if (message) notify("Message not sent. Try again.");
  }
}
$("#talk").onclick = () => {
  if (!chat.hidden) {
    chat.hidden = true;
    return;
  }
  $("#game-log").hidden = true;
  openChat((unreadTeam && teamCode(state)) || state?.code || "");
};
function openChat(channel) {
  chatCode = channel;
  unreadTeam = false;
  stamp = "";
  chat.hidden = false;
  const team = teamCode(state);
  const tab = (name, code) => `<button type="button" data-cmd="chatWith:${code === team ? "team" : ""}" aria-pressed="${code === channel}" class="${code === channel ? "primary" : ""}">${name}</button>`;
  chat.innerHTML = `<div class="bar"><h3>${state ? "Room " + state.code : "Lobby"} chat</h3>${btn("×", "closeChat")}</div>${team ? `<div class="chat-with">${tab("Everyone", state.code)}${tab("Partner only", team)}</div>` : ""}<div id="messages"></div><form><input aria-label="Message" required maxlength="300" autocomplete="off" placeholder="${channel === team ? "Write to your partner" : "Write a message"}"><button>Send</button></form>`;
  chat.querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    const input = chat.querySelector("input");
    messages(input.value);
    input.value = "";
  };
  messages();
  // On a touch screen the keyboard would cover the messages.
  if (matchMedia("(hover: hover)").matches) chat.querySelector("input").focus();
}

// The same board view is shared by the private deal, side setup and card guide.
function resourceMark(name) {
  return name === "No resource" ? "" : stageSymbols(name);
}
function compactEffect(line) {
  const phrases = {
    "First building of each color is free": "First of each color",
    "draw 4 leaders from the box": "Draw 4 Leaders",
    "draw a leader from the box": "Draw 1 Leader",
    "recruit an extra leader now": "+1 Leader",
    "2 VP per stone on your brown cards": "2 VP / stone",
    "1 coin now and 1 VP per stone on your brown cards": "1 coin + VP / stone",
    "at the end: 1 VP per neighbour card of the buried card's colour":
      "1 VP / match",
  };
  const drawn = phrases[line] || boardEffect(line);
  // Words are set small. Only symbols fill the space.
  return drawn.includes("<") ? drawn : `<span class="effect-word">${drawn}</span>`;
}
function stageText(st) {
  const effects = stageForms(st)
    .map((f) => f.effects.map((line) => plain(line)).join(" · "))
    .join(" or ");
  return [st.cost === "free" ? "Free" : stageCost(st), effects];
}
function stageButton(st, i) {
  const number = ["I", "II", "III", "IV"][i];
  const [cost, reward] = stageText(st);
  return `<button type="button" class="stage-key" aria-pressed="false"
    aria-label="Stage ${number}. Cost ${txt(cost)}. Reward ${txt(reward)}"
    data-number="${number}" data-cost="${txt(cost)}" data-reward="${txt(reward)}">
    <span class="stage-cost" aria-hidden="true"><i>${number}</i>${/^(free|Same cost)$/.test(st.cost) ? `<span class="effect-word">${st.cost === "free" ? "Free" : st.cost}</span>` : hasOnePrice(st) ? stageSymbols(st.cost) : ""}</span>
    <span class="stage-reward" aria-hidden="true">${stageRewardSymbols(st, compactEffect)}</span>
  </button>`;
}
function compareBoards(s, w, select = false) {
  const picked = select && s.players[s.me].side;
  return `<div class="side-comparison">${map(["A", "B"], (side) => {
    const b = s.wonders[w][side],
      active = picked === side;
    const label = esc(w + " · " + day(side));
    return `<section class="side-board ${active ? "picked" : ""}" aria-label="${label}" data-side="${side}">
      <div class="vista" style='--view:${boardScenery(w, side)}'>
        <div class="vista-art"></div>
        <h3>${icon(side === "A" ? "sun" : "moon")} ${day(side)}</h3>
        <span class="starting-mark" title="${esc(b.produces)}">${resourceMark(b.produces)}</span>
        <div class="stage-explain" hidden></div>
      </div>
      ${b.powers.length ? `<div class="side-power">${b.powers.map((line) => esc(plain(line))).join(" · ")}</div>` : ""}
      <div class="stage-keys" style="--n:${b.stages.length}">${map(b.stages, stageButton)}</div>
      <details class="stage-list"><summary>Stage details</summary>
        <ol>${map(b.stages, (st) => map(stageForms(st), (f, k) => `<li class="${k ? "also" : ""}"><span class="toll-line">${f.cost === "free" ? "Free" : stageSymbols(f.cost)}</span><span>${map(f.effects, (line) => `<span>${esc(plain(line))}</span>`)}</span></li>`))}</ol>
      </details>
      ${select ? btn((active ? "✓ " : "Choose ") + day(side), "side:" + side, "primary wide ts-button", active) : ""}
    </section>`;
  })}</div>`;
}
function explainStage(panel, key) {
  const tip = panel.querySelector(".stage-explain");
  key ||= panel.querySelector('.stage-key[aria-pressed="true"]');
  tip.hidden = !key;
  if (!key) return;
  const { number, cost, reward } = key.dataset;
  tip.innerHTML = `<b>${day(panel.dataset.side)} · ${number} · ${esc(cost)}</b><span>${esc(reward)}</span>`;
}
function pinStage(key) {
  const panel = key.closest(".side-board");
  const pinned = panel.querySelector('.stage-key[aria-pressed="true"]');
  pinned?.setAttribute("aria-pressed", "false");
  if (pinned !== key) key.setAttribute("aria-pressed", "true");
  explainStage(panel);
}
for (const event of ["pointerover", "pointerout", "focusin", "focusout"]) {
  document.addEventListener(event, (e) => {
    const key = e.target.closest?.(".stage-key");
    if (
      !key ||
      e.pointerType === "touch" ||
      (e.relatedTarget instanceof Node && key.contains(e.relatedTarget))
    )
      return;
    const panel = key.closest(".side-board");
    const entering = event === "pointerover" || event === "focusin";
    if (
      event.startsWith("pointer") &&
      panel.querySelector('[aria-pressed="true"]')
    )
      return;
    explainStage(panel, entering ? key : null);
  });
}
document.addEventListener("click", (e) => {
  const key = e.target.closest(".stage-key");
  if (key) pinStage(key);
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const pinned = (dialog.open ? dialog : main).querySelectorAll(
    '.stage-key[aria-pressed="true"]',
  );
  if (pinned.length) {
    e.preventDefault();
    pinned.forEach(pinStage);
  }
});
function previewWonder(idx) {
  const w = Object.keys(state.wonders)[idx];
  if (w)
    modal(
      `<div class="wonder-preview"><h2 title="${esc(w)}">${esc(cityName(w))}</h2>${compareBoards(state, w)}</div>`,
    );
}
document.addEventListener("contextmenu", (e) => {
  const key = e.target.closest(".stage-key");
  if (key) {
    e.preventDefault();
    return pinStage(key);
  }
  const tile = e.target.closest("[data-preview]");
  if (tile && state?.wonders) {
    e.preventDefault();
    previewWonder(tile.dataset.preview);
  }
  const currentBoard = e.target.closest("main .city-core .wonder");
  if (currentBoard && state?.cities) {
    e.preventDefault();
    return inspectBoard(
      currentBoard.querySelector(".board-detail").dataset.cmd.split(":")[1],
    );
  }
  const card = e.target.closest('main :is(.hand [data-cmd^="card:"], .built-card, .band)');
  if (card && state?.cities) {
    e.preventDefault();
    const [cmd, index] = card.dataset.cmd.split(":");
    const [seat, position] = index.split(",").map(Number);
    const name =
      cmd === "card" ? state.hand[seat] : state.cities[seat].cards[position];
    if (name) inspectCard(name);
  }
});
// Share a single non-interactive popover. It cannot intercept a card pick.
// Where the mouse is, because a new turn replaces the card under it without an event.
let mouse;
document.addEventListener("pointermove", (e) => (mouse = e.pointerType === "mouse" ? e : null), { passive: true });
document.documentElement.addEventListener("pointerleave", () => (mouse = null));
function keepPeek(wasOpen) {
  const target = wasOpen && mouse && document.elementFromPoint(mouse.clientX, mouse.clientY)?.closest(hintTarget);
  if (!target) return;
  peekTarget = target;
  showPeek(target);
}
const peek = document.createElement("div");
peek.className = "table-hint";
peek.hidden = true;
peek.setAttribute("aria-hidden", "true");
document.body.append(peek);
let peekDelay,
  peekTarget = null;
const hintTarget =
  'main .hand [data-cmd^="card:"], :is(main, #replay) :is(.built-card, .band), :is(main, #replay) .city-core .stage-slot';
function hidePeek() {
  clearTimeout(peekDelay);
  peekTarget = null;
  peek.hidden = true;
}
function showPeek(target) {
  const s = target.closest("#replay") ? replayTable() : state;
  if (!target.isConnected || !s?.cities || dialog.open) return;
  const [cmd, at = ""] = (target.dataset.cmd || "").split(":"),
    [first, second] = at.split(",").map(Number);
  if (target.matches(".stage-slot")) {
    const seat = target.closest(".wonder").querySelector(".board-detail").dataset.cmd.split(":")[1];
    const i = [...target.parentNode.children].indexOf(target);
    peek.innerHTML = stageDetails(s.cities[seat].board.stages[i], i);
  } else {
    const name = cmd === "card" ? s.hand[first] : s.cities[first].cards[second];
    peek.innerHTML = details(name, s, cmd === "card" ? hintNote(name) + valueNow(s, name) : s === state ? countsNow(s, s.cities[first], name) : "");
  }
  peek.hidden = false;
  const rect = target.getBoundingClientRect();
  const x = (rect.left + rect.right - peek.offsetWidth) / 2;
  let y = rect.top - peek.offsetHeight - 10;
  if (y < 8) y = rect.bottom + 10;
  peek.style.left =
    Math.max(8, Math.min(x, innerWidth - peek.offsetWidth - 8)) + "px";
  peek.style.top =
    Math.max(8, Math.min(y, innerHeight - peek.offsetHeight - 8)) + "px";
}
for (const event of ["pointerover", "focusin"]) {
  document.addEventListener(event, (e) => {
    const target = e.target.closest?.(hintTarget);
    if (
      !target ||
      e.pointerType === "touch" ||
      target === peekTarget ||
      dialog.open ||
      // Closing a dialog puts focus back on its card. Only explain real tabbing.
      (event === "focusin" &&
        !(target.matches(":focus-visible") && matchMedia("(hover: hover)").matches))
    )
      return;
    hidePeek();
    peekTarget = target;
    peekDelay = setTimeout(
      () => showPeek(target),
      event === "focusin" ? 0 : 240,
    );
  });
}
for (const event of ["pointerout", "focusout"]) {
  document.addEventListener(event, (e) => {
    if (
      peekTarget?.contains(e.target) &&
      !(e.relatedTarget instanceof Node && peekTarget.contains(e.relatedTarget))
    )
      hidePeek();
  });
}
for (const event of ["scroll", "resize", "blur"])
  window.addEventListener(event, hidePeek);
document.addEventListener("pointerdown", hidePeek, true);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hidePeek();
});
function inspectCard(name) {
  speak(name);
  modal(
    `<div class="play">${card(name, "info")}<div class="play-info">${details(name)}</div></div>`,
  );
}
function sideSetup(s) {
  const me = s.players[s.me];
  return `<div class="side-setup">
 <small>${esc(s.title)} · Setup · Game ${s.round}</small><h2>${esc(me.wonder)}</h2>
 <p>${me.side ? "You chose " + day(me.side) + ". You can change sides until everyone has chosen." : "Pick a side to play."}</p>
 ${compareBoards(s, me.wonder, true)}
 <h3 aria-live="polite">${s.chosen.length} of ${s.players.length} ready</h3>
 <div class="setup-seats">${map(s.players, (p, i) => `<div>${avatar(p.avatar)} <b>${esc(p.name)}</b> · ${esc(cityName(p.wonder))} · ${s.chosen.includes(i) ? "✓ Ready" : p.away ? "Away · Bot chooses" : "Choosing…"}${pingButton(s, i)}</div>`)}</div>
 ${btn("Leave game", "leaveRoom", "subtle")}</div>`;
}
function toolButton(symbol, label, command, visible = "") {
  return `<button type="button" class="tool-btn" title="${esc(label)}" aria-label="${esc(label)}" data-cmd="${esc(command)}">${icon(symbol)}${esc(visible)}</button>`;
}
function wonderTile(s, w, { command, taken, chosen } = {}) {
  const index = Object.keys(s.wonders).indexOf(w);
  const products = w
    ? [...new Set(Object.values(s.wonders[w]).map((b) => b.produces))]
    : [];
  const label = [cityName(w), ...products, taken?.name].filter(Boolean).join(" · ");
  return `<div class="wonder-tile" ${w ? `data-preview="${index}"` : ""}>
    <button type="button" class="choice ${chosen ? "chosen" : ""}" aria-pressed="${!!chosen}" aria-label="${esc(label)}" style='--image:${boardScenery(w)};--focus:${{ Alexandria: 20, Halicarnassus: 82, Rhodes: 85 }[cityName(w)] ?? 50}%' data-cmd="${command || ""}" ${command ? "" : "disabled"}>
    <span class="tile-res">${map(products, resourceMark)}</span>
    <b>${esc(cityName(w))}</b>${taken ? `<span>${esc(taken.name)}</span>` : ""}</button>
    ${w ? toolButton("magnify", "Compare sides · " + cityName(w), "compare:" + index, "Compare") : ""}
  </div>`;
}
function wonderOffer(s, me) {
  const all = Object.keys(s.wonders);
  const shown =
    s.mode === "draft" ? s.offer : s.mode === "choice" ? all : ["", ...all];
  return `<div class="choices offer-list">${map(shown, (w) => {
    const taken = w && s.players.find((p) => p !== me && p.wonder === w);
    return wonderTile(s, w, {
      taken,
      chosen: w === me.wonder,
      command: taken ? "" : "wonder:" + (all.indexOf(w) + 1),
    });
  })}</div>`;
}
// Who still has to decide, and a button to call each of them.
function waitingFor(s) {
  const late = s.waiting.filter((i) => i !== s.me);
  if (!late.length) return "";
  return `<div class="waiting-for" role="status"><span>Waiting for</span>${map(late, (i) => `<span class="late">${avatar(s.players[i].avatar ?? i)}<b>${esc(s.players[i].name)}</b>${pingButton(s, i)}</span>`)}</div>`;
}
// Everyone at the table and who is done. Opens on hover or a tap.
let whoOpen = false;
function turnStatus(s) {
  const people = s.acting.filter((i) => !automatic(s.players[i]));
  if (people.length < 2) return "";
  const done = people.filter((i) => !s.waiting.includes(i)).length;
  const row = (p, i) =>
    `<li>${avatar(p.avatar ?? i)}<b>${logName(s, i)}</b>${turnMark(s, i) || `<span>${automatic(p) ? "Bot" : "Nothing to choose"}</span>`}${pingButton(s, i)}</li>`;
  return `<div class="turn-status${whoOpen ? " open" : ""}"><button type="button" data-cmd="who" aria-expanded="${whoOpen}">${icon("time")}${done} of ${people.length} done</button><ul>${map(s.players, row)}</ul></div>`;
}
function showWho(open) {
  whoOpen = open;
  const list = document.querySelector(".turn-status");
  list?.classList.toggle("open", open);
  list?.firstChild.setAttribute("aria-expanded", open);
}
document.addEventListener("pointerdown", (e) => {
  if (whoOpen && !e.target.closest(".turn-status")) showWho(false);
});
const pingButton = (s, i) =>
  s.waiting.includes(i) && i !== s.me && !s.watching
    ? btn(`${icon("bell")}Ping`, "ping:" + i, "ping")
    : "";
// In a draft by turns, show who is next and your own Wonder.
function draftProgress(s, me) {
  const order = s.players.filter((p) => !p.bot);
  const picking = s.players[s.drafting[0]];
  return `<ol class="pick-order">${map(
    order,
    (p) =>
      `<li class="${p === picking ? "now" : p.wonder ? "done" : ""}">${avatar(p.avatar)}<span><b>${p === me ? "You" : esc(p.name)}</b>${p.wonder ? esc(cityName(p.wonder)) : p === picking ? "Choosing now" : "Waiting"}</span></li>`,
  )}</ol>${me.wonder ? compareBoards(s, me.wonder) : ""}`;
}
const botLevels = { random: "Easy", greedy: "Medium", adaptive: "Hard", neural: "Expert" };
function botControl(p, i, host) {
  const level = p.strategy || "adaptive";
  if (!host) return esc(botLevels[level]) + " bot";
  return `<select aria-label="Difficulty for ${esc(p.name)}" data-bot="${i}">${map(Object.entries(botLevels).filter(([id]) => id !== "neural" || state.expert_bot || level === id), ([id, label]) => `<option value="${id}" ${level === id ? "selected" : ""}>${label} bot</option>`)}</select>`;
}
document.addEventListener("change", (e) => {
  const seat = e.target.dataset.bot;
  if (seat && state?.phase === "lobby")
    api("strategy", {
      seat: +seat,
      name: state.players[seat].name,
      strategy: e.target.value,
    });
});
function lobby(s) {
  const me = s.players[s.me],
    host = s.me === 0,
    draft = s.mode === "draft",
    offer = s.mode === "choice",
    random = s.mode === "random",
    drafting = s.drafting != null,
    gathering = random || (draft && !drafting);
  const choose = !draft || s.offer.length > 0;
  const unready = s.waiting.map((i) => s.players[i]);
  const enough = s.teams ? [4, 6].includes(s.players.length) : s.players.length >= 3;
  const canStart =
    enough && (!offer || me.wonder) && !unready.length;
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  const picker = drafting ? esc(s.players[s.drafting[0]].name) : "";
  const prompt = gathering
    ? canStart
      ? "Ready to start"
      : !enough
        ? "Waiting for players"
        : `${s.players.length - unready.length} of ${s.players.length} ready`
    : !draft
      ? "Choose your Wonder"
      : choose
        ? me.wonder
          ? "You keep " + esc(cityName(me.wonder))
          : "Keep one of these Wonders"
        : me.wonder
          ? "You have " + esc(cityName(me.wonder))
          : picker + " is choosing a Wonder";
  const ahead = s.players.filter((p, i) => i < s.me && !p.bot && !p.wonder);
  const sidesNote =
    s.sides === "free"
      ? "Everyone chooses Day or Night after getting a Wonder."
      : `Everyone plays the ${day(s.sides)} side.`;
  const note = gathering
    ? ""
    : offer
      ? "Only you see these Wonders. Your pick stays private until setup."
      : !draft
        ? "Compare both sides before choosing, or leave your Wonder on Random."
        : choose
          ? me.wonder
            ? "Select another one to change your mind. This is possible until everyone has chosen."
            : "Only you see these Wonders. Select one to see both sides before you keep it." +
              (s.together
                ? ""
                : " There are fewer than two Wonders for each player, so you choose in turn. With more expansions everyone chooses at the same time.")
          : me.wonder
            ? picker + " is choosing now. " + sidesNote
            : ahead.length > 1
              ? `${ahead.length} players choose before you. You will see three Wonders.`
              : "You choose next. You will see three Wonders.";
  const seatLine = (p, i) =>
    offer && i !== s.me
      ? "Choosing in secret"
      : p.wonder || !(draft || offer)
        ? esc(cityName(p.wonder))
        : offer
          ? "Choose a Wonder"
          : p.bot
            ? "Gets a leftover Wonder"
            : s.together && i !== s.me && !s.drafting.includes(i)
              ? "Choosing in secret"
              : "No Wonder yet";
  const wait = drafting
    ? "Play begins after the last pick."
    : s.teams && !enough
      ? "Teams need 4 or 6 players."
    : s.players.length < 3
      ? host
        ? "Invite friends or add bots to reach three players."
        : "The game needs at least three players."
      : offer && !me.wonder
        ? "Pick a Wonder to continue."
        : unready.length
          ? "Not ready yet: " + unready.map((p) => esc(p.name)).join(", ")
          : host
            ? ""
            : "Waiting for " + esc(s.players[0].name) + " to start.";
  const status = (p, i) =>
    drafting && !p.bot
      ? s.drafting.includes(i)
        ? "Choosing…"
        : p.wonder || s.together
          ? "✓ Done"
          : "Waiting"
      : i === 0
        ? "Host"
        : p.bot
          ? botControl(p, i, host && !drafting)
          : p.agent
            ? s.waiting.includes(i) ? "AI · Choosing…" : "AI agent"
            : p.ready
              ? "Ready"
              : "Not ready";
  return `<div class="bar"><div><h2>${esc(s.title)}</h2></div>
 <div class="code"><small>Room code</small><strong>${s.code}</strong>${btn(local ? "How to share" : "Copy link", "copy")}</div></div>
 ${roomOptions(s)}
 <div class="lobbyGrid ${drafting || (offer && !me.wonder) ? "choosing" : ""}"><section>${gathering ? "" : `<header class="room-prompt"><h3>${prompt}</h3>${note && `<p>${note}</p>`}</header>`}
 ${gathering ? beforeStart(s) : choose ? wonderOffer(s, me) : draftProgress(s, me)}</section>
 <aside><div class="bar"><h3>Players · ${s.players.length}/${s.capacity}</h3>${host && !drafting ? `<div class="add-seats">${btn("+ Bot", "bot", "", s.players.length >= s.capacity)}${btn("+ AI agent", "inviteAgent", "", s.players.length >= s.capacity)}</div>` : ""}</div>
 ${map(s.players, (p, i) => `${s.teams && i % 2 === 0 ? `<h4 class="team-name">Team ${i / 2 + 1}</h4>` : ""}<div class="row">${avatar(p.avatar)}<div><b>${esc(p.name)}${i === s.me ? " (you)" : ""}</b>${socialLinks(p.links, p.name)}${gathering ? "" : `<div>${seatLine(p, i)}</div>`}</div><span>${status(p, i)}</span>${pingButton(s, i)}${host && s.teams && !drafting && i > 1 ? `<button type="button" class="clear" data-cmd="up:${i}" title="Move ${esc(p.name)} up one seat" aria-label="Move ${esc(p.name)} up one seat">↑</button>` : ""}${host && i ? `<button type="button" class="clear" data-cmd="remove:${i}" title="Remove ${esc(p.name)}" aria-label="Remove ${esc(p.name)}">×</button>` : ""}</div>`)}
 ${wait && `<p>${wait}</p>`}
 ${host && !drafting && (s.teams || s.seating === "fixed") && s.players.length > 2 ? btn(s.teams ? "Shuffle teams" : "Shuffle seats", "shuffle", "wide subtle") : ""}
 ${drafting ? "" : host ? btn("Start game", "start", "primary wide", !canStart) : btn(me.ready ? "Cancel ready" : "Ready to play", "ready", "primary wide", offer && !me.wonder)}
 ${btn(host ? "Close room" : "Leave room", "leaveRoom", "wide subtle")}</aside></div>`;
}
// While people get ready: who sits where, what comes next and the Wonders in play.
function beforeStart(s) {
  const n = s.players.length,
    pool = Object.keys(s.wonders),
    people = s.players.filter((p) => !p.bot).length,
    dealt = Math.min(3, Math.floor(pool.length / people));
  const drawn = s.seating === "random";
  const partner = mateOf(s, s.me);
  const place = (k) => (k === 0 ? "You" : (s.me + k) % n === partner ? "Your partner" : drawn ? "" : k === 1 ? "Your left" : k === n - 1 ? "Your right" : "");
  // You sit at the bottom, and the seat to your left follows clockwise.
  const seats = s.players.map((_, k) => {
    const i = (s.me + k) % n,
      p = s.players[i],
      turn = ((90 + (360 * k) / n) * Math.PI) / 180;
    return `<li class="${i && !p.ready ? "" : "ready"}" style="left:${50 + 38 * Math.cos(turn)}%;top:${50 + 34 * Math.sin(turn)}%">${avatar(p.avatar ?? i)}<b>${esc(p.name)}</b><small>${place(k)}</small></li>`;
  });
  const steps = [
    drawn && (s.teams ? "Teams are seated at random. Partners stay together." : "Seats are drawn at random."),
    s.mode === "random"
      ? "Everyone is dealt a random Wonder."
      : dealt > 1
        ? `Everyone is dealt ${dealt} Wonders and keeps one, all at the same time.`
        : "In turn, everyone is dealt three Wonders and keeps one.",
    s.sides === "free" && "Everyone chooses the Day or Night side.",
    s.expansions.includes("leaders") && "Everyone drafts four Leaders.",
    `Age I starts with ${handSize(s.expansions)} cards each.`,
  ].filter(Boolean);
  return `<div class="before-start"><div class="seats-ahead"><h4>Seats</h4><div><span>${drawn ? "Drawn at the start" : "Cards go left, then right, then left"}</span><ul>${seats.join("")}</ul></div><p>${s.teams ? "You trade with both neighbors, but never fight your partner." : n > 2 ? "You trade and fight with the neighbors on your left and right." : "You trade and fight with your two neighbors."}</p></div>
 <div class="next-steps"><h4>What happens next</h4><ol>${map(steps, (t) => `<li>${t}</li>`)}</ol>${btn("Card guide", "catalog")}</div></div>
 <h4>${pool.length} Wonders in this game</h4><div class="wonder-pool">${map(pool, (w, k) => `<button type="button" data-cmd="compare:${k}" title="Compare the sides of ${esc(cityName(w))}" ${sceneryStyle(w)}><span>${esc(cityName(w))}</span></button>`)}</div>`;
}
// The Model Context Protocol mark, from docs/favicon.svg in its MIT and Apache-2.0 licensed repository.
const mcpMark =
  '<svg class="brand" role="img" aria-label="MCP" viewBox="14 8 146 164" fill="none" stroke="currentColor" stroke-width="11.0667" stroke-linecap="round"><title>MCP</title><path d="M23.6 85.25 86.2 22.65c8.65-8.64 22.66-8.64 31.3 0 8.65 8.64 8.65 22.66 0 31.3L70.23 101.23M70.88 100.58 117.5 53.95c8.65-8.64 22.66-8.64 31.31 0l.32.33c8.65 8.64 8.65 22.66 0 31.3L92.51 142.2c-2.88 2.88-2.88 7.55 0 10.43l11.63 11.63M101.85 38.3 55.55 84.6c-8.64 8.65-8.64 22.66 0 31.3 8.65 8.65 22.66 8.65 31.3 0l46.3-46.3"/></svg>';
function agentPanel(s) {
  const timed = ["blitz", "normal"].includes(s.pace);
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  const origin = esc(location.origin);
  modal(`<div class="invite-agent">
 <h2>Invite an agent</h2>
 <p>${local ? "Send this to an agent on this computer that can make HTTP requests." : "Send this to an agent that can make HTTP requests to this server."}</p>
 <blockquote id="agent-message">Play 7 Wonders with us. Join room ${s.code} and play until the game ends.${s.locked ? " Ask me privately for the room password." : ""} Read the guide first at ${origin}/agent.md</blockquote>
 ${btn("Copy message", "copyText:agent-message", "primary wide")}
 ${timed ? "<p>For slower agents, set the turn timer to Slow or No timer.</p>" : ""}
 <details><summary>Run the Python player</summary>
 <p><a href="play_agent.py" download>Download the player</a> and run this command in its folder with Python 3.11 or later. Lyra plays one game without a model or API key.</p>
 <blockquote id="agent-python"><code>python3 play_agent.py '${origin}/#${s.code}'${s.locked ? " --locked" : ""}</code></blockquote>
 ${btn("Copy command", "copyText:agent-python")}</details>
 <details><summary>Connect through ${mcpMark}</summary><p>Use <code>${origin}/mcp</code> as the MCP address in your client. In Claude Code, run this command once.</p><blockquote id="agent-mcp"><code>claude mcp add --transport http seven-wonders ${origin}/mcp</code></blockquote>${btn("Copy command", "copyText:agent-mcp")}</details>
 <details><summary>Let agents play without you</summary><p>An agent can start its own game against bots or other agents. You cannot watch that game. Send it this message.</p><blockquote id="agent-alone">Read ${origin}/agent.md, open your own 7 Wonders table against bots and play until the game is over.</blockquote>${btn("Copy message", "copyText:agent-alone")}</details></div>`);
}
async function copyText(text, button) {
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied";
  } catch {
    notify("Select the text and copy it.");
  }
}
// Show the whole board before asking for a draft pick.
function offerPanel(i) {
  const w = Object.keys(state.wonders)[i];
  modal(`<div class="keep-wonder"><h2>${esc(w)}</h2><p>${state.together ? "You can change your mind until everyone has chosen." : "You cannot change Wonder after this."}</p>
 ${compareBoards(state, w)}
 ${btn("Keep " + esc(cityName(w)), "keep:" + i, "primary wide")}</div>`);
}
const types = {
  brown: "Raw material",
  grey: "Manufactured good",
  blue: "Civilian",
  yellow: "Commercial",
  red: "Military",
  green: "Science",
  purple: "Guild",
  black: "City",
  white: "Leader",
};
const automatic = (p) => p.bot || p.away;
const tipSeen = () => localStorage.getItem("table-tip") === "seen";
const firstTip = `<div class="tip"><span><b>How a turn works.</b> Everyone picks one card at the same time, then passes the rest on. The label under a card shows its price, or in red what you still need. Select a card to see what it does.</span>${btn("Got it", "tip")}</div>`;
const controlButton = (symbol, label, cmd, name = label) =>
  `<button type="button" data-cmd="${cmd}" aria-label="${name}">${icon(symbol)}<span>${label}</span></button>`;
function tableControls(s) {
  const buttons = [];
  if (s.watching) {
    // Someone without a seat cannot talk at the table.
  } else if (!s.solo) {
    buttons.push(controlButton("react", "React", "reactMenu"), controlButton("chat", "Chat", "roomChat"));
  } else if (s.suggestion != null) {
    buttons.push(s.coach ? controlButton("sun", "Coach", "coach") : controlButton("sun", "Hint", "hint"));
  }
  buttons.push(controlButton("history", "Log", "history"));
  if (s.phase === "playing") buttons.push(controlButton("score", "Scores", "scoreNow"));
  buttons.push(controlButton("library", "Guide", "catalog", "Card guide"));
  if (s.watching) buttons.push(controlButton("logout", "Stop", "nav:lobby", "Stop watching"));
  else if (s.phase === "playing") {
    if (s.shown) buttons.push(controlButton("profile", "Partner", "partner"));
    if (s.reserve.length) buttons.push(controlButton("ranks", "Leaders", "reserve"));
    buttons.push(controlButton("logout", s.solo ? "End" : "Leave", "leaveRoom", s.solo ? "End this practice game" : "Leave"));
  }
  return `<div class="table-controls">${buttons.join("")}</div>`;
}
const nextStage = (c) => {
  const next = c.board.stages.find((st) => !st.built);
  return next
    ? `<span class="next-stage">Next stage ${[...new Set(stageForms(next).map((f) => f.cost))].map(stageSymbols).join(" or ")}</span>`
    : "";
};
const seatTag = (s, i) => {
  const p = s.players[i];
  return p.bot ? " · Bot" : p.away ? " · Bot playing" : p.agent ? " · AI" : "";
};
// Who is still deciding, on every player's tile.
const turnMark = (s, i) =>
  s.phase !== "playing" || !s.acting.includes(i) || automatic(s.players[i])
    ? ""
    : s.waiting.includes(i)
      ? '<span class="turn-mark" title="Still choosing">Choosing…</span>'
      : '<span class="turn-mark done" title="Has chosen">✓ Done</span>';
// Edifice, the Tower of Babel and your shipyard in one line. Each opens a page with everything about it.
function expansionRow(s) {
  const parts = [projectChips(s), towerChip(s), shipyardChip(s)].join("");
  return parts ? `<div class="expansions">${parts}</div>` : "";
}
// Your own numbers belong to your city, not to the row of opponents.
function myBar(s, c) {
  return `<button type="button" class="my-city mine" data-cmd="city:${s.me}" title="${isYou(s, s.me) ? "Your city" : esc(c.name)}">${reaction(s, s.me)}${avatar(s.players[s.me].avatar ?? s.me)}<span><small>${isYou(s, s.me) ? "Your city" : esc(c.name)}</small><strong>${esc(cityName(c.wonder))} · ${c.score_breakdown.total} VP</strong></span>${stats(c, s.phase !== "finished")}${resources(c)}<span class="stage-count">▰ ${c.stages_built}/${c.board.stages.length} stages</span><span class="more">Points ›</span></button>`;
}
// Where the game stands: the Age, the turn, and who gets your cards next.
function turnHead(s) {
  const tiles = s.decision === "tile",
    draft = s.decision === "draft" || tiles,
    done = s.phase === "finished",
    turns = tiles ? 2 : draft ? 4 : handSize(s.expansions) - 1,
    last = s.turn >= turns;
  const side = (draft ? tiles || s.draft_direction === "right" : s.age === 2) ? "right" : "left";
  const next = s.players[seatOn(s, side)];
  const title = done
    ? "Game over"
    : draft
      ? tiles
        ? "Tile draft"
        : "Leader draft"
      : `Age ${names[s.age]}`;
  const step = draft
    ? `Pick ${s.turn} of ${turns}`
    : s.decision === "play"
      ? `Turn ${s.turn} of ${turns}`
      : s.decision === "penalty"
        ? "Edifice penalty"
        : promptText[s.decision];
  const counted = draft || s.decision === "play";
  const pips = map(
    Array.from({ length: turns }),
    (_, k) => `<i class="${k + 1 < s.turn ? "past" : k + 1 === s.turn ? "now" : ""}"></i>`,
  );
  return `<div class="turn-head">${done ? "" : `<span class="age-seal age-${draft ? 0 : s.age}" aria-hidden="true">${draft ? icon(tiles ? "library" : "ranks") : names[s.age]}</span>`}
 <div><h2>${title}${done ? "" : ` <span class="step">${step}</span>`}</h2>
 ${done || !counted ? "" : `<div class="turn-line"><span class="pips" aria-hidden="true">${pips}</span>${last ? `<span class="passing">${draft ? "Last pick" : s.age === 3 ? "Last turn of the game" : "Last turn of this Age"}</span>` : `<span class="passing ${side}">${side === "left" ? "<b>←</b>" : ""}<span>${s.watching ? "Cards go" : "You pass"} ${side} to ${avatar(next.avatar ?? seatOn(s, side))} ${esc(next.name)}</span>${side === "right" ? "<b>→</b>" : ""}</span>`}${s.discard_size ? `<span class="discards" title="Everyone sees how many cards are in the discard pile, but not which ones."><i class="card-back" aria-hidden="true"></i><span>Discard pile</span> ${s.discard_size}</span>` : ""}</div>`}
 ${s.solo ? "" : `<small><span class="room-title">${esc(s.title)} · </span>Room ${s.code}${s.watchers?.length ? ` · <span title="${esc(s.watchers.join(", "))}">${s.watchers.length} watching</span>` : ""}${s.round > 1 ? ` · ${ordinal(s.round)} game here` : ""}</small>`}</div></div>`;
}
function game(s, previous) {
  let me = s.cities[s.me],
    done = s.phase === "finished",
    picked = s.actions[s.pick],
    n = s.cities.length;
  // The others in table order, from your left neighbor's side to your right one's.
  const seats = s.cities
    .map((_, k) => (s.me + Math.floor(n / 2) - k + n) % n)
    .filter((i) => i !== s.me);
  const nearness = (i) => {
    const left = (i - s.me + n) % n;
    return left <= n / 2 ? Math.max(0, 2 * left - 1) : 2 * (n - left);
  };
  const watched = `<section class="watching"><b>Watching</b>${map(s.players, (p, i) => `<button type="button" data-cmd="watchSeat:${i}" aria-pressed="${i === s.me}">${avatar(p.avatar ?? i)}${esc(p.name)}${turnMark(s, i)}</button>`)}<p>Hands stay secret until cards are played.</p></section>`;
  // A one-off decision goes above your city, where it is seen without scrolling.
  const yourTurn = `<div class="bar"><h3>${picked ? (["loss", "victory", "choice", "tile"].includes(s.decision) || picked.tokens ? "Decision" : esc(picked.name)) + " chosen" : s.extra_card ? "Choose the first card · You’ll play the other next" : s.decision === "loss" && s.actions.length ? `You lose ${coinCount(s.actions[0].value + s.actions[0].debt)}` : s.actions.length ? promptText[s.decision] : "Nothing to choose this time"}</h3>${turnStatus(s)}${s.waiting.includes(s.me) ? "" : waitingFor(s)}
 ${freezeButton(s)}${picked ? btn("Undo choice", "undo") : `<span class="purse">${s.hand.length ? nextStage(me) : ""}</span>`}</div>
 ${isSpecialDecision(s) ? `<div class="why"><p>${decisionNote(s)}</p>${picked ? "" : skipButton(s)}</div>` : ""}
 ${s.actions.length && s.decision === "choice" ? ({ fleet: fleetChoices, island: islandChoices, give: islandChoices, take: islandChoices }[s.question] || answerButtons)(s) : ""}
 ${s.actions.length && s.decision === "tile" ? tileChoices(s) : ""}
 ${s.actions.length && (["loss", "victory"].includes(s.decision) || s.actions[0].tokens) ? lossChoice(s) : ""}
 <div class="hand${s.decision === "discard_build" ? " discard-options" : ""}" style="--hand-size:${Math.max(handSize(s.expansions), 7)}">${map(
   s.hand,
   (name, i) =>
     card(
       name,
       "card:" + i,
       s.actions.some(
         (a) => a.name === name && ["build", "free", "penalty"].includes(a.kind),
       ),
       s,
       picked?.name === name && s.hand.indexOf(name) === i,
     ),
 )}</div>`;
  const others = `<div class="cities${n > 5 ? " many" : ""}${n === 3 ? " only-near" : ""}${n === 4 ? " one-far" : ""}" role="group" aria-label="Other players" style="--seats:${n - 1};--far:${n - 3}">${map(
   seats.map((i) => [s.cities[i], i]),
   ([
     c,
     i,
   ]) => `<div class="city-seat ${sideOf(s, i) ? "near" : ""}" style="--near:${nearness(i)}"><button class="city" data-cmd="city:${i}" ${sceneryStyle(c.wonder)}>
 ${reaction(s, i)}<div class="seat-strip">${avatar(s.players[i].avatar ?? i)}<small>${i === mateOf(s, s.me) ? "Partner" : i === (s.me + 1) % n ? "Left" : i === (s.me + n - 1) % n ? "Right" : cityName(c.wonder)}${seatTag(s, i)}</small>
 <strong>${esc(c.name)}</strong> <span>${c.score_breakdown.total} VP</span>${turnMark(s, i)}</div>${stats(c, !done)}<div class="res">${resources(c, true)}</div>${miniStacks(s, c)}</button>${previewCity(s, c)}</div>`,
 )}</div>`;
  // Around the table: the players across from you on top, your neighbors at the sides, your city below.
  return `${done ? "" : others}<div class="bar top">${turnHead(s)}${tableControls(s)}</div>
 ${s.decision === "play" && s.age === 1 && s.turn === 1 && !tipSeen() ? firstTip : ""}
 ${done ? standings(s) : `<div class="rivals">${neighborPanel(s, "left")}${neighborPanel(s, "right")}</div>`}
 ${done ? projectRow(s) + others : expansionRow(s)}
 ${lastTurn(s)}
 ${myBar(s, me)}
 ${cityView(s, me, previous)}
 ${s.watching ? watched : done ? "" : yourTurn}`;
}
function city(i) {
  const s = state,
    c = s.cities[i],
    n = s.cities.length,
    side = sideOf(s, i);
  // Seats in table order, so the arrows walk around the table from your left.
  const seats = s.cities.map((_, k) => (s.me + k) % n);
  const place = (j) =>
    isYou(s, j) ? "You" : ({ left: "Left", right: "Right" }[sideOf(s, j)] || "") + (j === mateOf(s, s.me) ? " · Partner" : "");
  modal(`<div class="review-city" data-seat="${i}"><div class="seat-tabs">${map(seats, (j) => `<button type="button" data-cmd="city:${j}" class="${j === i ? "selected" : ""}" aria-pressed="${j === i}">${avatar(s.players[j].avatar ?? j)}<span>${esc(s.cities[j].name)}<small>${place(j)}</small></span></button>`)}</div>
 <h3>${esc(cityName(c.wonder))} · ${c.score_breakdown.total} VP</h3>${side && s.phase === "playing" ? `<div class="versus">${conflictTag(s, i)}${market(s, i)}</div>` : ""}${s.shown && i === s.partner ? partnerCards(s) : ""}${shipyardRow(s, i)}${cityView(s, c)}${citySummary(c)}</div>`);
}
// Partners may look at each other's hands and Leaders at any time.
function partnerCards(s) {
  const row = (title, cards) => (cards.length ? `<h4>${title}</h4><div class="hand">${map(cards, (n) => card(n, "info"))}</div>` : "");
  return row("In hand", s.shown.hand) + row("Leaders in reserve", s.shown.reserve) || "<p>No cards to show right now.</p>";
}
// Esteban: the next pick also keeps every hand where it is.
let freezing = false;
const freezeButton = (s) =>
  s.can_freeze
    ? `<button type="button" class="freeze" data-cmd="freeze" aria-pressed="${freezing}" title="Once per game, nobody passes and everyone plays the next card from the same hand">${freezing ? "✓ Hands stay" : "Freeze passing"}</button>`
    : "";
function practiceHint(s, move) {
  const name = esc(move.name);
  if (move.sail) return `Use ${name} ${move.cost ? `and pay ${count(move.cost, "coin")} in all` : "for free"} to move the ${move.sail} fleet too: ${spaceText(move.sail, s.cities[s.me].shipyard.fleets[move.sail] + 1)}.`;
  if (move.kind === "discard")
    return `Discard ${name} for 3 coins. Every 3 coins left at the end score 1 point.`;
  if (move.kind === "wonder")
    return `Bury ${name} under your Wonder. You can afford stage ${move.stage} even though you can’t build the card.`;
  if (!["build", "free"].includes(move.kind)) return `${esc(move.detail) || name}.`;
  const gain = s.outlook[move.name] || {};
  const price = move.cost ? "for " + count(move.cost, "coin") : "for free";
  const benefits = [];
  if (gain.points > 0) benefits.push(count(gain.points, "projected point"));
  if (gain.shields) benefits.push(count(gain.shields, "shield"));
  if (gain.coins) benefits.push(count(gain.coins, "coin"));
  const advice = `Build ${name} ${price}.`;
  if (benefits.length) return advice + " It adds " + benefits.join(" and ") + ".";
  if (["brown", "grey"].includes(s.cards[move.name].color))
    return advice + " You can use its resources every turn from now on.";
  return advice;
}
// The trained network's view of a practice game: your chance to win and the moves it would make.
function coachPanel(s) {
  const percent = (part) => Math.round(100 * part) + "%";
  const verb = { draft: "Keep", tower: "Lay", discard: "Sell", wonder: "Bury", skip: "Skip", free: "Build", build: ["recruit", "leader_build"].includes(s.decision) ? "Recruit" : "Build" };
  modal(`<div class="coach"><h2>${icon("sun")}Coach</h2>
 <p class="coach-chance"><b>${percent(s.coach.chance)}</b> chance to win from here <small>against players as good as the Expert. An equal share is ${percent(1 / s.cities.length)}.</small></p>
 <h3>What the Expert would do</h3>
 <ol>${map(s.coach.moves, ({ index, share }) => {
   const move = s.actions[index];
   const action = move.kind === "skip" ? "Skip" : `${verb[s.decision === "draft" ? "draft" : move.kind] || "Choose"} ${esc(move.name)}`;
   return `<li><button type="button" data-cmd="coachMove:${index}"><b>${action}</b><span class="coach-share" style="--share:${percent(share)}">${percent(share)}</span>
 ${s.decision === "draft" || move.kind === "skip" ? "" : `<small>${practiceHint(s, move)}</small>`}</button></li>`;
 })}</ol>
 <p class="muted">The bars show how sure it is of each move. Select one to look at the card. The coach only helps in practice games.</p></div>`);
}
function play(i, suggestion) {
  let s = state,
    n = s.hand[i];
  const build =
    {
      draft: "Keep",
      recruit: "Recruit",
      leader_build: "Recruit",
      entomb_leader: "Bury",
      copy_leader: "Copy",
    }[s.decision] || "Build";
  const browse = s.hand.length > 1 ? `<nav class="hand-switch" data-index="${i}" aria-label="Browse cards">
    <button data-cmd="browse:-1" aria-label="Previous card" aria-describedby="card-position">←</button>
    <span id="card-position"><span class="sr">${esc(n)}. </span>Card ${i + 1} of ${s.hand.length}</span>
    <button data-cmd="browse:1" aria-label="Next card" aria-describedby="card-position">→</button></nav>` : "";
  const hint = suggestion ? `<div class="practice-hint"><b>${s.coach ? "Coach" : "Bot’s pick"}</b> ${practiceHint(s, suggestion)}</div>` : "";
  speak(n);
  modal(`${browse}${hint}<div class="play">${card(n, "info")}<div class="play-info">${details(n)}${valueNow(s, n)}</div><div class="play-actions"><div class="play-head"><h3>${s.pick == null ? "Choose action" : s.actions[s.pick].name === n ? "Your choice" : "Choose this instead"}</h3><span>You have ${coinCount(s.cities[s.me].coins)}</span></div>
 ${cardActions(s, n, build)}${skipButton(s)}</div></div>`);
}
document.addEventListener("click", async (e) => {
  let el = e.target.closest("[data-cmd]");
  if (!el || busy) return;
  let [cmd, arg] = el.dataset.cmd.split(":"),
    s = el.closest("#replay") ? replayTable() : state,
    me = s?.players[s.me];
  switch (cmd) {
    case "releases":
      return showReleases();
    case "loginTab":
      return signUp();
    case "signupTab":
      return signUp(true);
    case "nav":
      if (arg === "logout") return api("logout");
      if (arg === "sound") return soundPanel();
      go(arg);
      return refresh();
    case "refresh":
      return refresh();
    case "filter":
      filter = arg;
      for (const tab of document.querySelectorAll('[data-cmd^="filter:"]')) {
        tab.classList.toggle("selected", tab === el);
        tab.setAttribute("aria-pressed", tab === el);
      }
      roomList();
      return refresh();
    case "deleteRoom":
      return manageGame("delete", arg);
    case "restoreRoom":
      return manageGame("restore", arg);
    case "purgeRoom":
      return manageGame("purge", arg);
    case "cancelManage":
      return dialog.close();
    case "open":
      return api("inspect", { code: arg });
    case "chatWith":
      return openChat(arg ? teamCode(state) : state.code);
    case "closeChat":
      chat.hidden = true;
      return;
    case "watchSeat":
      return watchGame(state.code, watchPassword, Number(arg));
    case "leaveRoom":
      if (s.solo && s.phase !== "finished")
        return modal(
          `<div class="ask"><h2>End this practice game?</h2><p>You cannot come back to it.</p><div class="actions">${btn("Keep playing", "closePanel")}${btn("End game", "leave", "primary")}</div></div>`,
        );
      if (atTable())
        return modal(
          "<h2>Leave this game?</h2><p>A bot plays for you from here. To take your seat back, open the game again from the lobby.</p>" +
            btn("Leave game", "leave", "primary"),
        );
      if (s.me === 0)
        return modal(
          "<h2>Close this room?</h2><p>The game will end for everyone.</p>" +
            btn("Close room", "leave", "primary"),
        );
      if (s.drafting != null)
        return modal(
          "<h2>Leave this draft?</h2><p>The other players will have to draft again.</p>" +
            btn("Leave room", "leave", "primary"),
        );
      return api("leave");
    case "copy":
      if (["localhost", "127.0.0.1"].includes(location.hostname))
        return modal(
          "<h3>Play on your home network</h3><p>This address only works on this computer. For Docker, set GAME_BIND to your computer’s Wi-Fi IPv4 address in .env and run docker compose up -d again. For the Mac launcher, use Host on Wi-Fi.command. Everyone should open the same Wi-Fi address and port, then join with the room code.</p>",
        );
      try {
        await navigator.clipboard.writeText(location.href);
        notify("Room link copied");
      } catch {
        modal(
          "<h3>Share this link</h3><p>" +
            esc(location.href) +
            "</p>",
        );
      }
      return;
    case "keep":
      return api("seat", { wonder: Object.keys(s.wonders)[arg] });
    case "settings":
      return changeSettings(s);
    case "closePanel":
      return dialog.close();
    case "shuffle":
      return api("shuffle");
    case "wonder":
      if (s.mode === "draft") return offerPanel(arg - 1);
      return api("seat", { wonder: ["", ...Object.keys(s.wonders)][arg] });
    case "compare":
      return previewWonder(arg);
    case "side":
      return api("side", { wonder: me.wonder, side: arg });
    case "ready":
      return api("ready", { ready: !me.ready });
    case "remove":
      return api("remove", { seat: +arg, name: s.players[arg].name });
    case "up":
      return api("up", { seat: +arg, name: s.players[arg].name });
    case "freeze":
      freezing = !freezing;
      if (s.pick != null) return api("pick", { index: s.pick + freezing * s.actions.length });
      el.outerHTML = freezeButton(s);
      return main.querySelector('[data-cmd="freeze"]').focus();
    case "partner":
      return modal(`<h2>${esc(s.players[s.partner].name)}’s cards</h2>${partnerCards(s)}`);
    case "pick":
      return api("pick", { index: +arg + freezing * s.actions.length });
    case "lossPlan": {
      lossPlan = { step: s.step, debt: +arg };
      const box = main.querySelector(".loss"),
        at = [...box.querySelectorAll(".loss-tokens button")].indexOf(document.activeElement);
      box.outerHTML = lossChoice(s);
      main.querySelectorAll(".loss-tokens button")[at]?.focus();
      return;
    }
    case "who":
      return showWho(!whoOpen);
    case "ping":
      return api("ping", { seat: +arg });
    case "card":
      return play(+arg);
    case "practice":
      return startPractice();
    case "coach":
      return coachPanel(s);
    case "coachMove": {
      const move = s.actions[+arg];
      const at = s.hand.indexOf(move.name);
      return at < 0 ? dialog.close() : play(at, move);
    }
    case "hint": {
      const move = s.actions[s.suggestion];
      return play(s.hand.indexOf(move.name), move);
    }
    case "browse": {
      const index = +el.closest(".hand-switch").dataset.index;
      play((index + +arg + s.hand.length) % s.hand.length);
      return dialog.querySelector(`[data-cmd="browse:${arg}"]`).focus({ preventScroll: true });
    }
    case "built": {
      const [seat, index] = arg.split(",").map(Number);
      const name = s.cities[seat]?.cards[index];
      if (name)
        modal(
          `<div class="play">${card(name, "info", true, s)}<div class="play-info"><small>${s === state && isYou(s, seat) ? "Your city" : esc(s.cities[seat].name)}</small>${details(name, s, s === state ? countsNow(s, s.cities[seat], name) : "")}</div></div>`,
        );
      return;
    }
    case "board":
      return inspectBoard(arg, s);
    case "city":
      return city(+arg);
    case "reserve":
      return modal(
        `<h2>Leaders in reserve</h2><div class="hand">${map(s.reserve, (n) => card(n, "info"))}</div>`,
      );
    case "roomChat":
      return $("#talk").click();
    case "catalog":
      return openGuide();
    case "review":
    case "replay": {
      const [room, rnd] = arg.split(",");
      const { code, round, title } = hub.records.find((r) => r.code === room && r.round === +rnd);
      return api("review", { code, round, about: { code, round, title }, replay: cmd === "replay" });
    }
    case "replayLog":
      return s ? openReplay(s, s) : openReplay(archivedLog, archivedLog.about);
    case "saveLog":
      return saveLog(s ? { g: s, about: s } : { g: archivedLog, about: archivedLog.about });
    case "replaySave":
      return saveLog(replay);
    case "replayClose":
      return closeReplay();
    case "replayGo":
      return replayGo(arg);
    case "replayAge":
      pauseReplay();
      return showFrame(replay.frames.findIndex((f) => f.age === +arg));
    case "replaySeat":
      replay.seat = +arg;
      return showFrame(replay.at);
    case "history":
      return historyPanel(s);
    case "logAge":
      return renderLog(s || archivedLog, arg);
    case "logWho":
      return renderLog(s || archivedLog, null, arg);
    case "logClose":
      $("#game-log").hidden = true;
      return;
    case "editProfile":
      return editProfile();
    case "shipyard":
      return shipyardPanel(s, +arg);
    case "island":
      return islandPanel(arg);
    case "tower":
      return towerPanel(s);
    case "closeRoom": {
      const r = hub.rooms.find((r) => r.code === arg);
      return modal(
        `<h2>Close ${esc(r.title)}?</h2><p>${r.status === "playing" ? "This game is in progress. It ends without a result" : "Everyone in it goes back to the lobby"}, and the room cannot be reopened.</p>${btn("Close room", "closeNow:" + arg, "primary")}`,
      );
    }
    case "closeNow":
      dialog.close();
      return api("close", { code: arg });
    case "resetRanks":
      return modal(
        `<h2>Reset the leaderboard?</h2><p>Everyone starts again from zero. Finished games stay in the match history, and you can count them again later.</p>${btn("Reset leaderboard", "resetRanksNow", "primary")}`,
      );
    case "resetRanksNow":
      return api("ranks");
    case "allRanks":
      return api("ranks", { undo: true });
    case "inviteAgent":
      return agentPanel(s);
    case "copyText":
      return copyText($("#" + arg).textContent, el);
    case "scoreNow":
      return scorePanel(s);
    case "project":
      return projectPanel(s, +arg);
    case "film":
      return playFilm(arg);
    case "chapter":
      return $("#rules-" + arg).scrollIntoView({ behavior: "smooth" });
    case "preset":
      return usePreset(arg);
    case "password":
      return changePassword();
    case "tip":
      localStorage.setItem("table-tip", "seen");
      el.closest(".tip").remove();
      return fitBoard();
    case "reactMenu":
      return modal(
        `<h3>Send a reaction</h3><div class="reactions">${map(reactions, (emoji, j) => btn(emoji, "react:" + j))}</div>`,
      );
    case "react":
      dialog.close();
      return api("react", { symbol: reactions[arg] });
    default:
      return api(cmd);
  }
});
// Ask for the next change at the table. The answer comes as soon as there is one.
function watch() {
  // After a lost connection, an answer without a wait shows right away that it is back.
  const wait = fail ? 0 : holdFor;
  if (state?.watching) api("watch", { wait, seat: state.me, password: watchPassword }, true);
  else if (state) api("sync", { wait }, true);
}
api("directory");
let pollTimer;
function poll() {
  clearTimeout(pollTimer);
  if (state) watch();
  else if (page !== "auth") api("directory", {}, true);
  if (!chat.hidden && !document.hidden) messages();
  const interval = state && !state.solo ? 1500 : 4000;
  pollTimer = setTimeout(poll, document.hidden ? 10000 : interval);
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    polling = false;
    poll();
  }
});
pollTimer = setTimeout(poll, 1500);
setInterval(() => state && !state.solo && !document.hidden && chat.hidden && checkUnread(), 5000);

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("dialog").open) $("#game-log").hidden = true;
  const tabs = $("dialog[open] .seat-tabs"),
    step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
  const browse = step && $(`dialog[open] [data-cmd="browse:${step}"]`);
  if (browse && !e.altKey && !e.ctrlKey && !e.metaKey) {
    e.preventDefault();
    browse.click();
  } else if (tabs && step) {
    const all = [...tabs.children],
      now = all.findIndex((t) => t.matches(".selected"));
    all.at((now + step) % all.length).click();
  }
});

function openGuide() {
  const filters = {
    all: "All cards",
    base: "Base game",
    leaders: "Leaders",
    cities: "Cities",
    boards: "Wonders",
    promos: "Promos",
    edifices: "Edifices",
    tiles: "Babel tiles",
    armada: "Armada",
    islands: "Islands",
    symbols: "Symbols",
  };
  modal(
    `<div id="guide"><h2>Card guide</h2><div class="guide-tools"><select aria-label="Show">${map(Object.entries(filters), ([k, v]) => `<option value="${k}">${v}</option>`)}</select><input type="search" aria-label="Find a card or Wonder" placeholder="Search by name, cost or effect"></div><p id="guide-count"></p><div id="guide-results"></div></div>`,
  );
  const field = $("#guide input"),
    select = $("#guide select"),
    results = $("#guide-results");
  function refresh() {
    const q = field.value.trim().toLowerCase(),
      group = select.value;
    const contains = (s) => s.toLowerCase().includes(q);
    let rows = [],
      unit = "cards";
    if (group === "boards") {
      unit = "Wonders";
      rows = Object.entries(catalogData.wonders)
        .filter(([w, b]) => contains(w + JSON.stringify(b)))
        .map(
          ([w, b]) =>
            `<div class="guide-board"><h3>${esc(w)}</h3>${compareBoards(catalogData, w)}</div>`,
        );
    } else if (group === "edifices") {
      unit = "Edifices";
      rows = catalogData.edifices
        .filter((p) => contains([p.name, ...p.reward, ...p.reward.map((l) => plain(l)), penaltyText(p.penalty)].join(" ")))
        .map(
          (p) =>
            `<div class="guide-card guide-project">${projectArt(p)}<div><small>Age ${names[p.age]} · Edifice</small><h3>${esc(p.name)}</h3>${projectFacts(p)}</div></div>`,
        );
    } else if (group === "islands") {
      unit = "islands";
      rows = Object.keys(catalogData.islands)
        .filter((n) => contains([n, ...catalogData.islands[n].text].join(" ")))
        .map((n) => `<div class="guide-card">${card(n, "info", true, islandView)}${details(n, islandView)}</div>`);
    } else if (group === "tiles") {
      unit = "tiles";
      rows = Object.keys(catalogData.tiles)
        .filter((n) => contains(tileText(n)))
        .map((n) => `<p class="guide-tile">${tileLine(n)}</p>`);
    } else if (group === "symbols") {
      unit = "symbols";
      const labels = {
        wood: "Wood",
        stone: "Stone",
        bricks: "Clay",
        ore: "Ore",
        glass: "Glass",
        linen: "Loom / cloth",
        paper: "Papyrus",
        coin: "Coin · Three remaining coins score one point.",
        vp: "Victory points",
        shield: "Shield · Compare strength with active neighbors.",
        tablet: "Tablet",
        gear: "Gear",
        compass: "Compass",
        "-1": "Defeat · Lose one point.",
        1: "Age I victory",
        3: "Age II victory",
        5: "Age III victory",
      };
      rows = Object.entries(labels)
        .filter(([k, v]) => contains(v))
        .map(([k, v]) => `<p>${piece(k)} ${esc(v)}</p>`);
      const powers = [
        "Any science",
        "Any raw material",
        "Any manufactured good",
        "Play the last card of each Age",
        "Build a discarded card for free",
        "Diplomacy",
        "Free first building each Age",
        "Free last building each Age",
        "copy a neighbour's green science symbol",
      ];
      rows.push(
        ...powers
          .filter(contains)
          .map((line) => `<p>${boardEffect(line)} ${esc(line)}</p>`),
      );
    } else {
      rows = Object.entries(catalogData.cards)
        .filter(
          ([n, c]) =>
            (group === "all" || group === c.expansion) &&
            contains(
              [
                n,
                types[c.color],
                c.group,
                ...c.text,
                ...cardLines(n, catalogData),
              ].join(" "),
            ),
        )
        .map(([n, c]) => {
          const deals = c.deals
            .map(
              (d) =>
                "Age " +
                names[d.age] +
                (d.players.length
                  ? " · " + d.players.map((k) => k + "+").join(" / ")
                  : " · Random pool"),
            )
            .join(" · ");
          return `<div class="guide-card">${card(n, "info", true, catalogData)}${details(n, catalogData, "", c.group || deals)}</div>`;
        });
    }
    $("#guide-count").textContent =
      rows.length +
      " " +
      unit +
      (unit === "cards"
        ? " · Each player threshold adds a copy."
        : unit === "symbols"
          ? " · Square each science count and add 7 per complete set."
          : "");
    results.className = "show-" + group;
    results.innerHTML = rows.join("") || "<p>No matches</p>";
  }
  field.oninput = refresh;
  select.onchange = () => {
    field.value = "";
    refresh();
  };
  refresh();
}
