// The table: whose turn it is, your actions, neighbors and choices.
const reactions = ["👏", "🔥", "😮", "😂", "🤝", "🏆"];
function reaction(s, i) {
  const r = s.reactions?.find((r) => r.seat === i);
  return r
    ? `<span role="status" class="reaction" style="animation-delay:-${Math.max(0, s.now - r.time)}s">${esc(r.symbol)}</span>`
    : "";
}
function hintFor(n) {
  if (state.hints?.[n]) return state.hints[n];
  const m = state.actions
    .filter((a) => a.name === n && ["build", "free"].includes(a.kind))
    .sort((a, b) => a.cost - b.cost)[0];
  return m
    ? {
        reason: m.detail === "Chain" ? "chain" : m.kind,
        cost: m.cost,
        left: m.left,
        right: m.right,
      }
    : null;
}
const resourceName = (k) =>
  ({ bricks: "clay", paper: "papyrus", linen: "loom" })[k] || k;
function hintText(h) {
  if (!h) return "";
  const short = h.short
    ? `${h.short} more coin${h.short === 1 ? "" : "s"} needed`
    : "";
  if (h.reason === "owned") return "Already built in your city";
  if (h.reason === "complete") return "All stages built";
  if (h.reason === "resources")
    return `Needs ${h.missing.map(resourceName).join(", ")}, which you cannot make or buy this turn${short ? ". " + short + " for the remaining cost" : ""}`;
  if (h.reason === "coins") return `${short} · ${h.cost} total`;
  // The Tower of Babel can ask coins even for a card that is free.
  const tax = h.cost ? `, but the Tower of Babel asks ${count(h.cost, "coin")}` : "";
  if (h.reason === "free")
    return (state.decision === "discard_build"
      ? "Free from discard pile"
      : "Free with your ability") + tax;
  if (h.reason === "chain") return "Free through a chain" + tax;
  return h.cost
    ? `${h.cost} coin${h.cost === 1 ? "" : "s"} minimum${h.left || h.right ? " including trade" : ""}`
    : "";
}
// Why a card costs what it does, or what is still missing.
function hintNote(n) {
  const h = hintFor(n),
    text = hintText(h);
  return text ? `<p class="hint-note ${["resources", "coins", "owned", "complete"].includes(h.reason) ? "short" : ""}">${esc(text)}</p>` : "";
}
function priceTag(h, playable) {
  if (
    !h ||
    !["play", "last_card", "recruit", "leader_build"].includes(state.decision)
  )
    return "";
  const glyph = playable ? "" : '<b class="cross">×</b>';
  let line =
    h.reason === "owned"
      ? "Already built"
      : h.reason === "complete"
      ? "No stage left"
      : h.reason === "resources"
        ? "Need " +
          h.missing.map((k) => piece(k, resourceName(k))).join("") +
          (h.short ? " +" + coinCount(h.short) : "")
        : h.reason === "coins"
          ? "Short " + coinCount(h.short)
          : h.reason === "chain"
            ? "⛓ " + (h.cost ? coinCount(h.cost) : "Chain")
            : h.reason === "free"
              ? "Ability" + (h.cost ? " " + coinCount(h.cost) : "")
              : h.cost
                ? ((h.left || 0) + (h.right || 0) === h.cost
                    ? "Trade "
                    : "Pay ") + coinCount(h.cost)
                : "Free";
  return `<span aria-hidden="true" class="price-tag ${h.reason}">${glyph}${line}</span>`;
}
// Keep the action order stable even when a building or stage is unaffordable.
// Disabled rows intentionally have no command and no move index.
function stageRewards(s, stage, detail) {
  const st = s.cities[s.me].board?.stages[stage - 1];
  if (!st) return "";
  // Some stages offer several effects. The move says which one it takes.
  const form =
    stageForms(st).find((f) => f.effects.join(", ") === detail) || st;
  // Stonehenge counts the stone on your brown cards.
  const stones = form.effects.some((l) => /per stone on your brown cards/.test(l)) &&
    s.cities[s.me].cards.filter((n) => s.cards[n].color === "brown").flatMap((n) => s.cards[n].text.filter((l) => /\bStone\b/.test(l) && isResource(l))).length;
  return map(form.effects, (l) => effectLine(l)) + (stones === false ? "" : `<div class="stones">You have ${stones} stone now</div>`);
}
function blockedAction(label, hint, reward = "") {
  let reason = hintText(hint) || "Unavailable this turn";
  if (hint?.reason === "resources") {
    const pieces = hint.missing.map((k) => piece(k, resourceName(k))).join("");
    reason = `Missing ${pieces}${hint.short ? " + " + coinCount(hint.short) : ""}`;
  } else reason = esc(reason);
  return `<button type="button" class="wide blocked-action" disabled>
    <b>${esc(label)}</b>${hint?.variant ? `<span>${txt(hint.variant)}</span>` : reward && `<div>${reward}</div>`}
    <span>${reason}</span></button>`;
}
function cardActions(s, n, build) {
  const acts = choicesFor(s.actions, n);
  const canUseCard = ["play", "last_card", "recruit"].includes(s.decision);
  const buildings = acts.filter(
    (a) => !["wonder", "discard", "tower"].includes(a.kind),
  );
  const stages = acts.filter((a) => a.kind === "wonder");
  const tiles = acts.filter((a) => a.kind === "tower");
  if (canUseCard) {
    for (const hint of s.blocked_stages || []) {
      stages.push({ kind: "wonder", stage: hint.stage, blocked: hint });
    }
    const costs = stages.filter((a) => !a.blocked).map((a) => a.cost);
    const project = s.projects?.find((p) => p.age === s.age);
    // Say what is missing when you could build the stage but not join as well.
    if (s.can_join && costs.length && !stages.some((a) => a.join)) {
      const cost = Math.min(...costs) + project.cost;
      const short = cost - s.cities[s.me].coins;
      stages.push({ kind: "wonder", join: project.cost, blocked: { reason: "coins", cost, short } });
    }
    stages.sort((a, b) => (a.stage || 9) - (b.stage || 9));
  }
  const chosen = (a) => s.pick === a.index;
  const pickButton = (a, content, look) =>
    btn(chosen(a) ? `<em>✓ Chosen</em>${content}` : content, "pick:" + a.index, look + (chosen(a) ? " chosen" : ""), chosen(a));
  // What a move gives. Later moves with the same effect do not repeat it.
  const told = new Set();
  const gives = (a) => {
    const key = [a.stage, a.detail].join();
    if (told.has(key)) return "";
    told.add(key);
    const reward = (a.stage && stageRewards(s, a.stage, a.detail)) || (a.detail === "Chain" ? "Free through a chain" : txt(a.detail));
    return reward && `<div>${reward}</div>` + (a.kind === "wonder" && !s.discard_size && /discarded card/.test(a.detail)
      ? '<div class="careful">There is no discarded card yet. This part gives you nothing unless someone discards a card this turn.</div>'
      : "");
  };
  // Each use of a card has its own color: build it, put it under the Wonder, or discard it.
  const useClass = (a) => ({ build: "to-build", free: "to-build", wonder: "to-wonder", discard: "to-discard" })[a.kind] || "";
  const row = (a) => {
    const notes = [
      a.kind === "penalty" && (a.loses ? `This costs you ${count(a.loses, "point")} now` : "This costs you no points now"),
      s.decision === "entomb_leader" && `Scores ${count(a.points, "point")}`,
      taxNote(a),
    ].filter(Boolean);
    return pickButton(
      a,
      `<b>${actionName(s, a, build)}${a.cost ? " · " + coinCount(a.cost) : ""}</b>${a.kind === "penalty" ? "" : gives(a)}${map(notes, (l) => `<div>${l}</div>`)}${payees(s, a)}`,
      `wide ${useClass(a)} ${a.kind === "discard" ? "" : "action"}`,
    );
  };
  // A card has three uses. A fleet move or a place in the project is an extra on one of them, listed under it.
  const extraRow = ([a, ...others]) => {
    const only = { wonder: "Stage only", discard: "Take the coins" }[a.kind] || "Build only";
    const label = a.sail
      ? `${ship(a.sail)} ${a.kind === "discard" ? `Move the ${a.sail} fleet instead` : `Also move the ${a.sail} fleet`}`
      : a.join ? `${pawn(s.age)} Also join ${esc(s.projects[s.age - 1].name)}` : only;
    const price = (a) => `<span class="extra-price ${a.gain || (!a.cost && a.kind !== "discard") ? "gain" : ""}">${a.gain ? `Take ${coinCount(a.gain)}` : a.cost ? `Costs ${coinCount(a.cost)}` : a.kind === "discard" ? "No coins" : "Free"}</span>`;
    const notes = [
      a.sail && nextSpace(s, a.sail) + (a.kind === "discard" ? "" : ` · The space costs ${spaceCost(s, a.sail)}`),
      a.join && a.cost > a.join && `${coinCount(a.join)} of this joins the project`,
      taxNote(a),
    ].filter(Boolean);
    const main = pickButton(a, `<b>${label}</b>${price(a)}${map(notes, (l) => `<small>${l}</small>`)}${payees(s, a)}`, `extra action ${a.sail ? "fleet-" + a.sail : a.join ? "joins" : ""}`);
    // The same move from other sellers is not another decision, so it waits below until you ask for it.
    return main + (others.length ? `<details class="other-sellers"${others.some(chosen) ? " open" : ""}><summary>${count(others.length, "other way")} to pay</summary>${map(others, (o) => pickButton(o, payees(s, o) + price(o), "extra action"))}</details>` : "");
  };
  // The fleet you could move with this use if you could pay for both.
  const yard = canUseCard && s.cities[s.me].shipyard;
  const fleetOf = (a) => {
    const track = a.kind === "wonder" ? !yard.free_fleets && yard.linked : ["build", "free"].includes(a.kind) && s.cards[n].color;
    return fleetTracks.includes(track) && yard.costs[track][yard.fleets[track]] != null && track;
  };
  const useOf = (a) => [a.kind, a.stage || "", a.kind === "discard" ? "" : a.detail].join();
  const extraOf = (a) => [a.sail, a.join].join();
  const useGroup = (first, ways, tooDear) =>
    `<section class="ways use ${useClass(first)}"><header><b>${first.kind === "build" && build === "Build" ? "Build this card" : first.kind === "discard" ? "Discard this card" : actionName(s, first, build)}</b>${gives(first)}</header>${map([...new Set(ways.map(extraOf))], (extra) => extraRow(ways.filter((a) => extraOf(a) === extra)))}${tooDear ? `<p class="too-dear">${ship(tooDear)} The next ${tooDear} space costs ${spaceCost(s, tooDear)}. You cannot pay for both this turn.</p>` : ""}</section>`;
  // One action can have several ways to pay. Then the player chooses the seller.
  const groups = new Map();
  for (const a of [
    ...buildings,
    ...stages,
    ...acts.filter((a) => a.kind === "discard"),
  ]) {
    const key = a.blocked || [a.kind, a.stage, a.detail, a.join, a.sail].join();
    groups.set(key, [...(groups.get(key) || []), a]);
  }
  const blocked = [...groups.values()].filter(([a]) => a.blocked);
  const open = [...groups.values()].filter(([a]) => !a.blocked).map((ways) => ways.sort((a, b) => a.cost - b.cost));
  const uses = new Map();
  for (const ways of open) uses.set(useOf(ways[0]), [...(uses.get(useOf(ways[0])) || []), ...ways]);
  return (
    (!buildings.length && canUseCard ? blockedAction(build, hintFor(n)) : "") +
    map([...uses.values()], (ways) => {
      const [first, ...others] = ways;
      const tooDear = yard && !ways.some((a) => a.sail) && fleetOf(first);
      if (tooDear || ways.some((a) => a.sail || a.join)) return useGroup(first, ways, tooDear);
      if (!others.length) return row(first);
      return `<section class="ways ${useClass(first)}"><header><b>${actionName(s, first, build)}</b>${gives(first)}${first.tax ? `<div>${taxNote(first)}</div>` : ""}<small>Choose who you buy from</small></header>${map(ways, (a) =>
        pickButton(a, `<b>${coinCount(a.cost)}${a.cost === first.cost ? "" : `<small>+${a.cost - first.cost}</small>`}</b>${payees(s, a)}`, "way action"),
      )}</section>`;
    }) +
    (tiles.length ? `<section class="ways tile-ways"><header><b>Discard to lay a tile</b><small>It scores up to 10 points and changes the rules for everyone</small></header>${map(tiles, (a) => pickButton(a, tileLine(a.tile), "way action"))}</section>` : "") +
    (blocked.length ? `<details class="not-now"${groups.size === blocked.length ? " open" : ""}><summary>Not possible now · ${count(blocked.length, "Wonder stage")}</summary>${map(blocked, ([a]) => blockedAction(actionName(s, a, build), a.blocked, a.stage ? stageRewards(s, a.stage, a.detail) : ""))}</details>` : "")
  );
}
const taxNote = (a) => a.tax && (a.tax === a.cost ? `The Tower of Babel asks for ${a.tax === 1 ? "this coin" : `these ${a.tax} coins`}` : `${coinCount(a.tax)} of this is for the Tower of Babel`);
const actionName = (s, a, build) => ({
    build: build + (a.stage ? " and build stage " + a.stage : ""),
    free: "Build for free",
    wonder:
      "Build Wonder" +
      (a.stage ? " · Stage " + a.stage : "") +
      (a.join ? " and join " + s.projects[s.age - 1].name : ""),
    discard: "Discard for " + coinCount(a.gain),
    penalty: "Lose this card",
  })[a.kind];
