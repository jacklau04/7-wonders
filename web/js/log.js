// The last turn and the game log.
// -- The last turn and the log ------------------------------------------------
// A move reads the same in both: who, what, and what it cost.
const mySeat = (s) =>
  s.watching ? -1 : s.me ??
  s.players.findIndex((p) => typeof hub !== "undefined" && p.name === hub?.name);
const isYou = (s, i) => i === mySeat(s);
const logName = (s, i, you = "You") =>
  i === mySeat(s) ? you : esc(s.players[i].name);
const cardColor = (s, n) => (s.cards?.[n] || catalogData.cards[n] || catalogData.islands[n])?.color;
const cardChip = (s, n) =>
  `<span class="chip ${cardColor(s, n) || ""}">${esc(n)}</span>`;
const moveVerb = (e, m) =>
  m.said ||
  ({
    discard: "discarded a card",
    tower: "discarded a card to lay a tile",
    skip: e.decision === "discard_build" ? "built no discarded card" : "recruited no extra Leader",
    wonder: "built Wonder stage",
    loss: "paid",
    victory: "returned",
    penalty: "lost",
    copy_leader: "copied",
    entomb_leader: "buried",
  })[m.kind] ||
  (["recruit", "leader_build", "choice"].includes(e.decision) ? "recruited" : "built");
function moveObject(s, m) {
  if (m.kind === "wonder")
    return `<span class="chip stage">${["", "I", "II", "III", "IV"][m.stage]}</span>`;
  if (m.kind === "loss") return coinCount(m.value);
  if (m.kind === "victory") return piece(m.value, m.value + " points");
  if (m.tokens) return map(m.tokens, (v) => warPoints(v));
  return m.name ? cardChip(s, m.name) : "";
}
// A power that had nothing to choose from is skipped, so say why.
const unusedPower = (s, [i, power]) =>
  `${logName(s, i)} had ${{ discard_build: "no discarded card to build", leader_build: "no extra Leader to recruit", entomb_leader: "no Leader to bury", copy_leader: "no Leader to copy", give: "nobody to take a Leader from" }[power]}`;
// What everyone did last turn, in one line above your city. The log has the conflicts, trades and tiles.
function lastTurn(s) {
  const events = (s.journal || []).filter((e) => !["draft", "tile"].includes(e.decision));
  const last = events.at(-1);
  // An empty line keeps its place, so nothing moves once there is one.
  if (!last) return s.phase === "playing" ? '<div class="ledger none"></div>' : "";
  const same = events.filter((e) => e.age === last.age && e.turn === last.turn);
  const n = s.players.length;
  const row = (i) => {
    const moves = same.flatMap((e) =>
      e.moves.filter((m) => m.seat === i).map((m) => [e, m]),
    );
    return moves.length
      ? `<span class="did ${i === s.me ? "mine" : ""}">${avatar(s.players[i].avatar ?? i)}${map(moves, ([e, m]) => ({ discard: "<span>discarded</span>", tower: "<span>laid a tile</span>", skip: e.decision === "discard_build" ? "built nothing" : "no extra Leader" }[m.kind] || moveObject(s, m)) + (m.join ? pawn(last.age, true) : "") + (m.sail ? ship(m.sail) : ""))}</span>`
      : "";
  };
  const unused = map(
    same.flatMap((e) => e.unused || []).filter(([i]) => i === s.me),
    (u) => `<span class="receipt">${unusedPower(s, u)}</span>`,
  );
  // With a Leader or a loss beside each card, the names stand in two rows.
  const crowded = same.reduce((sum, e) => sum + e.moves.length, 0) > n + 2;
  return `<div class="ledger" role="status"><button type="button" class="last-turn${crowded ? " crowded" : ""}" data-cmd="history" aria-label="Last turn. Open the log"><b>Last turn</b>${map(Array.from({ length: n }), (_, k) => row((s.me + k) % n))}<span class="more">Full log ›</span></button>${unused}</div>`;
}
const playedFor = (e, m) =>
  (e.covered?.includes(m.seat) ? " <em>bot played</em>" : "") + (e.timeout.includes(m.seat) ? " <em>ran out of time</em>" : "");
