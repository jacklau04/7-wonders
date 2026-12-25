// Points: what counts now, the final table and saved results.
// Partners sit side by side: seats 0-1, 2-3 and 4-5.
const mateOf = (s, i) => (s.teams ? i ^ 1 : null);
// The points and coins that decide a place: a player's own, or both partners' together.
function sideTotal(rows, row) {
  const team = row.team == null ? [row] : rows.filter((r) => r.team === row.team);
  const add = (value) => team.reduce((sum, r) => sum + value(r), 0);
  return { points: add((r) => r.breakdown.total), coins: add((r) => r.coins) };
}
// Best first. Partners stay next to each other.
function ranked(rows) {
  const of = new Map(rows.map((r) => [r, sideTotal(rows, r)]));
  return [...rows].sort((a, b) => {
    const [x, y] = [of.get(a), of.get(b)];
    return y.points - x.points || y.coins - x.coins || (a.team ?? 0) - (b.team ?? 0) || b.breakdown.total - a.breakdown.total || b.coins - a.coins;
  });
}
// A place for every row of a ranked list, shared by partners and by equal scores.
function rowPlaces(rows) {
  const totals = rows.map((r) => sideTotal(rows, r));
  return totals.map((t) => {
    const first = totals.findIndex((o) => o.points === t.points && o.coins === t.coins);
    return 1 + (rows[0].team == null ? first : first / 2);
  });
}
const teamsIn = (rows) => rows.filter((r, i) => rows.findIndex((o) => o.team === r.team) === i).map((r) => rows.filter((o) => o.team === r.team));
// The match history names the teams under the players.
const teamLine = (scores) =>
  scores[0].team == null
    ? ""
    : `<p>${teamsIn(scores).map((pair) => `${pair.map((p) => esc(p.name)).join(" & ")} <b>${pair.reduce((sum, p) => sum + p.vp, 0)}</b>${pair[0].won ? " ★" : ""}`).join(" &nbsp; ")}</p>`;