// Who sells what, and for how much. Your left neighbor always stands on the left.
function payees(s, a) {
  if (!a.goods?.length) return "";
  const n = s.players.length;
  const [farLeft, farRight] = a.far || [0, 0];
  const beyond = (k) => esc(s.players[(s.me + k + n) % n].name);
  const seller = (side, name, coins) => {
    const bought = a.goods.filter(([from]) => from === side);
    return bought.length
      ? `<span class="seller ${side}"><i>${name}</i>${map(bought, ([, k]) => piece(k, resourceName(k)))}${coinCount(coins)}</span>`
      : "";
  };
  return `<div class="sellers">${seller("far_left", "« " + beyond(2), farLeft)}${seller("left", "← " + esc(s.players[(s.me + 1) % n].name), a.left)}${seller("bank", "Bank", a.bank)}${seller("right", esc(s.players[(s.me + n - 1) % n].name) + " →", a.right)}${seller("far_right", beyond(-2) + " »", farRight)}</div>`;
}
function miniStacks(s, c) {
  const grouped = {};
  for (const n of c.cards) (grouped[s.cards[n].color] ??= []).push(n);
  return `<span class="mini-piles">${map(
    Object.entries(types).filter(([k]) => grouped[k]),
    ([k, label]) =>
      `<span class="mini ${k}" aria-label="${label} ${grouped[k].length}" style="--layers:${Math.min(grouped[k].length - 1, 2)}">${grouped[k].length}</span>`,
  )}<span class="stage-count" aria-label="Stages">▰ ${c.stages_built}/${c.board.stages.length}</span></span>`;
}
function previewCity(s, c) {
  if (!c.cards.length) return "";
  return `<div class="peek" aria-hidden="true"><strong>${esc(c.name)} · ${esc(cityName(c.wonder))}</strong>
 <div class="peek-columns">${map(Object.entries(types), ([k, label]) => {
   const cards = c.cards.filter((n) => s.cards[n].color === k);
   return cards.length
     ? `<div><small>${label}</small>${map(cards, (n) => `<div class="peek-card ${k}">${esc(n)}</div>`)}</div>`
     : "";
 })}</div>${scienceLine(c)}</div>`;
}
const seatOn = (s, side) =>
  (s.me + (side === "left" ? 1 : s.cities.length - 1)) % s.cities.length;
