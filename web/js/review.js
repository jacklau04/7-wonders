// The review of a finished game: what decided it, when, what each player did well, and your own turns worth another look.
const study = { seat: null, rival: null, choices: null, hints: null, asked: "", of: "", timer: 0 };
const average = (list) => list.reduce((sum, n) => sum + n, 0) / (list.length || 1);
const minus = (n) => String(n).replace("-", "−");
const oneDecimal = (n) => minus(Math.round(n * 10) / 10);

// What the log says about each seat. The server counts the habits (`habits` in seven_wonders/review.py).
function gameNumbers(s) {
  const trade = tradeTotals(s);
  const numbers = s.cities.map((c, i) => ({
    ...s.habits[i], cards: 0, income: trade[i].bank,
    won: c.tokens.filter((v) => v > 0).length,
    lost: c.tokens.filter((v) => v < 0).length,
    stages: c.board.stages.filter((stage) => stage.built).length,
    coins: c.coins,
  }));
  for (const e of s.journal) for (const m of e.moves) if (["build", "free"].includes(m.kind)) numbers[m.seat].cards++;
  return numbers;
}

// -- Habits -----------------------------------------------------------------------------------
// What strong bots do more, or less, than weak ones at the same table, whatever their strategy is. `slack` is how far
// behind the bots a player can be before it is worth a tip. Most important first.
const habitKinds = [
  { key: "sold", label: "Cards sold for coins", better: -1, slack: 2, value: (h) => h.sold, tip: "A sold card gives 3 coins and nothing else. See first if it can go under your Wonder, and take resources in Age I so that you can afford more later." },
  { key: "age3", label: "Points in Age III", better: 1, slack: 3, value: (h) => h.ages[2], tip: "Guilds and the large blue, green and red cards decide Age III. Enter it with the resources and coins they cost." },
  { key: "age2", label: "Points in Age II", better: 1, slack: 3, value: (h) => h.ages[1], tip: "Take resources in Age I, so that you can build a card that scores on most turns of Age II." },
  { key: "chains", label: "Free cards through a chain", better: 1, slack: 1, value: (h) => h.chains, tip: "A card shows which later cards it makes free. Between two equal cards, take the one that unlocks something you want." },
  { key: "trade", label: "Coins won or lost in trade", better: 1, slack: 6, value: (h) => h.trade, tip: "Build the resource you buy most. A yellow trading card makes the others cheaper." },
];
const kindOf = (expansions) => (!expansions.length ? "base" : expansions.length === Object.keys(expand).length - 1 ? "all" : "some");
// Each habit of a player with what the bots reach in such a game. House rules and teams change the game, so they have no bots to compare with.
function habitsOf(value, kind) {
  const known = kind && benchmark?.habits?.[kind];
  const found = habitKinds.map((h) => {
    const mine = value(h);
    const at = ["sold", "chains", "trade", "age2", "age3"].indexOf(h.key);
    const [hard, expert] = known ? [known.adaptive[at], known.neural[at]] : [];
    const best = h.better * expert, low = Math.min(best, h.better * hard) - h.slack;
    return { ...h, mine, expert, mark: !known || mine == null ? "" : h.better * mine >= best ? "strong" : h.better * mine < low ? "weak" : "" };
  }).filter((h) => h.mine != null);
  // One thing at a time: only the most important weak habit is the one to work on.
  for (const h of found.filter((x) => x.mark === "weak").slice(1)) h.mark = "behind";
  return found;
}
const reviewKind = (s) => (s.teams || s.variants?.length ? null : kindOf(s.expansions.filter((x) => x !== "base")));
const habitMark = { strong: '<b class="habit-mark strong">Strong</b>', weak: '<b class="habit-mark weak">Work on this</b>', behind: '<b class="habit-mark">Behind</b>', "": "" };
const habitNumber = (h, n) => (n == null ? "–" : h.key === "sold" || h.key === "chains" ? oneDecimal(n) : n > 0 ? "+" + oneDecimal(n) : oneDecimal(n));
const habitRows = (found, cells) => `<div class="scroll"><table class="habits"><thead><tr><th>Habit</th>${map(cells, ([head]) => `<th>${head}</th>`)}<th><span class="sr">Result</span></th></tr></thead><tbody>${map(found, (h) => `<tr><th scope="row">${h.label}</th>${map(cells, ([, value]) => `<td>${habitNumber(h, value(h))}</td>`)}<td>${habitMark[h.mark]}</td></tr>`)}</tbody></table></div>`;
function habitsBoard(s, seat, found) {
  const others = (h) => average(s.habits.filter((_, i) => i !== seat).map(h.value));
  const cells = [[logName(s, seat), (h) => h.mine], ["Others", others], ...(found.some((h) => h.expert != null) ? [["Expert bot", (h) => h.expert]] : [])];
  return `<section class="habit-board"><h4>Habits</h4><p>These separate strong bots from weak ones, whatever their strategy is.</p>${habitRows(found, cells)}</section>`;
}

