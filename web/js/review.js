// The review of a finished game: what separated the players, each one's strengths, and your own turns worth another look.
const study = { seat: null, rival: null, choices: null, of: "", timer: 0 };
const average = (list) => list.reduce((sum, n) => sum + n, 0) / (list.length || 1);
const minus = (n) => String(n).replace("-", "−");
const oneDecimal = (n) => minus(Math.round(n * 10) / 10);

// Everything the public log says about each seat, in numbers.
function gameNumbers(s) {
  const trade = tradeTotals(s);
  const numbers = s.cities.map((c, i) => ({
    ages: [], cards: 0, chains: 0, sold: trade[i].sold, income: trade[i].bank,
    won: c.tokens.filter((v) => v > 0).length,
    lost: c.tokens.filter((v) => v < 0).length,
    stages: c.board.stages.filter((stage) => stage.built).length,
    allStages: c.board.stages.length,
    trade: trade[i].earned - trade[i].paid,
    coins: c.coins,
  }));
  let before = s.opening.map((coins) => Math.floor(coins / 3));
  for (let age = 1; age <= (s.last_age || 3); age++) {
    const last = s.journal.filter((e) => e.age === age && e.points).at(-1);
    if (!last) continue;
    // What only counts when the game is over, such as an ambition, belongs to the last Age.
    const after = age === (s.last_age || 3) ? s.cities.map((c) => c.score_breakdown.total) : last.points;
    numbers.forEach((n, i) => n.ages.push(after[i] - before[i]));
    before = after;
  }
  for (const e of s.journal) {
    for (const m of e.moves) {
      const n = numbers[m.seat];
      if (["build", "free"].includes(m.kind)) n.cards++;
      if (m.kind === "build" && m.chain) n.chains++;
    }
  }
  return numbers;
}

// The points of one player next to those of another, one kind at a time.
// Until you choose, that is the winner, or the second when this player won.
function gapBoard(s, rows, seat, rival) {
  const mine = rows.find((r) => r.seat === seat);
  const others = rows.filter((r) => r.seat !== seat);
  const other = others.find((r) => r.seat === rival) || others.find((r) => !s.teams || r.team !== mine.team);
  const points = (i) => count(minus(rows.find((r) => r.seat === i).breakdown.total), "point");
  const split = (r) => (rows.some((c) => c.debt) ? splitDebt(r, r.breakdown) : r.breakdown);
  const [a, b] = [split(mine), split(other)];
  const gaps = Object.keys(a)
    .filter((k) => k !== "total" && (a[k] || b[k]))
    .map((k) => ({ k, mine: a[k], other: b[k], gap: a[k] - b[k] }))
    .sort((x, y) => y.gap - x.gap);
  const most = Math.max(1, ...gaps.map((g) => Math.abs(g.gap)));
  const total = a.total - b.total;
  const bar = (gap) => `<i style="--share:${Math.abs(gap) / most}"></i>`;
  return `<section class="gap-board"><h4>${logName(s, seat)} against ${logName(s, other.seat)}</h4>
 ${seatPicker(s, others.map((r) => r.seat), "reviewRival", other.seat, points)}
 <p>${total ? `<b>${count(Math.abs(total), "point")} ${total > 0 ? "ahead" : "behind"}</b>. ` : "<b>Equal points</b>. "}The bars show where the difference came from.</p>
 <div class="scroll"><table><thead><tr><th>Points from</th><th>Behind</th><th>Ahead</th><th>${logName(s, seat)}</th><th>${logName(s, other.seat)}</th></tr></thead><tbody>${map(gaps, (g) => `<tr><th scope="row">${categoryLabel(g.k)}</th><td class="behind">${g.gap < 0 ? `<span><b>${signed(g.gap)}</b>${bar(g.gap)}</span>` : ""}</td><td class="ahead">${g.gap > 0 ? `<span>${bar(g.gap)}<b>${signed(g.gap)}</b></span>` : ""}</td><td>${minus(g.mine)}</td><td>${minus(g.other)}</td></tr>`)}</tbody></table></div></section>`;
}

// What this player did better and worse than the others did on average, largest difference first.
function strengths(s, rows, numbers, seat) {
  const others = (value) => average(s.cities.map((_, i) => i).filter((i) => i !== seat).map(value));
  const found = [];
  const compare = (label, value, unit, { worth = 1, from = 4, note = "", rest: other = (n) => `The others: ${n} on average.` } = {}) => {
    const mine = value(seat), rest = others(value), gap = mine - rest;
    if (Math.abs(gap) * Math.abs(worth) >= from) found.push({ worth: gap * worth, label, text: `${note || count(minus(mine), unit)}. ${other(oneDecimal(rest))}` });
  };
  const points = s.cities.map((c) => c.score_breakdown);
  for (const k of Object.keys(points[seat])) if (k !== "total") compare(categories[k] || k, (i) => points[i][k], "point");
  numbers[seat].ages.forEach((_, age) => compare(`Age ${names[age + 1]} as a whole`, (i) => numbers[i].ages[age], "point", { worth: 0.7 }));
  compare("Trade with neighbors", (i) => numbers[i].trade, "coin", { worth: 1 / 3, from: 3, note: `${signed(numbers[seat].trade) || 0} coins` });
  compare("Cards built free through a chain", (i) => numbers[i].chains, "card", { worth: 2 });
  compare("Cards sold for coins", (i) => numbers[i].sold, "card", { worth: -3 });
  compare("Wonder stages", (i) => numbers[i].allStages - numbers[i].stages, "stage", { worth: -4, note: `${numbers[seat].stages} of ${numbers[seat].allStages} built`, rest: (n) => `The others left ${n} unbuilt on average.` });
  const list = (sign) => found.filter((f) => f.worth * sign > 0).sort((a, b) => sign * (b.worth - a.worth)).slice(0, 4);
  const column = (cls, title, items, none) => `<div class="${cls}"><h4>${title}</h4>${items.length ? `<ul>${map(items, (f) => `<li><b>${f.label}</b><span>${f.text}</span></li>`)}</ul>` : `<p>${none}</p>`}</div>`;
  return `<section class="strengths">${column("strong", "Better than the others", list(1), "Nothing stood out.")}${column("weak", "Behind the others", list(-1), "Nothing stood out.")}</section>`;
}