// What a card in hand would do for you with the table as it stands.
function valueNow(s, n) {
  const o = s.outlook?.[n];
  if (!o) return "";
  const me = s.cities[s.me],
    rows = [];
  const name = (i) => (i === s.me ? "You" : esc(s.cities[i].name));
  if (o.ends)
    rows.push(
      `<div class="warning"><b>${warPoints(o.points)} VP</b><span>${esc(o.ends)} gives 7 VP only while she is your one Leader. A second Leader ends that.</span></div>`,
    );
  else if (o.coins || (o.points && !["blue", "green"].includes(s.cards[n].color)))
    rows.push(
      `<div>${[o.coins && medallion(o.coins, "gold"), o.points && medallion(o.points)].filter(Boolean).join("")}${Object.keys(o.counts || {}).length > 1 ? `<span class="tally">${map(Object.entries(o.counts), ([i, k]) => `<span>${name(+i)} <b>${k}</b></span>`)}</span>` : ""}</div>`,
    );
  if (o.science[0] !== o.science[1])
    rows.push(
      `<div><span class="tally"><span>Science <b>${o.science[0]}</b> → <b>${o.science[1]}</b></span></span>${medallion(o.science[1] - o.science[0])}</div>`,
    );
  if (o.shields)
    rows.push(
      `<div class="wars"><span>You <b>${me.shields + o.shields}</b> ${piece("shield")}</span>${map([seatOn(s, "left"), seatOn(s, "right")].filter((i) => i !== mateOf(s, s.me)), (i) => `<span>${name(i)} ${conflictTag(s, i, o.shields)}</span>`)}</div>`,
    );
  return rows.length
    ? `<div class="for-you"><b>Worth now</b>${rows.join("")}</div>`
    : "";
}
const pointsGained = (n) => (n ? `<strong>${signed(n)} VP</strong>` : "");
// Starts from the symbols you can see on the cards and the Wonder, then adds each
// flexible effect with the points it brings. The server has already picked the best use.
function scienceSteps(d) {
  const own = { ...d.counts };
  const flexible = [
    ["Copied from neighbors", d.copied],
    ["Most common symbol", d.majority],
    ["Any symbol", d.free],
    ["Enheduanna", d.doubled && [d.doubled]],
  ].filter(([, symbols]) => symbols);
  for (const [, symbols] of flexible) for (const k of symbols) own[k]--;
  const [from, to] = d.swap || [];
  if (from) {
    own[from]++;
    own[to]--;
  }
  const worth = (n) =>
    Object.values(n).reduce((sum, x) => sum + x * x, 0) + Math.min(...Object.values(n)) * d.bonus;
  const now = { ...own };
  const gain = (change) => {
    const before = worth(now);
    change();
    return worth(now) - before;
  };
  const effects = flexible.map(([who, symbols]) => [
    who,
    symbols.length
      ? map(symbols, (k) => `+1 ${piece(k)} `)
      : "Nothing, because they have no green cards",
    gain(() => symbols.forEach((k) => now[k]++)),
  ]);
  if (d.swap)
    effects.push([
      "Aganice",
      from ? `1 ${piece(from)} counts as ${piece(to)}` : "No swap gives more points",
      gain(() => {
        if (!from) return;
        now[from]--;
        now[to]++;
      }),
    ]);
  return { own, sets: Math.min(...Object.values(own)), base: worth(own), effects };
}
function scienceLine(c) {
  const d = c.science_detail || c.science;
  if (!d?.counts) return "";
  const { own, sets, base, effects } = scienceSteps(d);
  const parts = Object.entries(own)
    .filter(([, n]) => n)
    .map(([k, n]) => `<span>${piece(k)} ${n}²</span>`);
  if (sets) parts.push(`<span>${count(sets, "set")} × ${d.bonus}</span>`);
  const notes = map(effects, ([who, note, gain]) => `<li><b>${who}</b> ${note} ${pointsGained(gain)}</li>`);
  return `<div class="science-line"><b>Science</b> ${parts.join(" + ") || "No symbols yet"} <strong>= ${base} VP</strong></div>${notes ? `<ul class="science-notes">${notes}<li><b>Total</b> <strong>${d.points} VP</strong></li></ul>` : ""}`;
}
// How a built card counts at this moment, for the ones that depend on others.
function countsNow(s, c, n) {
  const d = c.science_detail;
  if (!d) return "";
  const who = printFor(n).effects.some((e) => e.type === "science_copy") ? "Copied from neighbors" : n;
  const step = scienceSteps(d).effects.find(([name]) => name === who);
  return step
    ? factRow("Right now", `<span class="science-now">${step[1]} ${pointsGained(step[2])}</span>`)
    : "";
}
const categories = {
  military: "Military",
  treasury: "Treasury",
  debt: "Debt",
  wonders: "Wonder",
  civilian: "Civilian",
  commercial: "Commercial",
  guilds: "Guilds",
  science: "Science",
  leaders: "Leaders",
  cities: "Cities",
  fleet: "Fleet",
  naval: "Naval",
  islands: "Islands",
  babel: "Babel",
  edifices: "Edifice",
  total: "Total",
};
// Categories that only count with their expansion.
const optional = ["leaders", "cities", "fleet", "naval", "islands", "babel", "edifices"];
const guides = {
  military: "Victory tokens minus defeat tokens",
  treasury: "One point per three coins",
  debt: "Each debt token worth one coin subtracts one point",
  wonders: "Completed stages and buried Leaders",
  civilian: "Points on blue cards",
  commercial: "Endgame bonuses on yellow cards",
  guilds: "Guild bonuses, including copied guilds",
  science: "Squared counts of each symbol plus complete sets",
  leaders: "Bonuses from recruited and copied Leaders",
  cities: "Points from black cards",
  fleet: "Points on the blue track of your shipyard",
  naval: "Naval victory tokens minus defeat tokens",
  islands: "Points on the islands you found",
  babel: "2, 5 or 10 points for 1, 2 or 3 tiles you laid",
  edifices: "Rewards of the Edifices you joined, minus debt from failed ones",
  total:
    "Highest score wins. More coins break a tie. Equal scores and coins share the win. In teams, both partners’ points and coins are added.",
};
const myColumn = (c) =>
  typeof hub !== "undefined" && hub?.name === c.name ? "my-column" : "";