// -- In short -----------------------------------------------------------------------------------
// The rival a player is compared with: the winner, or the second when this player won.
function rivalOf(s, rows, seat, chosen) {
  const others = rows.filter((r) => r.seat !== seat), mine = rows.find((r) => r.seat === seat);
  return others.find((r) => r.seat === chosen) || others.find((r) => !s.teams || r.team !== mine.team);
}
function pointGaps(rows, mine, other) {
  const split = (r) => (rows.some((c) => c.debt) ? splitDebt(r, r.breakdown) : r.breakdown);
  const [a, b] = [split(mine), split(other)];
  return Object.keys(a)
    .filter((k) => k !== "total" && (a[k] || b[k]))
    .map((k) => ({ k, mine: a[k], other: b[k], gap: a[k] - b[k] }))
    .sort((x, y) => y.gap - x.gap);
}
// Where a player finished and by how much. Your own stands under the winner, at the top of the page.
function resultLine(s, rows, seat) {
  const mine = rows.find((r) => r.seat === seat), other = rivalOf(s, rows, seat);
  const side = (r, you) => (s.teams ? [r, ...rows.filter((o) => o !== r && o.team === r.team)] : [r]).map((o) => logName(s, o.seat, you)).join(" and ");
  const [points, theirs] = [mine, other].map((r) => sideTotal(rows, r).points), gap = points - theirs;
  return `<p class="result"><b>${side(mine)}</b> finished <b>${ordinal(rowPlaces(rows)[rows.indexOf(mine)])}</b> with <b>${count(minus(points), "point")}</b>, ${gap ? `${count(Math.abs(gap), "point")} ${gap > 0 ? "ahead of" : "behind"}` : "as many as"} ${side(other, "you")}.</p>`;
}
function inShort(s, rows, seat, found) {
  const mine = rows.find((r) => r.seat === seat), other = rivalOf(s, rows, seat);
  const gap = mine.breakdown.total - other.breakdown.total, ahead = gap >= 0;
  const gaps = pointGaps(rows, mine, other), biggest = (ahead ? gaps : gaps.toReversed()).filter((g) => (ahead ? g.gap > 0 : g.gap < 0)).slice(0, 2);
  const ages = s.habits[seat].ages.map((v, i) => ({ i, v, w: s.habits[other.seat].ages[i] })).sort((x, y) => (ahead ? 1 : -1) * (y.v - y.w - x.v + x.w));
  // Behind in total, there is mostly still something this player did better.
  const better = !ahead && gaps[0].gap > 0 ? gaps[0] : null;
  const strong = found.find((h) => h.mark === "strong"), weak = found.find((h) => h.mark === "weak");
  const points = (g) => `${categories[g.k] || g.k} <b>${signed(g.gap)}</b>`;
  const line = (cls, label, text) => `<li class="${cls}"><small>${label}</small><span>${text}</span></li>`;
  return `<section class="in-short">${seat === mySeat(s) ? "" : resultLine(s, rows, seat)}<ul>
 ${biggest.length ? line("", ahead ? "Where the lead came from" : "Where the gap came from", biggest.map(points).join(" and ")) : ""}
 ${ages.length > 1 && ages[0].v !== ages[0].w ? line("", "When", `Most of it in Age ${names[ages[0].i + 1]}: ${minus(ages[0].v)} points against ${minus(ages[0].w)}`) : ""}
 ${better || strong ? line("strong", "Went well", [better && `${points(better)} against ${logName(s, other.seat, "you")}.`, strong && `${strong.label}: ${habitNumber(strong, strong.mine)}. The Expert bot: ${habitNumber(strong, strong.expert)} on average.`].filter(Boolean).join(" ")) : ""}
 ${weak ? line("weak", "Work on this next", `<b>${weak.label}: ${habitNumber(weak, weak.mine)}.</b> The Expert bot: ${habitNumber(weak, weak.expert)} on average. ${weak.tip}`) : ""}</ul></section>`;
}