const sideOf = (s, i) =>
  ["left", "right"].find((side) => seatOn(s, side) === i);
// How the next conflict with one neighbor stands.
function conflictWith(s, i, extra = 0) {
  const mine = s.cities[s.me],
    theirs = s.cities[i];
  if (s.siege) return { state: "peace", result: "", label: "Nobody fights a neighbor in a siege" };
  if (i === mateOf(s, s.me))
    return { state: "peace", result: "Partner", label: "Your partner: you never fight each other" };
  // In teams each side with diplomacy takes one of the two tokens away.
  const tokens = s.teams ? 2 - !!mine.diplomacy - !!theirs.diplomacy : 1;
  if (s.teams ? !tokens : mine.diplomacy || theirs.diplomacy)
    return { state: "peace", result: emblem("c37"), label: "Diplomacy: no conflict between you this Age" };
  // Babel tiles and house rules change what the tokens are worth. Tomyris hands her defeats to the winner.
  const lead = mine.shields + extra - theirs.shields,
    defeat = tokens * s.war.lose,
    prize = tokens * s.war.win - (theirs.passes_defeats ? defeat : 0),
    cost = mine.passes_defeats ? 0 : defeat;
  return lead > 0
    ? { state: "win", result: "Win " + (prize < 0 ? "−" + -prize : "+" + prize), label: `Ahead by ${lead}, worth ${count(prize, "point")}` }
    : lead < 0
      ? { state: "lose", result: cost ? "Lose −" + cost : "Lose 0", label: `Behind by ${-lead}, costing ${count(cost, "point")}` }
      : { state: "tie", result: "Tie", label: "Tied, so nobody scores" };
}
const conflictTag = (s, i) => {
  if (s.siege) return "";
  const d = conflictWith(s, i);
  return `<span class="duel ${d.state}" title="${d.label}"><span class="sr">${d.label}</span><span aria-hidden="true">${s.cities[i].shields} ${piece("shield")}<b>${d.result}</b></span></span>`;
};
// The coming war is a forecast, so it stays apart from points already scored.
function nextWar(s, i) {
  if (s.siege) return "";
  const d = conflictWith(s, i);
  return stat("next-war", "Conflict", `<span class="duel ${d.state}"><span class="sr">${d.label}</span><b aria-hidden="true">${d.result}</b></span>`, d.label);
}
// What a neighbor sells, grouped by the price you pay for each resource.
function market(s, i) {
  const prices = s.prices[sideOf(s, i)],
    groups = {};
  for (const slot of s.cities[i].trade_production)
    (groups[Math.min(...slot.map((r) => prices[r]))] ??= []).push(slot);
  return `<div class="market"><small>${s.watching ? "For sale" : "You can buy"}</small>${
    map(
      Object.entries(groups),
      ([price, slots]) =>
        `<div><span class="production">${map(slots, (slot) => `<span>${slot.map((r) => piece(r, resourceName(r))).join("/")}</span>`)}</span><span class="each">${coinCount(price)} each</span></div>`,
    ) || "<div>Nothing</div>"
  }</div>`;
}
const latestTurn = (s) => {
  const events = s.events || [];
  const end = events.findIndex(
    (e, j) =>
      j > 0 &&
      (e.age !== events[0].age ||
        e.turn !== events[0].turn ||
        events[j - 1].main),
  );
  return events.slice(0, end < 0 ? events.length : end);
};
// Both neighbors stay open beside your city on wide screens.
function neighborPanel(s, side) {
  const i = seatOn(s, side),
    c = s.cities[i],
    p = s.players[i];
  const built = s.recent
    .slice(0, latestTurn(s).length)
    .flat()
    .filter(([seat]) => seat === i)
    .map(([, , name]) => name);
  const order = Object.keys(types);
  const cards = c.cards
    .map((name, index) => ({ name, index }))
    .sort(
      (a, b) =>
        order.indexOf(s.cards[a.name].color) -
        order.indexOf(s.cards[b.name].color),
    );
  return `<aside class="rival ${side}" aria-label="${esc(c.name)}, your ${side} neighbor">
 <button type="button" class="rival-head" data-cmd="city:${i}" ${sceneryStyle(c.wonder)}>${reaction(s, i)}${avatar(p.avatar ?? i)}<span><strong>${esc(c.name)}</strong><small>${side === "left" ? "←&nbsp;" : ""}${i === mateOf(s, s.me) ? "Partner" : side === "left" ? "Left" : "Right"}${side === "right" ? "&nbsp;→" : ""}${seatTag(s, i)}${turnMark(s, i)}</small></span><b>${c.score_breakdown.total} VP</b></button>
 <div class="rival-numbers">${coinStat(c)}${shieldStat(c)}${navalStat(c)}${nextWar(s, i)}${debtStat(c)}</div>
 ${market(s, i)}
 <div class="rival-cards">${map(cards, ({ name, index }) => {
   const hint = esc(cardLines(name).join(" · "));
   return `<button type="button" class="band ${built.includes(name) ? "newest" : ""}" data-cmd="built:${i},${index}" aria-label="${hint}"><span aria-hidden="true">${cardFront(name)}</span></button>`;
 })}</div>
 ${board(c.wonder, c.wonder_side, c.board, c)}</aside>`;
}
// Only for powers the rules make optional.
function skipButton(s) {
  const a = s.actions.find((a) => a.kind === "skip");
  const label = s.decision === "discard_build" ? "Build nothing" : "Don’t recruit · Keep your Leaders";
  return a ? btn(label, "pick:" + a.index, "skip", s.pick === a.index) : "";
}
const isSpecialDecision = (s) =>
  s.actions.length > 0 && !["draft", "recruit", "play", "last_card"].includes(s.decision);