function categoryLabel(key) {
  return `<span class="score-key" data-category="${esc(key)}" title="${esc(guides[key])}">${esc(categories[key] || key)}</span>`;
}
function splitDebt(c, breakdown) {
  // Debt is already deducted from treasury by the scoring engine.
  return {
    ...breakdown,
    treasury: Math.floor(c.coins / 3),
    debt: -(c.debt || 0),
  };
}
function cityScores(c) {
  const scores = c.debt ? splitDebt(c, c.score_breakdown) : c.score_breakdown;
  const earned = Object.entries(scores).filter(
    ([key, value]) => key !== "total" && value,
  );
  if (!earned.length) return "";
  const most = Math.max(1, ...earned.map(([, value]) => value));
  return `<div class="city-points">${map(
    earned,
    ([key, value]) =>
      `<span style="--share:${Math.max(0, value) / most}">${categoryLabel(key)}<b>${value}</b></span>`,
  )}
    </div>`;
}
// A city in numbers. The cards and stages themselves are on the board above it.
function citySummary(c) {
  const science = Object.values(c.science_detail?.counts || c.science).some(Boolean) || c.science_wilds;
  const facts = [
    ["Coins", coinCount(c.coins)],
    debtOf(c) && ["Debt", `<span class="war-points loss">−${debtOf(c)}</span> VP at the end`],
    ["Shields", `${c.shields} ${piece("shield")}${c.diplomacy ? `${emblem("c37")} skips the next military conflict` : ""}`],
    ["Military tokens", c.tokens.length ? map(c.tokens, (v) => warPoints(v)) : "None yet"],
    ["Makes", resources(c)],
  ].filter(Boolean);
  return `<div class="city-summary">
 <section><h4>Points so far</h4>${cityScores(c) || "<p>No points yet.</p>"}</section>
 <section><h4>City</h4>${map(facts, ([label, value]) => factRow(label, value))}</section>
 ${science ? `<section><h4>Science</h4>${scienceTable(c)}</section>` : ""}</div>`;
}
// Each symbol squared, then the complete sets, then what flexible effects add.
function scienceTable(c, title = "Total") {
  const d = c.science_detail || c.science;
  const { own, sets, effects } = scienceSteps(d);
  const rows = Object.entries(own)
    .filter(([, n]) => n)
    .map(([k, n]) => factRow(piece(k).repeat(n), `${n} × ${n} <b>= ${n * n} VP</b>`));
  if (sets) rows.push(factRow(map(["compass", "gear", "tablet"], (k) => piece(k)), `${count(sets, "set")} × ${d.bonus} <b>= ${sets * d.bonus} VP</b>`));
  rows.push(...effects.map(([who, note, gain]) => factRow(who, `${note} ${pointsGained(gain)}`)));
  return `<div class="science-table">${rows.join("")}${factRow(title, `<strong>${d.points} VP</strong>`)}</div>`;
}
function scoreKeys(rows, keys) {
  return keys.includes("cities") || rows.some((c) => c.debt)
    ? keys.flatMap((k) => (k === "total" ? ["debt", "total"] : [k]))
    : keys;
}
function scoreTable(rows, keys) {
  keys = scoreKeys(rows, keys);
  if (keys.includes("debt")) {
    // The engine includes debt in treasury. Separate it once for display.
    rows = rows.map((c) => ({
      ...c,
      breakdown: splitDebt(c, c.breakdown),
    }));
  }
  const place = rowPlaces(rows),
    teams = rows[0].team == null ? "" : `<tr class="team-total"><th scope="row">Team</th>${map(teamsIn(rows), (pair) => `<td colspan="${pair.length}">${sideTotal(rows, pair[0]).points}<small>${sideTotal(rows, pair[0]).coins} coins</small></td>`)}</tr>`;
  return `<div class="scroll"><table class="score-sheet"><thead><tr><th>Category</th>${map(rows, (c, i) => `<th class="${myColumn(c)}">${place[i]}. ${esc(c.name)}<small>${c.wonder ? esc(cityName(c.wonder)) + " · " : ""}${c.coins} coins</small></th>`)}</tr></thead><tbody>${map(
    keys,
    (k) => {
      const best = Math.max(...rows.map((c) => c.breakdown[k]));
      return `<tr data-category="${esc(k)}"><th scope="row">${categoryLabel(k)}</th>${map(rows, (c) => `<td class="${myColumn(c)} ${c.breakdown[k] === best && best > 0 ? "row-best" : ""}">${c.breakdown[k]}</td>`)}</tr>`;
    },
  )}${teams}</tbody></table></div><p class="score-note">Shaded cells are the best in their row.</p>`;
}
function scoreGuide(rows, keys) {
  keys = scoreKeys(rows, keys);
  const paid = (c) => {
    const coins = Math.floor(c.coins / 3);
    return factRow("Coins", `${c.coins} ÷ 3 <b>= ${coins} VP</b>`) +
      (c.debt ? factRow("Debt", `${count(c.debt, "point")} lost <b>= −${c.debt} VP</b>`) : "");
  };
  return `<details class="score-guide"><summary>How the points add up</summary>
 <dl>${map(keys, (k) => `<dt>${categoryLabel(k)}</dt><dd>${guides[k]}</dd>`)}</dl>
 <h4>Coins and science, player by player</h4>
 <div class="worked">${map(rows, (c) => `<section><h5>${esc(c.name)}</h5>${paid(c)}${(c.science_detail || c.science)?.counts ? scienceTable(c, "Science") : ""}</section>`)}</div></details>`;
}
const cityRows = (s) =>
  s.cities.map((c, seat) => ({ ...c, seat, breakdown: c.score_breakdown, ...(s.teams ? { team: seat >> 1 } : {}) }));