// -- Points through the game ---------------------------------------------------------------------
let raceSteps = { of: "", frames: [] };
function racePoints(s, seat) {
  if (raceSteps.of !== gameOf(s)) raceSteps = { of: gameOf(s), frames: replayFrames(s) };
  const { frames } = raceSteps;
  if (!frames[0].points) return "";
  return `<section class="race-board"><h4>Points through the game</h4><p>Select a moment to open it in the replay.</p>
 <ul class="race-key">${map(s.players, (_, i) => `<li>${seatKey(i)}${logName(s, i)}</li>`)}</ul>
 <div class="race-chart" data-result>${raceLines(frames, frames.length - 1, seat)}<div class="race-tip" hidden></div></div></section>`;
}

// The points of one player next to those of another, one kind at a time.
// Until you choose, that is the winner, or the second when this player won.
function gapBoard(s, rows, seat, rival) {
  const mine = rows.find((r) => r.seat === seat), other = rivalOf(s, rows, seat, rival);
  const others = rows.filter((r) => r.seat !== seat);
  const points = (i) => count(minus(rows.find((r) => r.seat === i).breakdown.total), "point");
  const gaps = pointGaps(rows, mine, other);
  const most = Math.max(1, ...gaps.map((g) => Math.abs(g.gap)));
  const total = mine.breakdown.total - other.breakdown.total;
  const bar = (gap) => `<i style="--share:${Math.abs(gap) / most}"></i>`;
  return `<section class="gap-board"><h4>${logName(s, seat)} against ${logName(s, other.seat)}</h4>
 ${seatPicker(s, others.map((r) => r.seat), "reviewRival", other.seat, points)}
 <p>${total ? `<b>${count(Math.abs(total), "point")} ${total > 0 ? "ahead" : "behind"}</b>. ` : "<b>Equal points</b>. "}The bars show where the difference came from.</p>
 <div class="scroll"><table><thead><tr><th>Points from</th><th>Behind</th><th>Ahead</th><th>${logName(s, seat)}</th><th>${logName(s, other.seat)}</th></tr></thead><tbody>${map(gaps, (g) => `<tr><th scope="row">${categoryLabel(g.k)}</th><td class="behind">${g.gap < 0 ? `<span><b>${signed(g.gap)}</b>${bar(g.gap)}</span>` : ""}</td><td class="ahead">${g.gap > 0 ? `<span>${bar(g.gap)}<b>${signed(g.gap)}</b></span>` : ""}</td><td>${minus(g.mine)}</td><td>${minus(g.other)}</td></tr>`)}</tbody></table></div></section>`;
}

// The same facts for everyone, side by side.
function numbersTable(s, rows, numbers) {
  const line = (label, value, show = (n) => n, best = Math.max) => {
    const all = rows.map((r) => value(numbers[r.seat]));
    const top = best(...all), differ = all.some((v) => v !== top);
    return `<tr><th scope="row">${label}</th>${map(all, (v) => `<td class="${differ && v === top ? "row-best" : ""}">${show(v)}</td>`)}</tr>`;
  };
  const ages = numbers[0].ages.map((_, age) => line(`Points in Age ${names[age + 1]}`, (n) => n.ages[age], (v) => signed(v) || 0));
  return `<details class="numbers"><summary>All players in numbers</summary><div class="scroll"><table class="habits everyone"><thead><tr><th></th>${map(rows, (r) => `<th>${logName(s, r.seat)}</th>`)}</tr></thead><tbody>${ages.join("")}
 ${line("Cards built", (n) => n.cards)}${line("Built free through a chain", (n) => n.chains)}${line("Wonder stages built", (n) => n.stages)}${line("Cards sold for coins", (n) => n.sold, undefined, Math.min)}${line("Coins earned from the bank", (n) => n.income)}${line("Coins won or lost in trade", (n) => n.trade, (v) => signed(v) || 0)}${line("Military victories", (n) => n.won)}${line("Military defeats", (n) => n.lost, undefined, Math.min)}${line("Coins left at the end", (n) => n.coins)}</tbody></table></div></details>`;
}