// Which card or Wonder stage asks for this decision.
const causeName = (s, { card, stage }) => (stage ? `Wonder stage ${["", "I", "II", "III", "IV"][stage]}` : cardChip(s, card));
const causeText = (s) =>
  s.causes.map((c) => `${c.seat === s.me ? "Your" : esc(s.players[c.seat].name) + "’s"} ${causeName(s, c)}`).join(" and ");
// Why you are asked, and whether you must choose.
function decisionNote(s) {
  const cause = causeText(s) || "An effect";
  const project = s.projects?.find((p) => p.age === s.age);
  const tooDear = s.reserve.filter((n) => !s.hand.includes(n));
  return {
    discard_build: `${cause} lets you build one discarded card for free.`,
    leader_build: `${cause} lets you recruit one more Leader now. You pay its cost.${tooDear.length ? ` You cannot afford ${tooDear.map(esc).join(", ")}.` : ""}`,
    entomb_leader: `${cause} makes you bury one of your Leaders. You lose its effect and score twice its cost.`,
    loss: "Press a coin to take 1 debt instead.",
    victory: `${cause} makes you return one victory token.`,
    penalty: `${esc(project?.name || "The project")} failed and you have no pawn on it, so you must lose ${s.actions[0].tokens ? "two victory tokens" : "one of these cards"}.`,
    tile: "Keep one tile and pass the rest to the right. Later you can discard a card to lay a tile, which changes the rules for everyone.",
    fleet: "One of your fleets moves 1 space for free. Choose which one.",
    island: "You explored. Keep one of these islands. The rest go back.",
    naval: "One of your islands lets you stay out of this naval conflict.",
    copy_leader: `${cause} lets you copy a Leader of one of your neighbors.`,
    give: `${cause} makes you give up one of these Leaders. You then draw a new one.`,
    take: `${cause} lets you play one of these Leaders for free.`,
    stage: `${cause} lets you build a Wonder stage.`,
    war: `${cause} lets you decide how often everyone fights at the end of this Age.`,
  }[s.question || s.decision];
}
const answerButtons = (s) =>
  `<section class="settle"><h3>Choose one</h3>${map(s.actions, (a) => btn(s.pick === a.index ? `<em>✓ Chosen</em>${esc(a.label)}` : esc(a.label), "pick:" + a.index, "action", s.pick === a.index))}</section>`;