// The same facts for everyone, side by side.
function numbersTable(s, rows, numbers) {
  const line = (label, value, show = (n) => n, best = Math.max) => {
    const all = rows.map((r) => value(numbers[r.seat]));
    const top = best(...all), differ = all.some((v) => v !== top);
    return `<tr><th scope="row">${label}</th>${map(all, (v) => `<td class="${differ && v === top ? "row-best" : ""}">${show(v)}</td>`)}</tr>`;
  };
  const ages = numbers[0].ages.map((_, age) => line(`Points in Age ${names[age + 1]}`, (n) => n.ages[age], (v) => signed(v) || 0));
  return `<details class="numbers"><summary>All players in numbers</summary><div class="scroll"><table class="score-sheet"><thead><tr><th></th>${map(rows, (r) => `<th>${logName(s, r.seat)}</th>`)}</tr></thead><tbody>${ages.join("")}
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
  const head = `<h4>Your turns worth another look</h4>`;
  if (!r) return `<section class="choices-board">${head}<p>Play your doubtful turns to the end with another card, and see which choice was better. It takes a few minutes. Only you see the result.</p><div class="actions">${btn("Check my choices", "checkChoices")}</div>${how}</section>`;
  const move = (label, m, t) => `<div><small>${label}</small>${m.kind === "skip" ? "<b>Skip</b>" : `${card(m.name, "info", true, catalogData)}<b>${moveWord(m.kind, t.decision)} ${esc(m.name)}</b>`}</div>`;
  const turn = (t) => `<li class="${t.gain > 0 ? "cost" : "good"}"><header><b>Age ${names[t.age]} · ${t.decision === "recruit" ? "Leaders" : `Turn ${t.turn}`}</b><strong>${t.gain > 0 ? `Cost you about ${count(Math.round(t.gain), "point")}` : `Your choice was about ${count(Math.round(-t.gain), "point")} better`}</strong></header>
 <div class="versus-cards">${move("You", t.chose, t)}${move(t.gain > 0 ? "Better" : "The Expert’s idea", t.other, t)}</div><details><summary>The hand you had</summary><p>${t.hand.map(esc).join(", ")}</p></details>${t.gain > 0 ? btn("Try again from here", "branch:" + t.step) : ""}</li>`;
  const turns = [...(r.turns || [])].sort((a, b) => b.gain - a.gain);
  const progress = r.done ? "" : `<p class="checking" role="status">${r.waiting ? "Another review is running. Yours is next." : r.of ? `Checking turn ${Math.min(r.checked + 1, r.of)} of ${r.of}. You can leave this page and come back.` : "Finding the doubtful turns."}</p>${r.of ? `<progress max="${r.of}" value="${r.checked}"></progress>` : ""}`;
  const result = !r.done
    ? ""
    : `<p>You and the Expert chose the same in <b>${r.agreed} of ${r.total}</b> turns. ${r.checked ? `${count(r.checked, "other turn")} ${r.checked === 1 ? "was" : "were"} played out. ` : ""}${turns.length ? "These made a clear difference." : "None of your choices made a clear difference for the worse."}</p>`;
  return `<section class="choices-board">${head}${progress}${result}${turns.length ? `<ol>${map(turns, turn)}</ol>` : ""}${how}</section>`;
}
function reviewBoard(s) {
  if (s.siege || !s.journal?.some((e) => e.points)) return "";
  const [rows] = scoreRows(s), numbers = gameNumbers(s);
  const me = mySeat(s);
  const seat = study.of === gameOf(s) && study.seat != null ? study.seat : me >= 0 ? me : rows[0].seat;
  return `<section class="review-board"><div class="bar"><h3>Review of this game</h3>${seatPicker(s, rows.map((r) => r.seat), "reviewSeat", seat)}</div>
 ${strengths(s, rows, numbers, seat)}
 ${gapBoard(s, rows, seat, study.of === gameOf(s) ? study.rival : null)}
 ${numbersTable(s, rows, numbers)}
 ${seat === me ? choicesBoard(s) : ""}</section>`;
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
  if (study.of !== gameOf(state)) Object.assign(study, { seat: null, rival: null, choices: null, of: gameOf(state) });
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