// -- Your own turns -------------------------------------------------------------------------
const gameOf = (s) => `${s.code}-${s.round}`;
function choicesBoard(s) {
  if (!s.reviewable) return "";
  const r = study.of === gameOf(s) ? study.choices : null;
  // Started before, on another visit or another device.
  if (!r && s.choices_started && !study.timer) study.timer = setTimeout(checkChoices);
  const how = `<details class="how"><summary>How this is measured</summary><p>The Expert bot points at the turns where it would have done something else, at most eight. The game is then played to the end from each of them with both cards: 24 times by bots with different tastes and 12 times by the Expert. A turn is listed only when both groups find the same card at least 2 points better, compared with your best rival. The hands of that Age are the real ones. Later Ages are dealt anew each time, so luck in the cards that came later does not count. It is a strong hint, not proof.</p></details>`;
  const hints = study.of === gameOf(s) ? study.hints : null;
  const head = `<h4>Your turns to look at again</h4>`;
  const why = (t, m) => {
    if (!t.seen || m.kind === "skip") return "";
    const then = { ...s, ...t.seen, cards: catalogData.cards };
    const stage = then.cities[s.me].board.stages.findIndex((st) => !st.built) + 1;
    const reasons = coachReasons(then, { ...m, stage });
    return reasons.length ? `<ul>${map(reasons, (reason) => `<li>${reason}</li>`)}</ul>` : "";
  };
  const move = (label, m, t) => `<div><small>${label}</small>${m.kind === "skip" ? "<b>Skip</b>" : `${card(m.name, "info", true, catalogData)}<b>${moveWord(m.kind, t.decision)} ${esc(m.name)}</b>${why(t, m)}`}</div>`;
  const turn = (t) => {
    const known = t.gain != null, better = known && t.gain < 0;
    return `<li class="${known ? (better ? "good" : "cost") : ""}"><header><b>Age ${names[t.age]} · ${t.decision === "recruit" ? "Leaders" : `Turn ${t.turn}`}</b>${known ? `<strong>${better ? `Your choice was about ${count(Math.round(-t.gain), "point")} better` : `Cost you about ${count(Math.round(t.gain), "point")}`}</strong>` : ""}</header>
 <div class="versus-cards">${move("You", t.chose, t)}${move(known && !better ? "Better" : "The Expert’s idea", t.other, t)}</div><details><summary>The hand you had</summary><p>${t.hand.map(esc).join(", ")}</p></details>${better ? "" : btn("Try again from here", "branch:" + t.step)}</li>`;
  };
  // The turns that were played out say more than the hints, so they replace them.
  const quick = hints && !(r?.done && r.turns?.length)
    ? `<p>${hints.turns.length ? `The Expert bot would have chosen differently here. ${hints.turns.length > 1 ? "These are the turns" : "This is the turn"} where it was most sure. It is an idea to think about, not proof.` : "The Expert bot found no turn where it was sure of another card."}</p>${hints.turns.length ? `<ol>${map(hints.turns, turn)}</ol>` : ""}`
    : "";
  if (!r) return `<section class="choices-board">${head}${quick}<p>Find out what your choices cost: the game is played to the end with both cards, many times. It takes a few minutes. Only you see the result.</p><div class="actions">${btn("Check my choices", "checkChoices")}</div>${how}</section>`;
  const turns = [...(r.turns || [])].sort((a, b) => b.gain - a.gain);
  const progress = r.done ? "" : `<p class="checking" role="status">${r.waiting ? "Another review is running. Yours is next." : r.of ? `Checking turn ${Math.min(r.checked + 1, r.of)} of ${r.of}. You can leave this page and come back.` : "Finding the doubtful turns."}</p>${r.of ? `<progress max="${r.of}" value="${r.checked}"></progress>` : ""}`;
  const result = !r.done
    ? ""
    : `<p>You and the Expert chose the same in <b>${r.agreed} of ${r.total}</b> turns. ${r.checked ? `${count(r.checked, "other turn")} ${r.checked === 1 ? "was" : "were"} played out. ` : ""}${turns.length ? "These made a clear difference." : "None of your choices made a clear difference for the worse."}</p>`;
  return `<section class="choices-board">${head}${quick}${progress}${result}${turns.length ? `<ol>${map(turns, turn)}</ol>` : ""}${how}</section>`;
}
function reviewBoard(s) {
  if (s.siege || !s.journal?.some((e) => e.points)) return "";
  const [rows] = scoreRows(s), numbers = gameNumbers(s);
  const me = mySeat(s), here = study.of === gameOf(s);
  const seat = here && study.seat != null ? study.seat : me >= 0 ? me : rows[0].seat;
  const found = habitsOf((h) => h.value(s.habits[seat]), reviewKind(s));
  if (study.asked !== gameOf(s)) askForReview(s);
  return `<section class="review-board"><div class="bar"><h3>Review of this game</h3>${seatPicker(s, rows.map((r) => r.seat), "reviewSeat", seat)}</div>
 ${inShort(s, rows, seat, found)}
 ${racePoints(s, seat)}
 ${habitsBoard(s, seat, found)}
 ${seat === me ? choicesBoard(s) : ""}
 ${gapBoard(s, rows, seat, here ? study.rival : null)}
 ${numbersTable(s, rows, numbers)}</section>`;
}
// What the review needs besides the result: what bots reach, and your turns to look at again.
async function askForReview(s) {
  study.asked = gameOf(s);
  await benchmarkLoaded();
  drawReview();
  if (!s.reviewable) return;
  try {
    const { hints } = await post({ op: "hints", code: s.code, round: s.round });
    if (!hints || !state || gameOf(state) !== gameOf(s)) return;
    if (study.of !== gameOf(s)) Object.assign(study, { seat: null, rival: null, choices: null, of: gameOf(s) });
    study.hints = hints;
    drawReview();
  } catch {} // The rest of the review does not need it.
}
function drawReview() {
  const old = $(".review-board");
  if (!old || !state) return;
  const open = [...old.querySelectorAll("details")].map((d) => d.open);
  old.outerHTML = reviewBoard(state);
  const now = $(".review-board").querySelectorAll("details");
  if (now.length === open.length) now.forEach((d, i) => (d.open = open[i]));
}
// Choose whose review it is (seat), or who that player is compared with (rival).
function chooseReview(cmd, seat) {
  if (study.of !== gameOf(state)) Object.assign(study, { seat: null, rival: null, choices: null, hints: null, of: gameOf(state) });
  study[cmd === "reviewSeat" ? "seat" : "rival"] = seat;
  drawReview();
  $(`.seat-picker [data-cmd="${cmd}:${seat}"]`)?.focus({ preventScroll: true });
}
// Ask again until everything is checked, for as long as this result is on the screen.
async function checkChoices() {
  const s = state, game = gameOf(s);
  clearTimeout(study.timer);
  if (study.of !== game) study.seat = null;
  let answer;
  try {
    answer = await post({ op: "costly", code: s.code, round: s.round });
  } catch {
    answer = null; // The connection was lost for a moment.
  }
  if (!state || gameOf(state) !== game || !$(".review-board")) return;
  if (answer?.error) return notify(answer.error);
  if (answer) {
    Object.assign(study, { of: game, choices: answer.costly });
    drawReview();
  }
  if (!answer?.costly.done) study.timer = setTimeout(checkChoices, 3000);
}