// Every city by points, with the categories this game uses.
function scoreRows(s) {
  const rows = ranked(cityRows(s));
  const keys = Object.keys(rows[0].breakdown).filter(
    (k) =>
      !optional.includes(k) ||
      s.expansions.includes({ edifices: "edifice", fleet: "armada", naval: "armada", islands: "armada" }[k] || k) ||
      rows.some((c) => c.breakdown[k]),
  );
  return [rows, keys];
}
function scorePanel(s) {
  const [rows, keys] = scoreRows(s);
  modal(
    `<div class="score-panel"><h2>Points so far</h2><p>What everyone would score if the game ended now.</p>${scoreTable(rows, keys)}${scoreGuide(rows, keys)}</div>`,
  );
}
function standings(s) {
  const [rows, keys] = scoreRows(s);
  // Each side is one player, or two partners.
  const sides = (s.teams ? teamsIn(rows) : rows.map((c) => [c])).map((pair) => ({
    name: pair.map((c) => esc(c.name)).join(s.teams ? " and " : ""),
    ...sideTotal(rows, pair[0]),
  }));
  const best = sides[0],
    top = sides.filter((side) => side.coins === best.coins && side.points === best.points);
  return `<section class="final"><div class="bar"><div><h2>${top.map((side) => side.name).join(" & ")} ${top.length > 1 ? "tie" : s.teams ? "win" : "wins"}</h2>${top.length > 1 ? "Shared victory · equal points and coins" : sides[1].points === best.points ? "Won on coins · " + best.coins + " to " + sides[1].coins : ""}</div><div class="actions">${btn("Watch replay", "replayLog")}${btn("Save log", "saveLog")}${s.watching ? "" : s.me === 0 ? btn("Rematch", "rematch", "primary") : s.players[0].away ? "The host left. Create a new game to play again." : "Waiting for the host to start a rematch"}</div></div>${scoreTable(rows, keys)}${scoreGuide(rows, keys)}</section>`;
}
function savedScores(r) {
  if (!r.scores.every((p) => p.breakdown)) return "";
  const keys = Object.keys(r.scores[0].breakdown).filter(
    (k) =>
      !optional.includes(k) ||
      r.scores.some((p) => p.breakdown[k]),
  );
  return `<details><summary>Score by category</summary>${scoreTable(r.scores, keys)}${scoreGuide(r.scores, keys)}</details>`;
}