let lossPlan = {};
// Every effect that takes coins, what each one takes, and what stays in the treasury.
function lossParts(s, lost, paid) {
  const row = (label, value, look = "") => `<div class="${look}"><dt>${label}</dt><dd>${value}</dd></div>`;
  const parts = s.causes.map((c) => {
    const who = [c.seat, ...(c.others || [])].map((i) => esc(s.players[i].name)).join(" and ");
    const why = c.tax ? `Tax ${c.tax}${c.level ? ` − your commercial level ${c.level}` : ""}` : c.level ? `Your commercial level ${c.level}` : "";
    return row(`${who} · ${c.fleet ? "Yellow fleet" : causeName(s, c)}${why && `<small>${why}</small>`}`, `−${coinCount(c.coins)}`);
  });
  const { coins } = s.cities[s.me];
  return `<dl class="loss-parts">${parts.join("")}${parts.length > 1 ? row("Total", `−${coinCount(lost)}`, "sum") : ""}${row("Balance", `${coins} → ${coinCount(coins - paid)}`, parts.length > 1 ? "" : "sum")}</dl>`;
}
function lossChoice(s) {
  const button = (a, content, look) =>
    btn(s.pick === a.index ? `<em>✓ Chosen</em>${content}` : content, "pick:" + a.index, look, s.pick === a.index);
  if (s.actions[0].tokens)
    return `<section class="settle"><h3>Which two tokens do you lose?</h3>${map(s.actions, (a) => button(a, `Lose ${map(a.tokens, (v) => piece(v, v + " points"))}`, "action"))}</section>`;
  if (s.decision === "victory")
    return `<section class="settle"><h3>Which token do you return?</h3>${map(s.actions, (a) => button(a, `Return ${piece(a.value)} +${a.value} VP`, "action"))}</section>`;
  // Coins first. The Cities rules also let you keep them and take debt instead.
  const ways = [...s.actions].sort((a, b) => a.debt - b.debt);
  const lost = ways[0].value + ways[0].debt;
  const wanted = lossPlan.step === s.step ? lossPlan.debt : s.actions.find((a) => a.index === s.pick)?.debt;
  const now = ways.find((a) => a.debt === wanted) || ways[0];
  const price = [now.value && `Pay ${coinCount(now.value)}`, now.debt && `${now.value ? "take" : "Take"} ${now.debt} debt`]
    .filter(Boolean)
    .join(" and ");
  // Every token is one coin you lose. A press changes it between a coin and a debt.
  const tokens = Array.from({ length: lost }, (_, k) => {
    const debt = k >= now.value,
      next = now.debt + (debt ? -1 : 1);
    return `<button type="button" class="${debt ? "owed" : "paid-coin"}" data-cmd="lossPlan:${next}" ${ways.some((a) => a.debt === next) ? "" : "disabled"} aria-label="${debt ? "1 debt. Pay 1 coin instead" : "1 coin. Take 1 debt instead"}">${debt ? "−1" : piece("coin", "")}</button>`;
  });
  return `<section class="settle loss">${lossParts(s, lost, now.value)}<div class="loss-tokens">${tokens.join("")}</div>${button(now, `<b>${price}${now.debt ? ` (−${now.debt} VP)` : ""}</b>`, "action")}</section>`;
}
function effects(s, prev) {
  if (
    !prev ||
    s.code !== prev.code ||
    s.round !== prev.round ||
    !(s.step > prev.step)
  )
    return;
  const events = s.events?.filter((e) => e.step > prev.step) || [];
  const battle = events.some((e) => e.conflicts.length),
    trade = events.some((e) => e.trades.length);
  playEffect(battle ? "shield" : trade ? "trade" : "place");
  const recruit = s.cities[s.me].cards.find((n) => leaderLines[n] && !prev.cities?.[s.me].cards.includes(n));
  // Opening the card has already played the voice.
  if (recruit && recruit !== lastSpeaker && !s.watching) speak(recruit);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const pop = (el, dy) =>
    el?.animate(
      [
        { opacity: 0.3, transform: `translateY(${dy}px) scale(.82)` },
        { opacity: 1, transform: "none" },
      ],
      { duration: 450, easing: "ease-out" },
    );
  if (battle)
    main
      .querySelectorAll(".battle-token")
      .forEach((el) => pop(el, -18));
  s.cities.forEach((c, i) => {
    const before = prev.cities?.[i];
    if (
      before?.stages_built < c.stages_built ||
      before?.cards.length < c.cards.length
    )
      pop(main.querySelector(`[data-cmd="city:${i}"] .mini-piles`), 6);
    if (i === s.me && before?.stages_built < c.stages_built)
      main
        .querySelectorAll(".stage-slot.complete .buried")
        .forEach((el) => pop(el, -20));
  });
}

