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
function towerChip(s) {
  const t = s.tower;
  if (!t || s.decision === "tile") return "";
  const faces = (list) => map(list, (n) => `<span title="${esc(tileText(n))}">${tileFace(n)}</span>`);
  return `<div class="expansion babel" data-cmd="tower"><button type="button" class="expansion-main" data-cmd="tower"><small><span class="long">Tower of </span>Babel</small><strong>${t.active.length ? "Rules now" : "No tiles yet"}</strong></button>
 ${t.active.length ? `<span class="tiles">${faces(t.active)}</span>` : ""}${t.mine.length ? `<span class="yours" title="${esc(t.mine.map(tileText).join(" · "))}">You hold ${t.mine.length}</span>` : ""}</div>`;
}
const towerPoints = [0, 2, 5, 10];
function towerPanel(s) {
  const t = s.tower;
  const laid = t.laid.map(([i, n], k) => `<li class="${t.laid.length - k > t.spaces ? "covered" : ""}">${tileLine(n)}<small>${logName(s, i)}${t.laid.length - k > t.spaces ? " · covered" : ""}</small></li>`);
  const mine = s.cities[s.me].tiles_laid;
  modal(`<div class="tower-card"><h2>Tower of Babel</h2>${videoButton("babel")}
 <h3>How it scores</h3>
 <ol class="ladder">${map([1, 2, 3], (k) => `<li class="${k === mine ? "here" : ""}"><b>${towerPoints[k]} VP</b><small>${count(k, "tile")} laid</small></li>`)}</ol>
 <p>${s.watching ? "" : `You laid ${count(mine, "tile")}, worth ${towerPoints[mine]} VP. ${mine < 3 && t.mine.length ? `The next one adds ${towerPoints[mine + 1] - towerPoints[mine]}.` : ""}`}</p>
 <h3>How to lay a tile</h3>
 <p>Select a card in your hand and choose <b>Discard to lay a tile</b>, instead of building it or taking 3 coins. From the next turn the tile changes the rules for <b>everyone</b>, until a newer tile covers it. ${count(t.spaces, "tile")} can be visible at once.</p>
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
