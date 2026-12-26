// Points: what counts now, the final table and saved results.
// Whether a game counts, in the same words and colors everywhere.
// What a game does to the ratings.
const countsText = (s) =>
  s.variants?.includes("siege") ? "A siege does not change your rating, because everyone wins or loses together." : s.ranked ? `This game counts for two ratings: All games and Ranked, ${rankedModes[s.ranked].toLowerCase()}.` : "This game counts for your rating under All games.";
const rankedModes = { base: "Base game", all: "All expansions" };
const rankedBadge = (mode) => `<span class="kind-badge ${mode ? "ranked" : ""}">${mode ? "Ranked · " + rankedModes[mode] : "Normal"}</span>`;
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
const guildCount = (g) => `${g.points < g.counts ? `${g.counts}, but at most ${g.points} ` : ""}<b>= ${g.points} VP</b>`;
// How a built card counts at this moment, for the ones that depend on others.
function countsNow(s, c, n) {
  const guild = c.guild_detail?.find((g) => g.name === n);
  if (guild) return factRow(s.phase === "finished" ? "In this game" : "Right now", guildCount(guild));
  const d = c.science_detail;
  if (!d) return "";
  const who = printFor(n).effects.some((e) => e.type === "science_copy") ? "Copied from neighbors" : n;
  const step = scienceSteps(d).effects.find(([name]) => name === who);
  return step
    ? factRow("Right now", `<span class="science-now">${step[1]} ${pointsGained(step[2])}</span>`)
    : "";
}
// What a card in your hand would give you at this moment, when the card alone does not say it:
// it counts something, or your other cards add to it.
function gainNow(s, n) {
  const gain = s.outlook?.[n];
  if (!gain) return null;
  const effects = printFor(n, s).effects;
  const printed = (type, key) => effects.reduce((sum, e) => sum + (e.type === type ? e[key] || 0 : 0), 0);
  const [coins, points] = [printed("coins", "amount"), printed("victory_points", "points") + printed("gain_token", "value")];
  const counts = effects.some((e) => ["tally", "science"].includes(e.type));
  // These score only under a condition, so a 0 is worth showing too.
  const conditional = effects.some((e) => ["commercial_points", "color_sets", "science_set_bonus", "color_variety"].includes(e.type) || (e.type === "special" && /^\d+ VP/.test(e.description)));
  if (!counts && !conditional && gain.coins === coins && gain.points === points) return null;
  const tally = effects.find((e) => e.type === "tally"), sum = [];
  const more = { coins: 0, points: 0 };
  if (tally && gain.counts) {
    const total = Object.values(gain.counts).reduce((a, b) => a + b, 0);
    for (const [seat, k] of Object.entries(gain.counts)) sum.push(`${isYou(s, +seat) ? "You" : esc(s.cities[seat].name)} <b>${k}</b>`);
    more.coins = gain.coins - coins - total * (tally.coins_each || 0);
    more.points = gain.points - points - Math.min(tally.limit || Infinity, total * (tally.vp_each || 0));
  }
  const [before, after] = gain.science || [0, 0];
  if (!tally && before !== after) {
    more.coins = gain.coins - coins;
    more.points = gain.points - points - (after - before);
  }
  return { ...gain, sum, more, tally };
}
const gainParts = (g) => [
  (g.coins || g.tally?.coins_each) && coinCount(g.coins),
  (g.points || !g.coins && !g.tally?.coins_each) && `${g.points < 0 ? "−" : ""}${count(Math.abs(g.points), "point")}`,
].filter(Boolean);
function gainRow(s, n) {
  const g = gainNow(s, n);
  if (!g) return "";
  const [before, after] = g.science || [0, 0];
  const each = g.tally && [g.tally.coins_each, g.tally.vp_each].filter(Boolean);
  const times = each?.length === 1 && each[0] > 1 ? ` × ${each[0]}` : "";
  const how = g.sum.length ? (times && g.sum.length > 1 ? `(${g.sum.join(" + ")})` : g.sum.join(" + ")) + times : before !== after ? `Science <b>${before}</b> → <b>${after}</b>` : "";
  const more = [g.more.coins > 0 && coinCount(g.more.coins), g.more.points > 0 && count(g.more.points, "point")].filter(Boolean);
  return `<div class="gain-now"><span><small>Right now</small>${how}</span><span class="total">${how ? "= " : ""}${gainParts(g).join(" and ")}</span>${more.length ? `<p>${more.join(" and ")} of this from your other cards</p>` : ""}${g.ends ? `<p>${esc(g.ends)} stops scoring</p>` : ""}</div>`;
}
// The same total on the card in your hand.
function gainBadge(s, n) {
  const g = gainNow(s, n);
  return g ? `<span class="gain-badge">${map(gainParts(g), (part) => `<span>${/^−/.test(part) ? "" : "+"}${part.replace(/ points?$/, " VP")}</span>`)}</span>` : "";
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
  ambitions: "Ambition",
  total: "Total",
};
// Categories that only count with their expansion.
const optional = ["leaders", "cities", "fleet", "naval", "islands", "babel", "edifices", "ambitions"];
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
  ambitions: "6 points for reaching your secret goal",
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
    teams = rows[0].team == null ? "" : `<tr class="team-total"><th scope="row">Team</th>${map(teamsIn(rows), (pair) => `<td colspan="${pair.length}">${sideTotal(rows, pair[0]).points}<small>${count(sideTotal(rows, pair[0]).coins, "coin")}</small></td>`)}</tr>`;
  return `<div class="scroll"><table class="score-sheet" style="--players:${rows.length}"><thead><tr><th>Category</th>${map(rows, (c, i) => `<th class="${myColumn(c)}">${place[i]}. ${esc(c.name)}<small>${c.wonder ? `<span>${esc(cityName(c.wonder))} · </span>` : ""}${count(c.coins, "coin")}</small></th>`)}</tr></thead><tbody>${map(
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
 <h4>Coins, guilds and science, player by player</h4>
 <div class="worked">${map(rows, (c) => `<section><h5>${esc(c.name)}</h5>${paid(c)}${map(c.guild_detail || [], (g) => factRow(esc(g.name), guildCount(g)))}${(c.science_detail || c.science)?.counts ? scienceTable(c, "Science") : ""}</section>`)}</div></details>`;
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
    `<div class="score-panel"><h2>Scores so far</h2><p>What everyone would score if the game ended now.</p>${scoreTable(rows, keys)}${scoreGuide(rows, keys)}</div>`,
  );
}
// Who won, in plain text, and what decided it.
function resultText(s, rows) {
  if (s.siege) return [s.siege.walls ? "You held the walls together" : "The empire won", count(s.siege.walls, "wall") + " left standing"];
  // Each side is one player, or two partners.
  const sides = (s.teams ? teamsIn(rows) : rows.map((c) => [c])).map((pair) => ({
    name: pair.map((c) => c.name).join(s.teams ? " and " : ""),
    ...sideTotal(rows, pair[0]),
  }));
  const best = sides[0],
    top = sides.filter((side) => side.coins === best.coins && side.points === best.points);
  return [
    `${top.map((side) => side.name).join(" & ")} ${top.length > 1 ? "tie" : s.teams ? "win" : "wins"}`,
    top.length > 1 ? "Shared victory · equal points and coins" : sides[1].points === best.points ? "Won on coins · " + best.coins + " to " + sides[1].coins : "",
  ];
}
// What every city paid its neighbors for resources through the game, what they paid it, and what the bank gave it.
function tradeTotals(s) {
  const cities = s.cities.map((_, seat) => ({ seat, paid: 0, earned: 0, bank: 0, sold: 0, to: {}, from: {} }));
  for (const e of s.journal || []) {
    for (const d of e.changes || []) cities[d.seat].bank += d.income || 0;
    for (const m of e.moves || []) if (m.kind === "discard" && !m.sail) cities[m.seat].sold++;
    for (const [buyer, seller, coins] of e.trades || []) {
      if (!coins) continue;
      cities[buyer].paid += coins;
      cities[seller].earned += coins;
      cities[buyer].to[seller] = (cities[buyer].to[seller] || 0) + coins;
      cities[seller].from[buyer] = (cities[seller].from[buyer] || 0) + coins;
    }
  }
  return cities;
}
function tradeBoard(s, rows) {
  const totals = tradeTotals(s);
  const most = Math.max(...totals.map((t) => Math.max(t.paid, t.earned, t.bank)));
  if (!most) return "";
  const net = (t) => t.earned - t.paid;
  const order = [...totals].sort((a, b) => net(b) - net(a));
  const [best, worst] = [order[0], order.at(-1)];
  const name = (seat) => esc(s.players[seat].name);
  const worth = (n) => (n >= 3 ? `, worth ${count(Math.floor(n / 3), "point")}` : "");
  const partners = (t, list) => Object.entries(list).map(([seat, coins]) => `${name(seat)} ${coins}`).join(", ") || "Nobody";
  const bar = (side, coins, label) => `<span class="${side}" title="${label}"><b>${coins}</b><i style="--share:${coins / most}"></i></span>`;
  const row = (t) => `<tr class="${myColumn(s.cities[t.seat])}"><th scope="row">${avatar(s.players[t.seat].avatar ?? t.seat)}<span>${name(t.seat)}</span></th>
 <td>${bar("paid", t.paid, "Paid to " + partners(t, t.to))}<small>${partners(t, t.to)}</small></td>
 <td>${bar("earned", t.earned, "Earned from " + partners(t, t.from))}<small>${partners(t, t.from)}</small></td>
 <td>${bar("earned", t.bank, "Earned from the bank")}<small>${t.sold ? `${count(t.sold, "card")} sold` : ""}</small></td>
 <td class="net">${signed(net(t))}</td></tr>`;
  const story = net(best) > 0
    ? `<b>${name(best.seat)}</b> gained the most in trade: ${count(net(best), "coin")} more than they paid${worth(net(best))}. <b>${name(worst.seat)}</b> lost the most: ${count(-net(worst), "coin")}${worth(-net(worst))}.`
    : "No one gained or lost coins in trade.";
  return `<section class="trade-board"><h3>Coins paid and earned</h3><p>${story}</p>
 <div class="scroll"><table><thead><tr><th>Player</th><th>Paid to neighbors</th><th>From neighbors</th><th>From the bank</th><th>Trade balance</th></tr></thead><tbody>${map(order, row)}</tbody></table></div></section>`;
}
// How this game moved everyone's place on the leaderboard. Bots have a fixed rating.
function ratingBoard(s, rows) {
  if (!s.ratings?.some(Boolean)) return "";
  const levels = { neural: "Expert bot", adaptive: "Hard bot", greedy: "Medium bot", random: "Easy bot", warlord: "Warlord bot", merchant: "Merchant bot", scholar: "Scholar bot" };
  return `<section class="rating-board"><h3>Ratings after this game</h3><ul>${map(rows.filter((c) => s.ratings[c.seat]), (c) => {
    const [before, after] = s.ratings[c.seat],
      p = s.players[c.seat],
      change = after - before;
    return `<li>${avatar(p.avatar ?? c.seat)}<span><b>${esc(p.name)}</b><small>${p.bot ? `${levels[p.strategy || "adaptive"]}, fixed` : `Before ${before}`}</small></span><strong>${after}</strong>${p.bot ? "" : `<em class="${change > 0 ? "up" : change < 0 ? "down" : ""}">${change ? signed(change) : "±0"}</em>`}</li>`;
  })}</ul><p>You gain when you do better than your rating predicts against this table. Losing to an Expert bot costs little, and beating one earns a lot.</p></section>`;
}
function standings(s) {
  const [rows, keys] = scoreRows(s);
  const [head, note] = resultText(s, rows);
  return `<section class="final"><div class="bar"><div><h2>${esc(head)}</h2>${note}${mySeat(s) < 0 || s.siege ? "" : resultLine(s, rows, mySeat(s))}<p class="counts">${s.solo ? "Practice game. It does not change your rating." : `${rankedBadge(s.ranked)} ${countsText(s)}`}</p></div><div class="actions">${btn("Watch replay", "replayLog")}${btn("Save log", "saveLog")}${s.watching ? "" : s.me === 0 ? btn("Rematch", "rematch", "primary") : s.players[0].away ? "The host left. Create a new game to play again." : "Waiting for the host to start a rematch"}</div></div>${scoreTable(rows, keys)}${scoreGuide(rows, keys)}${reviewBoard(s)}${tradeBoard(s, rows)}${ratingBoard(s, rows)}</section>`;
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
