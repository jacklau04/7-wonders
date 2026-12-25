// The supplied Day illustrations already include the resource and stage panels.
// Other sides need their own printed cost and reward strip.
const stageEmblems = {
  "Any raw material": "e666",
  "Any manufactured good": "e670",
  "Any science": "e698",
  "Build a discarded card for free": "c30",
  Diplomacy: "c37",
  "Play the last card of each Age": "e166",
  "Free first building each Age": "e174",
  "Free last building each Age": "e178",
  "others -2c (others)": "c99",
  "others +2c (neighbours)": "c124",
  "copy a neighbour's green science symbol": "c271",
  "each turn, a resource your board and brown/grey cards lack": "c230",
  "entomb a recruited leader: twice its cost in VP": "l498",
};
const stageArt = (line) =>
  printedArt && stageEmblems[line] ? emblem(stageEmblems[line]) : seaMark(line);
// A Manneken Pis stage points at the neighbor and names the stage it copies.
function copyMark(line) {
  const [, side, stage] =
    line.match(/^Copy (left|right) neighbor’s (?:stage (\d)|last stage)$/) || [];
  if (!side) return "";
  const what = stage ? ["", "I", "II", "III", "IV"][stage] : "Last";
  return `<span class="copy-mark ${side}"><b>${what}</b></span>`;
}
function boardEffect(line) {
  if (printedArt && stageEmblems[line]) return emblem(stageEmblems[line]);
  const age = line.match(pawnLine)?.[1].length;
  if (age) return pawn(age);
  const copy = copyMark(line) || seaMark(line);
  if (copy) return copy;
  // Stonehenge scores for the stone on your brown cards.
  const stone = line.match(/^(1 coin now and )?(\d) VP per stone/);
  if (stone)
    return `${stone[1] ? medallion(1, "gold") : ""}${medallion(stone[2])}/${piece("stone")}`;
  if (/^\+\d+ Coins$/.test(line)) return medallion(parseInt(line), "gold");
  const labels = {
    "draw 4 leaders from the box": "+4 Leaders",
    "draw a leader from the box": "Draw 1 Leader",
    "recruit an extra leader now": "+1 Leader",
    "at the end: 1 VP per neighbour card of the buried card's colour":
      "1 VP / matching card",
  };
  return stageSymbols(labels[line] || line);
}

// Carthage and Ur let you pick one of several effects, sometimes at its own price.
const stageForms = (st) => st.choices || [st];
const hasOnePrice = (st) => new Set(stageForms(st).map((f) => f.cost)).size === 1;
const stageCost = (st) =>
  hasOnePrice(st)
    ? st.cost
    : stageForms(st).map((f) => f.cost).join(" or ");
function stageRewardSymbols(st, draw) {
  if (!st.choices) return map(st.effects, draw);
  return `<span class="choices-of">${st.choices
    .map(
      (f) =>
        `<span>${hasOnePrice(st) ? "" : `<span class="own-cost">${stageSymbols(f.cost)}</span><i>→</i>`}${map(f.effects, draw)}</span>`,
    )
    .join("<i>or</i>")}</span>`;
}

function stageLabel(st, i) {
  return [
    `Stage ${i + 1}${st.built ? " ✓" : ""}`,
    stageCost(st),
    stageForms(st)
      .map((f) => f.effects.map((l) => plain(l)).join(" · "))
      .join(" or "),
  ].join(" · ");
}

function stageSlot(st, i, printed) {
  const label = esc(stageLabel(st, i));
  const cost = /^\d+ coins?$/.test(st.cost)
    ? medallion(parseInt(st.cost), "gold")
    : stageSymbols(st.cost);
  return `<span class="stage-slot ${st.built ? "complete" : ""}" role="img" aria-label="${label}">
 ${
   printed
     ? ""
     : `<span class="stage-ink">
 ${hasOnePrice(st) ? `<span class="toll">${cost}</span>` : ""}
 <span class="reward">${stageRewardSymbols(st, boardEffect)}</span></span>`
 }
 <span class="buried" ${st.built ? `style='background-image:url("${cardBack(st.back)}")'` : ""}></span></span>`;
}