// Matches the screens phone.css lays out: upright phones and phones on their side.
const phoneScreen =
  "(max-width: 660px), (max-height: 500px) and (pointer: coarse)";
// Keeps the whole hand in view: at the bottom of a phone, or over the table when a window is very low.
// The board takes the room that is left through .my-board in city.css.
function fitHand() {
  const hand = main.querySelector(":scope > .hand");
  if (!hand || !main.querySelector(":scope > .my-board")) return;
  main.classList.remove("pinned", "docked");
  const asked = main.querySelector(":scope > .why");
  if (matchMedia(phoneScreen).matches && page === "playing" && !asked) main.classList.add("docked");
  else if (innerWidth < 801) return;
  else main.classList.toggle("pinned", hand.getBoundingClientRect().bottom + scrollY > innerHeight);
  // Measured last, because a pinned hand has other margins.
  main.style.setProperty("--hand", hand.offsetHeight + "px");
}
window.addEventListener("resize", fitHand);
window.addEventListener("load", fitHand);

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
const controlButton = (symbol, label, cmd, name = label, only = "") =>
  `<button type="button" data-cmd="${cmd}" aria-label="${name}" class="${only}">${icon(symbol)}<span>${label}</span></button>`;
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
  if (s.watching) buttons.push(controlButton("logout", "Leave", "nav:lobby"));
  else if (s.phase === "playing") {
    if (s.shown) buttons.push(controlButton("profile", "Partner", "partner"));
    if (s.reserve.length) buttons.push(controlButton("ranks", "Leaders", "reserve"));
    buttons.push(controlButton("logout", s.solo ? "End" : "Leave", "leaveRoom", s.solo ? "End this practice game" : "Leave", "not-phone"));
  }
  // A phone has no menu beside the table. This one also has the button to leave.
  buttons.push(controlButton("more", "Menu", "morePages", "Menu", "phone-only"));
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
// One button for each player, all of the same size. The note is a second, smaller line.
const seatPicker = (s, seats, cmd, chosen, note) =>
  `<div class="seat-picker" role="group" aria-label="Player">${map(seats, (i) => `<button type="button" data-cmd="${cmd}:${i}" aria-pressed="${i === chosen}">${avatar(s.players[i].avatar ?? i)}<span>${logName(s, i)}${note ? `<small>${note(i)}</small>` : ""}</span></button>`)}</div>`;