// One line of the log: the choice first, then what it cost and what it gave.
function logMove(s, e, m) {
  const change = e.changes.find((c) => c.seat === m.seat) || {};
  const paid = e.trades.filter(([from, , k]) => from === m.seat && k);
  const costs = [
    ...paid.map(([, to, k]) => `${coinCount(k)} to ${logName(s, to, "you")}`),
    ...(m.bank ? [`${coinCount(m.bank)} to the bank`] : []),
    ...(m.join ? [`${coinCount(m.join.cost)} to join ${esc(m.join.name)}`] : []),
  ];
  const free = m.chain
    ? `free because of ${esc(m.chain)}`
    : e.decision === "discard_build"
      ? "free from the discard pile"
      : m.kind === "free" || m.ability
        ? "free with an ability"
        : m.kind === "build"
          ? "free"
          : "";
  const how = costs.length
    ? "Paid " + costs.join(" and ")
    : free && free[0].toUpperCase() + free.slice(1);
  const gains = m.effects?.length
    ? map(m.effects, (l) =>
        isResource(l) ? l.split(" / ").map(stageSymbols).join("/") : effectLine(l, m.kind === "wonder" ? undefined : m.name),
      )
    : "";
  const extra = m.sail ? `and moved a fleet` : m.kind === "discard" ? `for ${coinCount(3)}` : "";
  return `<div class="move ${m.seat === mySeat(s) ? "mine" : ""}">${avatar(s.players[m.seat].avatar ?? m.seat)}<div>
 <p><b>${logName(s, m.seat)}</b> ${moveVerb(e, m)} ${moveObject(s, m)} ${extra}${m.freeze ? "and froze the hands, so nobody passed" : ""}${m.join ? ` ${pawn(e.age, true)}` : ""}${playedFor(e, m)}</p>
 ${gains || how ? `<p class="gains">${gains}${how ? `<span class="paid">${how}</span>` : ""}</p>` : ""}</div>
 ${change.balance == null ? "" : `<span class="after" title="Coins after this turn">${coinCount(change.balance)}</span>`}</div>`;
}
// Effects on someone's purse or tokens beyond their own move.
function logChange(s, e, d) {
  const sold = e.trades.filter(([, to, k]) => to === d.seat && k);
  const moved = e.moves.find((m) => m.seat === d.seat);
  // The 3 coins for a sold card are already on its line.
  const income = (d.income || 0) - (moved?.kind === "discard" && !moved.sail ? 3 : 0);
  // A penalty and a returned token already have their own line.
  const returned = [...(d.returned || [])];
  for (const told of [...e.moves, ...(e.edifices || []).flatMap((p) => p.penalties || [])].filter((m) => m.seat === d.seat))
    for (const v of told.tokens || (told.kind === "victory" ? [told.value] : []))
      if (returned.includes(v)) returned.splice(returned.indexOf(v), 1);
  const bits = [
    ...sold.map(([from, , k]) => `${coinCount(k)} from ${logName(s, from, "you")}`),
    ...(income > 0 ? [`${coinCount(income)} from effects`] : []),
    ...(d.gained ? [map(d.gained, (v) => `${warPoints(v)} victory token`)] : []),
    ...(d.diplomacy > 0 ? [emblem("c37") + " diplomacy"] : []),
  ];
  const lost = [
    ...(income < 0 ? [coinCount(-income)] : []),
    ...(returned.length ? [map(returned, (v) => warPoints(v))] : []),
    ...(d.debt ? [`${d.debt} debt`] : []),
  ];
  if (!bits.length && !lost.length) return "";
  return `<div class="log-change ${d.seat === mySeat(s) ? "mine" : ""}"><b>${logName(s, d.seat)}</b> ${[bits.length && "received " + bits.join(", "), lost.length && (d.debt && !returned.length && income >= 0 ? "took " : "lost ") + lost.join(", ")].filter(Boolean).join(" and ")}</div>`;
}
function logConflict(s, b, only) {
  const seats = b.active;
  const pairs = seats.length < 2 ? [] : seats.length === 2 ? [seats[0]] : seats;
  // Games saved before 1.34.6 do not say what the tokens were worth.
  const { win = 2 * b.age - 1, lose = 1, passed = [] } = b;
  const rows = (b.fronts || pairs.map((i, k) => [i, seats[(k + 1) % seats.length]]))
    .concat(b.boardings || [])
    .filter((pair) => !only || pair.some((i) => only.includes(i)))
    .map(([i, j, tokens = 1]) => {
      if (b.shields[j] > b.shields[i]) [i, j] = [j, i];
      const lost = tokens * lose,
        given = passed.includes(j) ? lost : 0; // Tomyris hands her defeats to the winner
      const won = tokens * win - given;
      const side = (k, you) =>
        `<span>${logName(s, k, you)} <b>${b.shields[k]}</b> ${piece("shield")}</span>`;
      return b.shields[i] === b.shields[j]
        ? `<div>${side(i)}<i>drew with</i>${side(j, "you")}</div>`
        : `<div>${side(i)}${warPoints(won, won < 0 ? `Loses ${-won} VP` : `Wins ${won} VP`)}<i>beat</i>${side(j, "you")}${lost - given ? warPoints(given - lost, `Loses ${lost - given} VP`) : ""}</div>`;
    });
  const peace = s.players.flatMap((_, i) => (seats.includes(i) ? [] : [logName(s, i)]));
  return `<div class="log-war"><h4>Military conflict at the end of Age ${names[b.age]}</h4>${rows.join("") || "<div>Nobody had anyone to fight.</div>"}${peace.length ? `<div>${peace.join(", ")} ${b.fronts ? "used" : "stayed out with"} diplomacy.</div>` : ""}</div>`;
}
function logEvent(s, e, only) {
  const show = (i) => !only || only.includes(i);
  // The failed project lists every penalty, also those that players chose one step later.
  const failed = (x) => x.age === e.age && x.edifices?.some((p) => p.kind === "failed");
  const chosen = s.journal
    .filter((x) => x.decision === "penalty" && x.age === e.age)
    .flatMap((x) => x.moves.map((m) => ({ ...m, note: playedFor(x, m) })));
  const moves =
    e.decision === "penalty" && s.journal.some(failed)
      ? ""
      : e.decision === "draft"
      ? `<p>Everyone kept one Leader in secret${e.turn < 4 ? ` and passed the rest to the ${s.draft_direction}` : ""}.</p>`
      : e.decision === "tile"
        ? `<p>Everyone kept one Babel tile in secret and passed the rest to the right.${e.turn === 2 ? " The last tile is theirs too." : ""}</p>`
        : map(
          e.moves.filter((m) => show(m.seat)),
          (m) => logMove(s, e, m),
        );
  const changes = map(
    e.changes.filter((d) => show(d.seat)),
    (d) => logChange(s, e, d),
  );
  const added =
    e.pile_delta -
    e.moves.filter(
      (m) =>
        (["discard", "tower"].includes(m.kind) &&
          !["recruit", "leader_build"].includes(e.decision)) ||
        (m.kind === "penalty" && m.name),
    ).length -
    (e.edifices || [])
      .flatMap((p) => p.penalties || [])
      .filter((p) => p.card).length;
  return `<section class="turn"><h4>${eventTitle(e)}</h4>${moves}${changes}
 ${map(e.edifices || [], (p) => projectEvent(s, p, chosen, show))}
 ${e.tower ? towerEvent(s, e.tower) : ""}
 ${seaEvents(s, e, show)}
 ${map((e.unused || []).filter(([i]) => show(i)), (u) => `<p class="paid">${unusedPower(s, u)}.</p>`)}
 ${added > 0 ? `<p class="paid">${count(added, "unplayed card")} went to the discard pile.</p>` : ""}
 ${map(e.conflicts, (b) => logConflict(s, b, only))}</section>`;
}
let archivedLog;
function historyPanel(s) {
  const log = $("#game-log");
  log.hidden = !log.hidden;
  if (log.hidden) return;
  $("#chat").hidden = true;
  renderLog(s, "all");
  log.querySelector('[data-cmd="logClose"]').focus({ preventScroll: true });
}
const logViews = { all: "Everyone", near: "Neighbors", me: "Only you" };
function renderLog(s, filter, who) {
  const log = $("#game-log"),
    age = filter ?? log.dataset.age ?? "all",
    view = who ?? log.dataset.who ?? "all",
    me = mySeat(s),
    n = s.players.length;
  const list = log.querySelector(".log-entries");
  // Someone who is reading further down stays at the same line when a turn is added on top.
  const below = list && !filter && !who && list.scrollTop > 32 ? list.scrollHeight - list.scrollTop : 0;
  log.dataset.age = age;
  log.dataset.who = view;
  const only =
    me < 0 || view === "all"
      ? null
      : view === "me"
        ? [me]
        : [me, (me + 1) % n, (me + n - 1) % n];
  const show = (k) => age === "all" || Number(age) === k;
  // The newest turn comes first. What happened within a turn stays in its own order.
  const turns = [];
  let last;
  for (const e of s.journal.filter((e) => show(e.age))) {
    const turn = [e.age, e.turn, ["draft", "tile"].includes(e.decision) && e.decision].join();
    if (turn !== last) turns.unshift([]);
    turns[0].push(e);
    last = turn;
  }
  const entries = turns.flat();
  const person = (i, text) =>
    `<div class="move ${i === me ? "mine" : ""}">${avatar(s.players[i].avatar ?? i)}<div><p><b>${logName(s, i)}</b> ${text}</p></div>`;
  const setup =
    age === "all"
      ? `<section class="turn"><h4>Setup</h4>${map(s.cities, (c, i) => (only && !only.includes(i) ? "" : person(i, `${esc(cityName(c.wonder))} · ${day(c.wonder_side)}`) + `<span class="after">${coinCount(s.opening[i])}</span></div>`))}</section>`
      : "";
  const rows = cityRows(s);
  const finish =
    s.phase === "finished" && show(3)
      ? `<section class="turn"><h4>Final scores</h4>${map(ranked(rows), (c) => person(c.seat, `${c.score_breakdown.total} points${s.teams ? ` · ${sideTotal(rows, c).points} as a team` : ""}`) + `<span class="after">${coinCount(c.coins)}</span></div>${c.stages ? `<details><summary>Final city</summary>${cityScores(c)}<p>Stages · ${c.stages.join(", ") || "None"}</p>${c.cards.map((name) => cardChip(s, name)).join(" ")}</details>` : ""}`)}</section>`
      : "";
  const html = finish + map(entries, (e) => logEvent(s, e, only)) + setup;
  log.innerHTML = `<div class="bar"><h3>Game log<small>Newest turn first</small></h3>${btn("Replay", "replayLog")}${btn("Save", "saveLog")}<button data-cmd="logClose" aria-label="Close log">×</button></div>
 <div class="log-tabs">${map(["all", "1", "2", "3"], (k) => btn(k === "all" ? "All" : "Age " + names[k], "logAge:" + k, k === age ? "primary" : ""))}</div>
 ${me < 0 ? "" : `<div class="log-tabs who">${map(Object.entries(logViews), ([k, label]) => btn(label, "logWho:" + k, k === view ? "primary" : ""))}</div>`}
 <div class="log-entries" tabindex="0" role="log">${html || `<p>${+age > s.age ? "This Age has not started yet." : "No turns yet."}</p>`}</div>
 ${s.phase === "finished" ? "" : `<div class="log-status">${waitingLine(s)}</div>`}`;
  const next = log.querySelector(".log-entries");
  next.scrollTop = below && next.scrollHeight - below;
}
// Who still has to choose, so nobody wonders why nothing moves.
function waitingLine(s) {
  const open = s.acting.filter(
    (i) => !s.locked.includes(i) && !automatic(s.players[i]),
  );
  return open.length
    ? "Waiting for " + open.map((i) => (isYou(s, i) ? "you" : esc(s.players[i].name))).join(", ")
    : "Everyone has chosen";
}