function coinPile(c) {
  const pieces = [];
  for (const [unit, qty] of [
    [1, c.coins % 3],
    [3, Math.floor(c.coins / 3)],
  ]) {
    if (!qty) continue;
    const count = qty > 8 ? 1 : qty;
    pieces.push(`<span class="coin-row" style="--overlap:${count > 4 ? -0.62 : -0.28}em">
 ${map(Array.from({ length: count }), (_, i) => `<span style="transform:rotate(${[16, -13, 5, -26, 10][i % 5]}deg)">${piece(unit === 1 ? "coin" : "gold", unit + " coin" + (unit === 1 ? "" : "s"))}</span>`)}
 ${qty > 8 ? `<b>×${qty}</b>` : ""}</span>`);
  }
  return `<span class="hoard" role="img" title="${c.coins} coins" aria-label="${c.coins} coins">${pieces.join("")}</span>
 <span class="battlefield">${map(c.tokens, (v, i) => `<span class="battle-token ${v < 0 ? "loss" : "win"}" style="--angle:${[-12, 7, 16, 2, -7, 10][i % 6]}deg">${piece(v, signed(v) + " military VP")}<b aria-hidden="true">${v < 0 ? signed(v) : v}</b></span>`)}</span>
 <span class="diplomacy">${c.diplomacy ? emblem("c37") : ""}${debtOf(c) ? `<span title="Debt costs ${debtOf(c)} VP at the end">−${debtOf(c)}<small>debt</small></span>` : ""}</span>`;
}

// The Day illustration that prints each starting resource.
const seals = {
  Glass: 2,
  Stone: 3,
  Loom: 4,
  Papyrus: 5,
  Clay: 6,
  Ore: 7,
  Wood: 8,
};
const isManufactured = (r) => ["Glass", "Loom", "Papyrus"].includes(r);
function board(w, side, b, c = null, ref = "preview", s = state) {
  const base = scene(w) > 1,
    abu = w === "Abu Simbel",
    printed = printedArt && ((base && side === "A") || (abu && side === "B"));
  const title = esc([w, day(side), b.produces, ...b.powers].join(" · "));
  // Every board gets the same name plate and the printed resource badge.
  const logo = `<span class="wonder-tag">${esc(cityName(w))}${icon(side === "B" ? "moon" : "sun")}</span>`;
  const seal = !printed && !abu && seals[b.produces];
  const resource = !printedArt
    ? `<span class="starting drawn">${stageSymbols("1 " + b.produces)}</span>`
    : seal
    ? `<span class="starting ${isManufactured(b.produces) ? "rare" : ""}" style='--seal:${picture(seal)}'></span>`
    : "";
  return `<div class="wonder-wrap" style="--slots:${b.stages.length}">
 <div class="wonder ${printed ? "printed-map" : "custom-map"} ${printedArt && !printed && abu ? "crop-map" : ""}" style='--panorama:${boardArt(w, side)}' role="group" aria-label="${title}">
 <span class="landscape"></span>${logo}${resource}${c ? coinPile(c) : ""}
 <span class="wonder-stages">${map(b.stages, (st, i) => stageSlot(st, i, printed))}</span>
 <button type="button" class="board-detail" data-cmd="board:${c ? s.cities.indexOf(c) : ref}" aria-label="Inspect ${title}" title="${title}"></button>
 </div></div>`;
}
// Without a picture for it, an effect is only told in words.
const noteSymbol = (l) => {
  const symbol = boardEffect(l);
  return symbol.includes("<") ? symbol : "";
};
// The board prints every cost and reward. Only symbols that need words get a line.
function boardNotes(b) {
  const stages = new Map();
  b.stages.forEach((st, i) => {
    for (const l of stageForms(st).flatMap((f) => f.effects))
      if (!needsNoWords(l)) stages.set(l, new Set(stages.get(l)).add(i + 1));
  });
  const rows = [
    ...b.powers.map((l) => ["This side", l]),
    ...[...stages].map(([l, at]) => [
      (at.size > 1 ? "Stages " : "Stage ") + [...at].join(", ").replace(/, (\d)$/, " and $1"),
      l,
    ]),
  ];
  return rows.length
    ? `<div class="board-notes">${map(rows, ([where, l]) => effectRow(noteSymbol(l), where, esc(plain(l))))}</div>`
    : "";
}
// One stage in the pop-up: its price, then each effect in words.
function stageDetails(st, i) {
  return `<div class="card-details"><header><small class="kind white">${st.built ? "✓ Built" : "Wonder stage"}</small><strong>Stage ${i + 1}</strong></header>
 ${stageForms(st)
   .map((f) => `${map(f.effects, (l) => effectRow(noteSymbol(l), "Reward", esc(plain(l))))}<div class="facts">${factRow("Cost", f.cost === "free" ? "Free" : stageSymbols(f.cost))}</div>`)
   .join('<p class="or">or</p>')}</div>`;
}
function inspectBoard(arg, s = state) {
  const [idx, which] = arg.split(",");
  const preview = Boolean(which) || arg === "preview",
    seat = which
      ? { wonder: Object.keys(catalogData.wonders)[idx], side: which }
      : preview
        ? s.players[s.me]
        : s.cities[Number(arg)];
  const w = seat.wonder,
    side = preview ? seat.side : seat.wonder_side;
  const b = preview ? catalogData.wonders[w][side] : seat.board;
  modal(`<div class="wonder-zoom"><h3>${esc(w)} · ${day(side)}</h3>
 ${board(w, side, b, preview ? null : seat, arg, s)}
 ${boardNotes(b)}${preview ? "" : cityCards(s, seat)}</div>`);
}
// Every card in a city, by color, under the enlarged board.
function cityCards(s, c) {
  const at = s.cities.indexOf(c);
  const groups = map(Object.entries(types), ([color, label]) => {
    const cards = c.cards.flatMap((name, k) => (s.cards[name].color === color ? [[name, k]] : []));
    return cards.length
      ? `<section><h4>${label} · ${cards.length}</h4><div>${map(cards, ([name, k]) => `<button type="button" class="band" data-cmd="built:${at},${k}" aria-label="${esc(cardLines(name, s).join(" · "))}"><span aria-hidden="true">${cardFront(name, s)}</span></button>`)}</div></section>`
      : "";
  });
  return `<div class="zoom-cards"><h3>Cards in this city</h3>${groups || "<p>None yet.</p>"}</div>`;
}