// House rules in one line, and below it Edifice, the Tower of Babel and your shipyard, which open a page of their own.
function expansionRow(s) {
  const rules = modeChips(s),
    parts = [projectChips(s), towerChip(s), shipyardChip(s)].join("");
  return (rules && `<div class="expansions house-rules">${rules}</div>`) + (parts && `<div class="expansions">${parts}</div>`);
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
 ${done || !counted ? "" : `<div class="turn-line"><span class="pips" aria-hidden="true">${pips}</span>${last ? `<span class="passing">${draft ? "Last pick" : s.age === s.last_age ? "Last turn of the game" : "Last turn of this Age"}</span>` : `<span class="passing ${side}">${side === "left" ? "<b>←</b>" : ""}<span>${s.watching ? "Cards go" : "You pass"} ${side} to ${avatar(next.avatar ?? seatOn(s, side))} ${esc(next.name)}</span>${side === "right" ? "<b>→</b>" : ""}</span>`}${s.discard_size ? `<span class="discards" title="Everyone sees how many cards are in the discard pile, but not which ones."><i class="card-back" aria-hidden="true"></i><span>Discard pile</span> ${s.discard_size}</span>` : ""}</div>`}
 ${s.solo ? "" : `<small><span class="room-title">${esc(s.title)} · </span>Room ${s.code}${s.watchers?.length ? ` · <span title="${esc(s.watchers.join(", "))}">${s.watchers.length} watching</span>` : ""}${s.round > 1 ? ` · ${ordinal(s.round)} game here` : ""}</small>`}</div></div>`;
}
// The others as they sit around the table, from your left neighbor to your right one.
const othersAround = (s) => s.cities.slice(1).map((_, k) => (s.me + 1 + k) % s.cities.length);
function game(s, previous) {
  let me = s.cities[s.me],
    done = s.phase === "finished",
    picked = s.actions[s.pick],
    n = s.cities.length;
  const watched = `<section class="watching"><b>Watching</b>${seatPicker(s, s.cities.map((_, i) => i), "watchSeat", s.me, (i) => turnMark(s, i) || seatTag(s, i).replace(" · ", "") || "Playing")}<p>Hands stay secret until cards are played.</p></section>`;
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
   othersAround(s).map((i) => [s.cities[i], i]),
   ([
     c,
     i,
   ]) => `<div class="city-seat ${sideOf(s, i) ? "near" : ""}"><button class="city" data-cmd="city:${i}" ${sceneryStyle(c.wonder)}>
 ${reaction(s, i)}<div class="seat-strip">${avatar(s.players[i].avatar ?? i)}<small>${i === mateOf(s, s.me) ? "Partner" : i === (s.me + 1) % n ? "Left" : i === (s.me + n - 1) % n ? "Right" : `<span class="where">${cityName(c.wonder)}</span>`}<span class="where">${seatTag(s, i)}</span></small>
 <strong>${esc(c.name)}</strong> <span>${c.score_breakdown.total} VP</span>${turnMark(s, i)}</div>${stats(c, !done)}<div class="res">${resources(c, true)}</div>${miniStacks(s, c)}</button>${previewCity(s, c)}</div>`,
 )}</div>`;
  // Around the table: the players across from you on top, your neighbors at the sides, your city below.
  return `<h1 class="sr">${esc(s.title)}</h1>${done ? "" : others}<div class="bar top">${turnHead(s)}${tableControls(s)}</div>
 ${tipFor(s)}
 ${done ? standings(s) + gameStory(s) : `<div class="rivals">${neighborPanel(s, "left")}${neighborPanel(s, "right")}</div>`}
 ${done ? projectRow(s) + others : expansionRow(s)}
 ${lastTurn(s)}
 ${myBar(s, me)}
 <div class="my-board" style="--tall:${cityRise(s, me)}">${cityView(s, me, previous, true)}</div>
 ${s.watching ? watched : done ? "" : yourTurn}`;
}
function city(i) {
  const s = state,
    n = s.cities.length;
  // Seats in table order, so the arrows walk around the table from your left.
  const seats = s.cities.map((_, k) => (s.me + k) % n);
  modal(cityPage(s, i, seats), seats.filter((j) => j !== i).map((j) => cityPage(s, j, seats)), [".review-head", ".tableau", ".city-summary"]);
}
function cityPage(s, i, seats) {
  const c = s.cities[i],
    side = sideOf(s, i);
  const place = (j) =>
    isYou(s, j) ? "You" : ({ left: "Left", right: "Right" }[sideOf(s, j)] || "") + (j === mateOf(s, s.me) ? " · Partner" : "");
  return `<div class="review-city" data-seat="${i}" style="--tall:${Math.max(...s.cities.map((c) => cityRise(s, c)))}"><div class="seat-tabs">${map(seats, (j) => `<button type="button" data-cmd="city:${j}" class="${j === i ? "selected" : ""}" aria-pressed="${j === i}">${avatar(s.players[j].avatar ?? j)}<span>${esc(s.cities[j].name)}<small>${place(j)}</small></span></button>`)}</div>
 <div class="review-head"><h3>${esc(cityName(c.wonder))} · ${c.score_breakdown.total} VP</h3>${side && s.phase === "playing" ? `<div class="versus">${conflictTag(s, i)}${market(s, i)}</div>` : ""}${shipyardRow(s, i)}</div>${cityView(s, c)}${citySummary(c)}${s.shown && i === s.partner ? partnerCards(s) : ""}</div>`;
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
  if (move.sail) return `Use ${name} ${move.cost ? `and pay ${count(move.cost, "coin")} in all` : "for free"} to move the ${move.sail} fleet too: ${nextSpace(s, move.sail)}.`;
  if (move.kind === "discard")
    return `Discard ${name} for ${count(move.gain, "coin")}. Every 3 coins left at the end score 1 point.`;
  if (move.kind === "wonder")
    return `Bury ${name} under your Wonder. You can afford stage ${move.stage} even though you can’t build the card.`;
  if (!["build", "free"].includes(move.kind)) return `${esc(move.detail) || name}.`;
  const price = move.cost ? "for " + count(move.cost, "coin") : "for free";
  return `Build ${name} ${price}${move.kind === "free" && !move.cost ? ", with your ability" : ""}.`;
}
const reasonList = (s, move) => {
  const reasons = coachReasons(s, move);
  return reasons.length ? `<ul class="reasons">${map(reasons, (r) => `<li>${r}</li>`)}</ul>` : "";
};
const percent = (part) => Math.round(100 * part) + "%";
// What a move does with its card, in one word.
const moveWord = (kind, decision) =>
  decision === "draft" ? "Keep" : { tower: "Lay", discard: "Sell", wonder: "Bury", free: "Build", build: ["recruit", "leader_build"].includes(decision) ? "Recruit" : "Build" }[kind] || "Choose";
