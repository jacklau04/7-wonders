// Run with node tests/replay.mjs. A replay must show the same cities as the game did.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { runInNewContext } from "node:vm";
const read = (name) => readFileSync(new URL("../web/js/" + name, import.meta.url), "utf8");
const core = read("core.js");
const script = [
  "var document = { addEventListener() {}, documentElement: { dataset: {} } }, window = document, state = null, hub = null;",
  core.slice(core.indexOf("const esc ="), core.indexOf("const cityName =")),
  core.match(/^const names = .*$/m)[0],
  ...["artwork.js", "card-data.js", "card-prints.js", "cards.js", "wonders.js", "edifice.js", "babel.js", "armada.js", "people.js", "scores.js", "log.js", "table.js", "replay.js"].map(read),
  "({ replayFrames, logEvent, catalogData })",
].join("\n");
const { replayFrames, logEvent } = runInNewContext(script);
const games = JSON.parse(
  execFileSync("python3", ["-S", fileURLToPath(new URL("replay_games.py", import.meta.url)), "120"], {
    maxBuffer: 1 << 29,
  }),
);
const plain = (value) => JSON.parse(JSON.stringify(value));
let steps = 0,
  penalties = 0;
for (const game of games) {
  const [setup, ...frames] = replayFrames(game);
  assert.deepEqual(plain(setup.cities.map((c) => c.coins)), game.opening);
  assert.equal(frames.length, game.after.length);
  frames.forEach((frame, k) => {
    const rebuilt = frame.cities.map(({ cards, coins, debt, edifice_debt, diplomacy, tokens, board, shipyard }) => ({
      cards,
      coins,
      debt,
      edifice_debt,
      diplomacy,
      tokens: [...tokens].sort((a, b) => a - b),
      stages: board.stages.flatMap((st, i) => (st.built ? [i + 1] : [])),
      fleets: shipyard?.fleets || { red: 0, yellow: 0, blue: 0, green: 0 },
      islands: shipyard?.islands || [],
      naval: shipyard?.tokens || [],
    }));
    assert.deepEqual(plain(rebuilt), game.after[k], `game ${game.seed}, step ${k + 1}: ${frame.title}`);
    assert.doesNotMatch(logEvent(game, frame.event), /undefined|NaN|\[object/);
    steps++;
  });
  // The log names each player once below a failed project, and never repeats the tokens.
  for (const e of game.journal)
    for (const p of (e.edifices || []).filter((p) => p.kind === "failed")) {
      const later = game.journal.filter((x) => x.decision === "penalty" && x.age === e.age);
      const log = [e, ...later].map((x) => logEvent(game, x)).join("");
      const paid = p.penalties.length + later.flatMap((x) => x.moves).length;
      assert.equal(log.match(/class="penalty"/g)?.length || 0, paid);
      if (p.penalties.some((x) => x.tokens)) assert.doesNotMatch(log, /class="log-change[^>]*>(?:(?!<\/div>).)* lost <span class="war-points/);
      penalties += paid;
    }
  assert.deepEqual(plain(frames.at(-1).points), game.cities.map((c) => c.score_breakdown.total));
  assert.deepEqual(plain(frames.at(-1).event.points), plain(frames.at(-1).points));
}
assert.ok(penalties);
console.log(`Verified ${steps} replay steps in ${games.length} games.`);
