// What every other script uses: finding elements, text, buttons, icons and dialogs.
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
// The way to learn the game: start with the base game and add one expansion at a time.
const steps = [
  ["Base game", []],
  ["Leaders", ["leaders"]],
  ["Leaders and Cities", ["leaders", "cities"]],
  ["All expansions", Object.keys(expand).slice(1)],
];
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
// `pages` holds the other tabs of the same box, and `parts` the pieces that take the height of the tallest tab.
// Everything then stays where it is when someone goes from tab to tab.
function modal(html, pages = [], parts = []) {
  hidePeek();
  delete dialog.dataset.edited;
  // Going to another tab of the same box keeps its height, so the tabs stay under the mouse.
  const article = $("article"),
    tabs = () => article.querySelector("nav, .seat-tabs")?.className,
    before = dialog.open && tabs(),
    height = article.offsetHeight;
  const tall = () => parts.map((part) => Math.ceil(article.querySelector(part)?.getBoundingClientRect().height || 0)),
    was = before && tall();
  if (!dialog.open) dialog.showModal();
  article.style.minHeight = "";
  const heights = [html, ...pages].map((page) => {
    article.innerHTML = page;
    return tall();
  });
  if (pages.length) article.innerHTML = html;
  const same = before && before === tabs();
  parts.forEach((part, k) => {
    const piece = article.querySelector(part);
    if (piece) piece.style.minHeight = Math.max(same ? was[k] : 0, ...heights.map((h) => h[k])) + "px";
  });
  if (same) article.style.minHeight = height + "px";
  dialog.scrollTop = 0;
}
// A ring shows where the keyboard is. Someone who points or taps does not need it.
addEventListener("pointerdown", () => (document.documentElement.dataset.pointer = ""), true);
addEventListener("keydown", () => delete document.documentElement.dataset.pointer, true);
$("#close").onclick = () => dialog.close();
dialog.addEventListener("close", () => $("#video")?.pause());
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
  more: "M3 10h4v4H3Zm7 0h4v4h-4Zm7 0h4v4h-4Z",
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