// How far the cards of a city rise above its board, where a card is 100 wide. The outer columns stand beside the board.
function cityRise(s, c) {
  const n = {};
  for (const name of c.cards) {
    const color = s.cards[name].color.replace("grey", "brown");
    n[color] = (n[color] || 0) + 1;
  }
  return Math.max(1, ...Object.entries(n).map(([color, k]) =>
    ["white", "purple", "black"].includes(color) ? Math.min(43.3 * (k - 1), 160) - 95 : Math.min(43.3 * k, 130)));
}
// Five fixed columns keep the stacks in the same place as hands rotate.
// The Wonder covers the lower illustrations, leaving the printed bands visible.
function cityView(s, c, previous) {
  const piles = {};
  c.cards.forEach((name, index) => {
    const color = s.cards[name].color;
    const key = color === "grey" ? "brown" : color;
    (piles[key] ??= []).unshift({ name, index });
  });
  const seat = s.cities.indexOf(c),
    mine = seat === s.me;
  const before =
    previous &&
    previous.code === s.code &&
    previous.round === s.round &&
    previous.cities?.[seat]?.cards;
  function pile(key) {
    const entries = piles[key] || [];
    // Tall stacks sit closer together, so the board keeps its size and place.
    const strip = primary.includes(key)
      ? Math.min(43.3, 130 / entries.length)
      : Math.min(43.3, 160 / Math.max(1, entries.length - 1));
    const label = key === "brown" ? "Resources" : types[key];
    return `<div class="pile ${key}${entries.length ? "" : " none"}" style="--strip:${strip.toFixed(1)}" role="group" aria-label="${label} · ${entries.length}">
 ${map(entries, ({ name, index }) => {
   const fresh = before && !before.includes(name);
   const hint = esc(cardLines(name, s).join(" · "));
   return `<button type="button" class="built-card ${fresh ? "just-built" : ""}" data-cmd="built:${seat},${index}" aria-label="${hint}"><span aria-hidden="true">${cardFront(name, s)}</span></button>`;
 })}</div>`;
  }
  const primary = ["brown", "yellow", "red", "green", "blue"];
  // These have a column from the first turn on, also while it is empty.
  const modules = s.expansions || [];
  const kept = { white: modules.includes("leaders"), purple: true, black: modules.includes("cities") };
  const used = (keys) => keys.filter((k) => kept[k] || piles[k]);
  // As many columns on the left as on the right keep the Wonder in the middle.
  const left = used(["black", "white"]), right = used(["purple"]);
  const wide = Math.max(left.length, right.length);
  const gaps = (side) => '<div class="pile gap"></div>'.repeat(wide - side.length);
  return `<section class="tableau" style="--cols:${5 + 2 * wide}" aria-label="${mine ? "Your" : esc(c.name) + "’s"} city · ${c.cards.length} cards">
 ${gaps(left)}${map(left, pile)}
 <div class="city-core">
 <div class="piles">${map(primary, pile)}</div>
 ${board(c.wonder, c.wonder_side, c.board, c, "preview", s)}
 </div>
 ${map(right, pile)}${gaps(right)}
 </section>`;
}