// -- Over several games ----------------------------------------------------------------------------
// One game is mostly luck. The same habits over your latest games show what you are good at.
let lately = null,
  latelyKind = null;
async function loadLately() {
  const box = $("#how-you-play");
  if (!box) return;
  try {
    const [answer] = await Promise.all([post({ op: "played" }), benchmarkLoaded()]);
    if (answer.played) lately = answer.played;
  } catch {} // My games works without it.
  drawLately();
}
function drawLately() {
  const box = $("#how-you-play");
  if (box) box.innerHTML = lately ? howYouPlay(lately) : "";
}
const kindNames = { base: "Base game", some: "Some expansions", all: "All expansions" };
function howYouPlay(games) {
  const kinds = Object.keys(kindNames).filter((k) => games.some((g) => kindOf(g.expansions || []) === k));
  if (!kinds.length) return "";
  const of = (k) => games.filter((g) => kindOf(g.expansions || []) === k);
  const kind = kinds.includes(latelyKind) ? latelyKind : kinds.toSorted((a, b) => of(b).length - of(a).length)[0];
  const played = of(kind), half = Math.floor(played.length / 2);
  const mean = (list, h) => average(list.map(h.value).filter((v) => v != null));
  const found = habitsOf((h) => mean(played, h), kind);
  const few = played.length < 3;
  // With six games or more, the newer half shows if a habit is changing.
  const cells = [["You", (h) => h.mine], ...(half >= 3 ? [["Newer half", (h) => mean(played.slice(0, half), h)]] : []), ...(found.some((h) => h.expert != null) ? [["Expert bot", (h) => h.expert]] : [])];
  const weak = found.find((h) => h.mark === "weak");
  return `<section class="how-you-play"><h3>How you play</h3>
 ${kinds.length > 1 ? `<div class="filters">${map(kinds, (k) => `<button type="button" data-cmd="lately:${k}" aria-pressed="${k === kind}" class="${k === kind ? "selected" : ""}">${kindNames[k]} · ${of(k).length}</button>`)}</div>` : ""}
 <p>${played.length > 1 ? `Averages of your last ${played.length} games` : "Your last game"}${kinds.length > 1 ? "" : ` · ${kindNames[kind]}`}. ${few ? "One or two games are mostly luck. Play three to see what is typical for you." : weak ? `<b>Work on this next: ${weak.label.toLowerCase()}.</b> ${weak.tip}` : "No habit is far behind the bots."}</p>
 ${habitRows(few ? found.map((h) => ({ ...h, mark: "" })) : found, cells)}</section>`;
}
