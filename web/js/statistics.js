// Leaderboard → Scores: what good scores look like, from games between bots of known strength (tools/benchmark.py).
// The leaderboard of agents uses the same games to compare the bots with each other.
let benchmark = null,
  mix = "base";
let benchmarkRequest;
// Resolves when the numbers are here, or when they could not be read.
const benchmarkLoaded = () =>
  (benchmarkRequest ||= fetch("/benchmark.json").then((r) => r.json()).then((b) => (benchmark = b)).catch(() => (benchmarkRequest = null)));
async function loadBenchmark() {
  if (await benchmarkLoaded()) {
    if (page === "ranks" && ranking !== "players") records();
  } else notify("Connection lost. Try again.");
}
const levelNames = { neural: "Expert bot", adaptive: "Hard bot", greedy: "Medium bot", random: "Easy bot" };
const sourceNames = { military: "Military", treasury: "Coins", wonders: "Wonder", civilian: "Blue cards", commercial: "Yellow cards", guilds: "Guilds", science: "Science", leaders: "Leaders", cities: "Cities", fleet: "Fleet", naval: "Naval battles", islands: "Islands", babel: "Tower of Babel", edifices: "Edifices" };
// My points in finished games of this kind. Practice counts too, because the score is just as real.
const myPoints = () =>
  hub.records
    .filter((r) => (r.expansions ? (mix === "base" ? !r.expansions.length : r.expansions.length === Object.keys(expand).length - 1) : r.ranked === mix) && !r.variants?.length)
    .flatMap((r) => r.scores.filter((p) => p.name === hub.name).map((p) => p.vp));
function scoresPage() {
  if (!benchmark) {
    loadBenchmark();
    return '<div class="empty">Loading…</div>';
  }
  const b = benchmark[mix], mine = myPoints();
  const levels = Object.entries(b.levels).map(([k, [average, low, high]]) => ({ name: levelNames[k], average, range: `${low}–${high}` }));
  if (mine.length) levels.push({ name: "You", me: true, average: Math.round(mine.reduce((a, x) => a + x, 0) / mine.length), range: count(mine.length, "game") });
  levels.sort((x, y) => y.average - x.average);
  const most = Math.max(...levels.map((l) => l.average));
  const bar = (value, of, cls = "") => `<i class="bar-track"><b class="${cls}" style="width:${Math.max(0, (100 * value) / of)}%"></b></i>`;
  const sources = Object.entries(b.sources).filter(([, v]) => v.some((x) => Math.abs(x) >= 0.5)).sort(([, x], [, y]) => y[0] - y[1] - (x[0] - x[1]));
  const highest = Math.max(...sources.flatMap(([, v]) => v));
  const wonder = ([name, side, , ahead]) => `<li><span>${esc(cityName(name))} <small>${side === "A" ? "Day" : "Night"}</small></span>${bar(ahead, 100)}<b>${Math.round(ahead)}%</b></li>`;
  return `<div class="statistics"><div>
 <section><h2>What is a good score?</h2><p>The average score of each bot, and the range that half of its games fall in.</p>
 <ul class="stat-bars">${map(levels, (l) => `<li${l.me ? ' class="me"' : ""}><span>${l.name} <small>${l.range}</small></span>${bar(l.average, most)}<b>${l.average}</b></li>`)}</ul></section>
 <section><h2>Where winners get ahead</h2><p>Points from each source, between Experts. The biggest advantage is at the top.</p>
 <div class="legend"><span><i class="winner"></i>Winner</span><span><i></i>Other players</span></div>
 <ul class="stat-bars two">${map(sources, ([k, [winner, other]]) => `<li><span>${sourceNames[k]} <small>${signed(Math.round((winner - other) * 10) / 10)}</small></span><div>${bar(winner, highest, "winner")}<b>${winner}</b>${bar(other, highest)}<b>${other}</b></div></li>`)}</ul></section></div><div>
 <section><h2>The score that wins</h2><p>The average winning score between Experts, by number of players.</p>
 <dl class="standing winning">${map(Object.entries(b.winning), ([n, points]) => `<div><dt>${n} players</dt><dd><b>${points}</b></dd></div>`)}</dl></section>
 <section><h2>The strongest Wonders</h2><p>How often each one finishes ahead of another player, between Experts. 50% is average.</p>
 <ul class="stat-bars">${map(b.wonders.slice(0, 7), wonder)}</ul>
 <details><summary>All ${b.wonders.length} sides</summary><ul class="stat-bars">${map(b.wonders.slice(7), wonder)}</ul></details></section></div></div>
 <p class="stat-note">From ${b.games.toLocaleString("en-US")} games between bots, played on ${new Date(benchmark.made + "T12:00").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}. The Expert is the strongest network so far. A better one can find better ways to play, and then these numbers change.</p>`;
}
// How often each entry finishes ahead of each other one. Bots that have not met here yet show their games in the benchmark.
function headToHead() {
  if (!benchmark) return "";
  const shown = byRating().filter((n) => n.bot || n.games).slice(0, 8);
  const levelOf = { "Expert bot": "neural", "Hard bot": "adaptive", "Medium bot": "greedy" };
  const share = (a, b) => {
    for (const [x, y, games, ahead] of arena.met) {
      if (x === a.id && y === b.id) return [games, ahead];
      if (x === b.id && y === a.id) return [games, 100 - ahead];
    }
    if (!a.bot || !b.bot) return null;
    const known = ["base", "all"].map((k) => benchmark[k].ahead[`${levelOf[a.name]} ${levelOf[b.name]}`]).filter(Boolean);
    const games = known.reduce((sum, [n]) => sum + n, 0);
    return games ? [games, Math.round(known.reduce((sum, [n, p]) => sum + n * p, 0) / games)] : null;
  };
  const cell = (a, b) => {
    if (a === b) return '<td class="self"></td>';
    const found = share(a, b);
    return found ? `<td class="${found[1] > 55 ? "above" : found[1] < 45 ? "below" : ""}" title="${esc(a.name)} finishes ahead of ${esc(b.name)} in ${found[1]}% of ${count(found[0], "game")}">${found[1]}%</td>` : "<td>–</td>";
  };
  return `<section class="head-to-head"><h2>Against each other</h2><p>How often the agent in the row finishes ahead of the one in the column.</p>
 <div class="scroll"><table><thead><tr><th><span class="sr">Agent</span></th>${map(shown, (n) => `<th scope="col">${esc(n.name.replace(" bot", ""))}</th>`)}</tr></thead>
 <tbody>${map(shown, (a) => `<tr><th scope="row">${esc(a.name)}</th>${map(shown, (b) => cell(a, b))}</tr>`)}</tbody></table></div></section>`;
}
// A bot's rating in one kind of game before it has played one here.
function benchmarkRating(name, mode) {
  const level = Object.keys(levelNames).find((k) => levelNames[k] === name);
  if (level === "neural") return 2000;
  const share = benchmark?.[mode].ahead[level + " neural"]?.[1] / 100;
  return share ? Math.round(2000 + 400 * Math.log10(share / (1 - share))) : null;
}
