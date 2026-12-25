// The Tower of Babel expansion: tiles that change the rules for everyone while they are visible.
const tileFaces = () => {
  const tax = `<b class="tax">−${piece("coin")}</b>`,
    gift = `<b class="gift">+${piece("coin")}</b>`,
    no = (what) => `<span class="struck">${what}</span>`,
    raw = map(["wood", "stone", "bricks", "ore"], (k) => piece(k, resourceName(k))),
    made = map(["glass", "linen", "paper"], (k) => piece(k, resourceName(k))),
    chain = '<svg class="chain-mark" viewBox="0 0 24 14" role="img" aria-label="Chain"><rect x="1.5" y="2.5" width="12" height="9" rx="4.5"/><rect x="10.5" y="2.5" width="12" height="9" rx="4.5"/></svg>',
    stage = '<i class="stage-mark">▲</i>',
    either = (...kinds) => kinds.map((k) => piece(k, resourceName(k))).join("/");
  return {
    1: swatch("red") + tax,
    2: swatch("red") + no(piece("stone", "resources")),
    3: no(`${swatch("brown")}<i>2</i>`),
    4: no(swatch("yellow")),
    5: swatch("blue") + gift,
    6: swatch("blue") + tax,
    7: `◀${chain}▶`,
    8: `${swatch("blue")}=${piece("coin")}`,
    9: made + '<b class="gift">−1</b>',
    10: made + '<b class="tax">+1</b>',
    11: raw + '<b class="gift">−1</b>',
    12: raw + '<b class="tax">+1</b>',
    13: chain + tax,
    14: chain + gift,
    15: stage + no(piece("stone", "resources")),
    16: stage + tax,
    17: either("wood", "stone"),
    18: either("bricks", "ore"),
    19: `${piece("5")}→${piece("3")}`,
    20: `${swatch("brown")}<i>∞</i>`,
    21: either("glass", "linen", "paper"),
    22: piece("-1").repeat(2),
    23: `${swatch("purple")}=${piece("coin")}`,
    24: `${swatch("purple")}<b class="gift">+5${piece("coin")}</b>`,
  };
};
const tileText = (n) => catalogData.tiles[n];
const tileFace = (n) =>
  `<span class="babel-tile"><small>${n}</small><span class="tile-face">${tileFaces()[n]}</span></span>`;
const tileLine = (n) => `${tileFace(n)}<span>${esc(tileText(n))}</span>`;
// The rules in force now, and the tiles you can still lay.
function towerRow(s) {
  const t = s.tower;
  if (!t || s.decision === "tile" || s.phase === "finished") return "";
  const open = t.spaces - t.active.length;
  return `<section class="tower" aria-label="Tower of Babel"><button type="button" class="tower-name" data-cmd="tower"><small>Tower of Babel</small><strong>${t.active.length ? "Rules for everyone now" : "No tiles yet"}</strong></button>
 <ul class="tower-tiles">${map(t.active, (n) => `<li>${tileLine(n)}</li>`)}${'<li class="open" aria-hidden="true"></li>'.repeat(open)}</ul>
 ${t.mine.length ? `<div class="my-tiles"><small>Your tiles</small>${map(t.mine, (n) => `<span title="${esc(tileText(n))}">${tileFace(n)}</span>`)}</div>` : ""}</section>`;
}
function towerPanel(s) {
  const t = s.tower;
  const laid = t.laid.map(([i, n], k) => `<li class="${t.laid.length - k > t.spaces ? "covered" : ""}">${tileLine(n)}<small>${logName(s, i)}${t.laid.length - k > t.spaces ? " · covered" : ""}</small></li>`);
  modal(`<div class="tower-card"><h2>Tower of Babel</h2>
 <p>Discard a card to lay one of your tiles. It counts for everyone from the next turn until a newer tile covers it. ${count(t.spaces, "tile")} can be visible at once.</p>
 ${factRow("Points", "1 tile 2 VP · 2 tiles 5 VP · 3 tiles 10 VP")}
 ${factRow("Laid", s.cities.map((c, i) => `${logName(s, i)} ${c.tiles_laid}`).join(" · "))}
 ${t.mine.length ? `<h3>Your tiles</h3><ul class="tile-list">${map(t.mine, (n) => `<li>${tileLine(n)}</li>`)}</ul>` : ""}
 ${laid.length ? `<h3>On the tower, newest first</h3><ul class="tile-list">${laid.reverse().join("")}</ul>` : ""}</div>`);
}
const tileChoices = (s) =>
  `<section class="settle tile-draft">${map(s.actions, (a) =>
    btn(`${s.pick === a.index ? "<em>✓ Chosen</em>" : ""}${tileLine(a.tile)}`, "pick:" + a.index, "action", s.pick === a.index),
  )}${s.tower.mine.length ? `<p>You kept ${map(s.tower.mine, (n) => `<span title="${esc(tileText(n))}">${tileFace(n)}</span>`)}</p>` : ""}</section>`;
const towerEvent = (s, moves) =>
  `<div class="log-note good">${map(moves, ([i, n]) => `<p><b>${logName(s, i)}</b> laid ${tileLine(n)}</p>`)}</div>`;