// The trained network's view of a practice game: your chance to win and the moves it would make.
function coachPanel(s) {
  modal(`<div class="coach"><h2>${icon("sun")}Coach</h2>
 <p class="coach-chance"><b>${percent(s.coach.chance)}</b> chance to win from here <small>against players as good as the Expert. An equal share is ${percent(1 / s.cities.length)}.</small></p>
 <h3>What the Expert would do</h3>
 <ol>${map(s.coach.moves, ({ index, share }) => {
   const move = s.actions[index];
   const action = move.kind === "skip" ? "Skip" : `${moveWord(move.kind, s.decision)} ${esc(move.name)}`;
   return `<li><button type="button" data-cmd="coachMove:${index}"><b>${action}</b><span class="coach-share" style="--share:${percent(share)}">${percent(share)}</span>
 ${s.decision === "draft" || move.kind === "skip" ? "" : `<small>${practiceHint(s, move)}</small>${reasonList(s, move)}`}</button></li>`;
 })}</ol>
 <p class="muted">The bars show how sure the Expert is of each move. It cannot say why, so the reasons come from the table. Select a move to look at the card.</p></div>`);
}
function play(i, suggestion) {
  speak(state.hand[i]);
  modal(playPage(i, suggestion), state.hand.flatMap((_, k) => (k === i ? [] : [playPage(k)])), [".play-info", ".play-actions"]);
}
function playPage(i, suggestion) {
  const s = state,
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
  const hint = suggestion ? `<div class="practice-hint"><b>${s.coach ? "Coach" : "Bot’s pick"}</b> ${practiceHint(s, suggestion)}${reasonList(s, suggestion)}</div>` : "";
  return `${browse}<div class="play">${card(n, "info")}<div class="play-info">${details(n, s, "", "", gainRow(s, n))}${hint}</div><div class="play-actions"><div class="play-head"><h3>${s.pick == null ? "Choose action" : s.actions[s.pick].name === n ? "Your choice" : "Choose this instead"}</h3><span>You have ${coinCount(s.cities[s.me].coins)}</span></div>
 ${cardActions(s, n, build)}${skipButton(s)}</div></div>`;
}
