// Run with node tests/cards.mjs. No browser or external modules required.
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { runInNewContext, Script } from "node:vm";
const read = (path) =>
  readFileSync(new URL("../" + path, import.meta.url), "utf8");
const publicFiles = ["js/card-prints.js", "js/cards.js", "js/core.js"].map((n) =>
  read("web/" + n),
);
const helpers = publicFiles[2].slice(
  publicFiles[2].indexOf("const esc ="),
  publicFiles[2].indexOf("const cityName ="),
);
const state = { cards: {}, age: 2, actions: [] };
const deck = ["base", "cities", "leaders", "promos", "armada"].flatMap(
  (name) =>
    JSON.parse(read("seven_wonders/engine/cards/data/" + name + ".json")).cards,
);
for (const item of deck)
  state.cards[item.name] = {
    color: item.color,
    text: ["Cost: free", "Free if you own Library", "3 Victory pts"],
  };
const {
  card,
  stats,
  stageSymbols,
  prints,
  cityView,
  choicesFor,
  standings,
  scienceLine,
  scienceSteps,
  priceTag,
  hintText,
  cardActions,
  stageRewards,
  cityScores,
  savedScores,
  lossChoice,
  paintedScenes,
  cardLines,
  plain,
  details,
  boardNotes,
  stageForms,
  projectFacts,
  projectArt,
  navalNow,
  conflictWith,
  gameNumbers,
  othersAround,
  tradeBoard,
  scoreRows,
  gainRow,
  gainBadge,
  gapBoard,
  habitsOf,
  howYouPlay,
  inShort,
  resultLine,
} = runInNewContext(
  [
    helpers,
    read("web/js/artwork.js"),
    ...publicFiles.slice(0, 2),
    publicFiles[2].slice(
      publicFiles[2].indexOf("const cityName ="),
      publicFiles[2].indexOf("const expand ="),
    ),
    read("web/js/wonders.js"),
    read("web/js/edifice.js"),
    read("web/js/babel.js"),
    read("web/js/card-data.js"),
    read("web/js/voices.js"),
    read("web/js/armada.js"),
    read("web/js/people.js"),
    read("web/js/scores.js"),
    read("web/js/log.js"),
    read("web/js/table.js"),
    read("web/js/review.js"),
    "({card,stats,stageSymbols,prints,cityView,choicesFor,standings,scienceLine,scienceSteps,priceTag,hintText,cardActions,stageRewards,cityScores,savedScores,lossChoice,paintedScenes,cardLines,plain,details,boardNotes,stageForms,projectFacts,projectArt,navalNow,conflictWith,gameNumbers,othersAround,tradeBoard,habitsOf,howYouPlay,inShort,resultLine,scoreRows,gainRow,gainBadge,gapBoard})",
  ].join("\n"),
  {
    state,
    document: { documentElement: { dataset: {} }, addEventListener() {} },
    icon: () => "",
    window: { addEventListener() {} },
    localStorage: {
      getItem() {
        return null;
      },
    },
    names: ["", "I", "II", "III"],
    // Cards sold, free cards, coins from trade, points in Age II and Age III.
    benchmark: { habits: { base: { adaptive: [2, 1, 0, 10, 20], neural: [1, 2, 5, 15, 30] } } },
  },
);
// Our own pictures tell a few effects in words where the printed card has a symbol.
const printed = read("web/js/artwork.js").includes("const printedArt = true;");
function verify(html) {
  assert.doesNotMatch(html, printed ? /undefined|NaN|Free if you own|class="power"/ : /undefined|NaN|Free if you own/);
  for (const [, path] of html.matchAll(
    /(?:src="|url\("?)([\w/.-]+\.(?:png|jpg))/g,
  ))
    assert.ok(existsSync(new URL("../web/" + path, import.meta.url)), path);
}
for (const item of deck) {
  const n = item.name;
  const data = prints[n];
  assert.ok(data, n);
  assert.deepEqual(JSON.parse(JSON.stringify(data.effects)), item.effects, n);
  assert.equal(data.coins || 0, item.cost?.coins || 0, n);
  assert.deepEqual(
    Array.from(data.cost || []).sort(),
    Object.entries(item.cost?.resources || {})
      .flatMap(([key, count]) => Array(count).fill(key))
      .sort(),
    n,
  );
  assert.equal(data.requires, item.chain_requires, n);
  assert.deepEqual(Array.from(data.chains || []), item.chain_enables || [], n);
  verify(card(n, "card:0"));
}
const tokens = stats({
  coins: 3,
  shields: 5,
  score_breakdown: { science: 7 },
  tokens: [-1, 1, -1, 3, 5],
  debt: 2,
});
verify(tokens);
// Strength, war points and debt each have their own named cell.
for (const [label, value] of [
  ["Shields", "5 "],
  ["Military VP", "\\+7<"],
  ["Science VP", "7 "],
  ["Debt", "−2<"],
])
  assert.match(tokens, new RegExp(`>${value}[^]*?<small[^>]*>${label}</small>`));
assert.match(tokens, /2 defeat tokens \(−2 VP\)/);
assert.match(tokens, /3 victory tokens \(\+9 VP\)/);
// The shipyard page foretells the naval conflict as the engine scores it.
for (const [age, naval, points] of [
  [1, [3, 2, 1, 0], [3, 1, 0, -1]],
  [2, [4, 4, 1, 0], [3, 3, 0, -2]],
  [3, [5, 2, 2, 0], [7, 0, 0, -3]],
  [3, [2, 0, 0], [7, -3, -3]],
  [2, [1, 1, 1], [0, 0, 0]],
])
  assert.deepEqual([...navalNow({ age, cities: naval.map((n) => ({ shipyard: { naval: n } })) })], points);
verify(stageSymbols("2 Ore, 1 Glass"));
assert.equal(stageSymbols("Copy neighbor stage"), "Copy neighbor stage");
console.log(
  "Checked " +
    deck.length +
    " deck entries, conflict tokens and stage symbols.",
);

// A printed Day board, then a four-stage Night board with expansion piles.
const city = {
  name: "Test",
  wonder: "The Hanging Gardens of Babylon",
  wonder_side: "A",
  coins: 11,
  tokens: [-1, -1, 1, 3],
  cards: ["Glassworks", "Sawmill", "Tavern", "Barracks", "Study", "Well"],
  board: {
    produces: "Wood",
    powers: [],
    stages: [1, 2, 3].map((back) => ({
      cost: "2 Clay",
      effects: ["3 Victory pts"],
      built: true,
      back,
    })),
  },
};
state.me = 0;
state.cities = [city];
let layout = cityView(state, city);
verify(layout);
assert.match(layout, printed ? /printed-map/ : /custom-map/);
assert.match(layout, printed ? /art\/r-08.jpg/ : /art\/babylon-night.jpg/);
assert.match(layout, /Resources · 2/);
assert.equal(layout.match(/stage-slot complete/g).length, 3);
if (printed)
  for (const back of ["r231.png", "r-30.jpg", "r-31.jpg"])
    assert.ok(layout.includes(back));
city.wonder_side = "B";
city.wonder = "The Pyramids of Giza";
city.board.stages.push({
  cost: "4 Stone",
  effects: ["7 Victory pts"],
  built: false,
});
city.cards.push("Workers Guild", "Sappho", "Mint");
layout = cityView(state, city);
verify(layout);
assert.match(layout, /custom-map/);
// The Wonder is in the middle: Leaders on the left, guilds and black cards on the right.
const sides = (html) => Array.from(html.split('<div class="city-core">'), (half) => half.match(/class="pile (white|black|gap)/g).length);
assert.match(layout, /--cols:7/);
assert.deepEqual(sides(layout), [1, 1]);
assert.equal(layout.match(/class="built-card/g).length, 9);
assert.equal(layout.match(/class="stage-slot/g).length, 4);
console.log("Verified Day and Night layouts, all piles and buried card backs.");

// Copies share a menu, but alternate trade routes retain their server indices.
const moves = ["Left", "Right", "Left", "Right"].map((detail, index) => ({
  index,
  name: "Forum",
  kind: "build",
  detail,
}));
assert.deepEqual(
  Array.from(choicesFor(moves, "Forum"), (a) => a.index),
  [0, 1],
);

state.decision = "play";
state.hints = { Well: { reason: "owned" } };
assert.match(card("Well", "card:0", false), /Already built/);
state.hints.Well = {
  reason: "resources",
  missing: ["paper", "glass"],
  short: 0,
};
assert.match(card("Well", "card:0", false), /Needs papyrus, glass/);
assert.match(priceTag({ reason: "build", left: 2, cost: 2 }, true), /Trade/);
// A free card can still cost the tax of the Tower of Babel.
assert.match(hintText({ reason: "chain", cost: 2 }), /Tower of Babel asks 2 coins/);
assert.equal(hintText({ reason: "chain", cost: 0 }), "Free through a chain");
assert.notEqual(priceTag({ reason: "chain", cost: 2 }, true), priceTag({ reason: "chain", cost: 0 }, true));
assert.notEqual(priceTag({ reason: "free", cost: 2 }, true), priceTag({ reason: "free", cost: 0 }, true));
{
  const city = (shields, passes_defeats) => ({ shields, passes_defeats, diplomacy: 0 });
  const war = (mine, theirs, extra) =>
    conflictWith({ me: 0, age: 2, war: { win: 1, lose: 2 }, cities: [mine, theirs] }, 1, extra).result;
  assert.equal(war(city(3), city(1)), "Win +1");
  assert.equal(war(city(1), city(3)), "Lose −2");
  assert.equal(war(city(1), city(3), 3), "Win +1"); // the coach asks what more shields would do
  assert.equal(war(city(3), city(1, true)), "Win −1");
  assert.equal(war(city(1, true), city(3)), "Lose 0");
}
assert.match(
  hintText({ reason: "coins", short: 1, cost: 3 }),
  /1 more coin needed/,
);
{
  const words = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  const loss = (causes, actions) =>
    words(lossChoice({ me: 0, step: 1, decision: "loss", cards: {}, players: [{ name: "Ann" }, { name: "Bo" }, { name: "Cy" }], cities: [{ coins: 18 }], causes, actions }));
  const two = loss(
    [{ seat: 1, fleet: "yellow", tax: 4, level: 2, coins: 2 }, { seat: 2, card: "Pirate Crew", level: 2, coins: 2 }],
    [{ value: 4, debt: 0, index: 0 }, { value: 3, debt: 1, index: 1 }],
  );
  assert.match(two, /Bo · Yellow fleet Tax 4 − your commercial level 2 −.*2.*Cy · Pirate Crew Your commercial level 2 −.*2.*Total −.*4.*Balance 18 →.*14/);
  const one = loss([{ seat: 1, stage: 2, coins: 2 }], [{ value: 1, debt: 1, index: 0 }]);
  assert.match(one, /Bo · Wonder stage II.*Balance 18 →.*17.*1 debt/);
  assert.doesNotMatch(one, /Total/);
}
assert.match(plain("1 VP / coins (neighbours), up to 10"), /up to 10 points/);
assert.ok(read("web/js/card-data.js").includes("1 VP / coins (neighbours), up to 10"));
const finalCity = {
  name: "Test",
  coins: 5,
  debt: 0,
  science_detail: {
    counts: { tablet: 3, compass: 2, gear: 2 },
    sets: 2,
    bonus: 7,
    points: 31,
  },
  score_breakdown: { science: 31, total: 31 },
};
assert.match(scienceLine(finalCity), /2 sets × 7/);
// The breakdown starts from the symbols on the cards, so it matches the board.
const swapped = { counts: { compass: 3, gear: 2, tablet: 2 }, sets: 2, bonus: 7, points: 31, swap: ["tablet", "gear", 5] };
const steps = scienceSteps(swapped);
assert.deepEqual({ ...steps.own }, { compass: 3, gear: 1, tablet: 3 });
assert.deepEqual([steps.sets, steps.base, steps.effects[0][0], steps.effects[0][2]], [1, 26, "Aganice", 5]);
const mixed = scienceSteps({ counts: { compass: 3, gear: 2, tablet: 1 }, sets: 1, bonus: 10, points: 24, free: ["gear"], doubled: "compass", copied: ["tablet"] });
assert.equal(mixed.base + mixed.effects.reduce((sum, e) => sum + e[2], 0), 24);
const tie = standings({
  cities: [finalCity, { ...finalCity, name: "Second" }],
  expansions: ["base"],
  players: [{ name: "First" }, { name: "Second" }],
  me: 0,
});
assert.match(tie, /Shared victory/);
assert.match(tie, /1. Second/);
// Partners in seats 1-2 and 3-4 add up. The best single city can still lose.
const seat = (name, total, coins) => ({ ...finalCity, name, coins, score_breakdown: { ...finalCity.score_breakdown, total } });
const teams = {
  cities: [seat("Ann", 70, 3), seat("Ben", 20, 0), seat("Cleo", 45, 1), seat("Dan", 45, 4)],
  expansions: ["base", "armada"],
  teams: true,
  me: 0,
};
assert.match(standings({ ...teams, players: teams.cities }), /<h2>Dan and Cleo win<[^]*Won on coins · 5 to 3[^]*<b>You and Ben<\/b> finished <b>2nd<\/b> with <b>90 points<\/b>, as many as Dan and Cleo[^]*1\. Dan[^]*1\. Cleo[^]*2\. Ann[^]*2\. Ben[^]*>90<small>5 coins/);
// The others stand in the order they sit, from your left neighbor to your right one.
assert.deepEqual([...othersAround({ me: 4, cities: Array(6).fill({}) })], [5, 0, 1, 2, 3]);
// The review counts from the public log and compares each player with the others.
{
  const made = (total, military) => ({ ...seat("", total, 3), tokens: military ? [3, -1] : [], board: { stages: [{ built: military }] }, score_breakdown: { military, science: total - military, total } });
  const game = {
    cities: [made(30, 12), made(20, 0), made(16, 0)], players: [{ name: "Ann" }, { name: "Ben" }, { name: "Cleo" }], me: 0, last_age: 1, opening: [3, 3, 3], expansions: ["base"],
    habits: [{ sold: 0, chains: 1, trade: 6, ages: [29] }, { sold: 1, chains: 0, trade: -6, ages: [19] }, { sold: 0, chains: 0, trade: 0, ages: [15] }],
    journal: [
      { age: 1, points: [2, 1, 1], trades: [[1, 0, 6]], changes: [{ seat: 0, income: 4 }], moves: [{ seat: 0, kind: "build", chain: "Baths" }, { seat: 1, kind: "discard" }, { seat: 2, kind: "discard", sail: "yellow" }] },
    ],
  };
  const numbers = gameNumbers(game);
  assert.deepEqual({ ...numbers[0], ages: [...numbers[0].ages] }, { ages: [29], cards: 1, chains: 1, sold: 0, income: 4, won: 1, lost: 1, stages: 1, trade: 6, coins: 3 });
  assert.match(tradeBoard(game), /From the bank[^]*?Ann[^]*?Earned from Ben 6"><b>6<[^]*?Earned from the bank"><b>4<[^]*?Ben[^]*?Earned from the bank"><b>0<[^]*?1 card sold/);
  const [rows] = scoreRows(game);
  assert.match(resultLine(game, rows, 0), /<b>You<\/b> finished <b>1st<\/b> with <b>30 points<\/b>, 10 points ahead of Ben/);
  assert.match(resultLine(game, rows, 2), /<b>Cleo<\/b> finished <b>3rd<\/b> with <b>16 points<\/b>, 14 points behind you/);
  // A habit is compared with the bots: at the Expert's level it is strong, behind the Hard bot it is weak, and one thing comes first.
  const marks = (sold, chains, trade, two, three) => habitsOf((h) => h.value({ sold, chains, trade, ages: [0, two, three] }), "base").map((h) => h.mark).join();
  assert.equal(marks(1, 2, 5, 15, 30), "strong,strong,strong,strong,strong");
  assert.equal(marks(2, 1, 0, 10, 20), ",,,,");
  assert.equal(marks(9, 1, 0, 2, 20), "weak,,behind,,");
  // A game that ended after Age I says nothing about the later ones, and house rules have no bots to compare with.
  assert.deepEqual([...habitsOf((h) => h.value(game.habits[0]), null)].map((h) => h.key + h.mark), ["sold", "chains", "trade"]);
  const short = inShort(game, rows, 1, habitsOf((h) => h.value({ ...game.habits[1], sold: 9 }), "base"));
  assert.match(short, /Where the gap came from<\/small><span>Military <b>−12<[^]*Work on this next<\/small><span><b>Cards sold for coins: 9\.<\/b> The Expert bot: 1 on average/);
  // Cleo lost, but had more science than the winner.
  const learned = { ...game, cities: game.cities.map((c, i) => (i === 2 ? made(29, -9) : c)) };
  assert.match(inShort(learned, scoreRows(learned)[0], 2, []), /Went well<\/small><span>[^<]*Science <b>\+20<\/b> against you/);
  assert.match(inShort(game, rows, 0, []), /Where the lead came from<\/small><span>Military <b>\+12</);
  const played = (n, sold) => Array(n).fill({ sold, chains: 2, trade: 5, ages: [5, 15, 30], expansions: ["base"].slice(1) });
  assert.match(howYouPlay(played(2, 9)), /mostly luck/);
  assert.doesNotMatch(howYouPlay(played(2, 9)), /Work on this/);
  assert.match(howYouPlay([...played(3, 1), ...played(3, 9)]), /last 6 games[^]*Work on this next: cards sold for coins[^]*Newer half[^]*<td>5<\/td><td>1<\/td><td>1<\/td>/);
  // The winner first, then anyone you choose.
  const against = (seat, rival) => gapBoard(game, scoreRows(game)[0], seat, rival).match(/against ([^<]*)<[^]*aria-pressed="true"[^]*?<small>(.*?)<[^]*?<p><b>(.*?)</).slice(2).join(" | ");
  assert.deepEqual([against(0), against(0, 2), against(2), against(2, 1), against(2, 2)], ["20 points | 10 points ahead", "16 points | 14 points ahead", "30 points | 14 points behind", "20 points | 4 points behind", "30 points | 14 points behind"]);
}
const art = deck
  .filter((item) => ["white", "black"].includes(item.color))
  .map((item) => paintedScenes[item.name]);
// Without the printed pictures, six promo cards share a painting with a similar card.
if (printed) assert.equal(new Set(art).size, 100);
assert.ok(art.every((a) => a.includes("art/")));
console.log(
  "Verified trade labels, missing resources, debt, science, ties and 100 distinct expansion illustrations.",
);

// Every effect a player can meet reads as a sentence, without label shorthand.
const catalog = JSON.parse(
  read("web/js/card-data.js").replace(/^[^{]*/, "").replace(/[^}]*$/, ""),
);
const sentences = Object.keys(catalog.cards).flatMap((n) =>
  cardLines(n, catalog).slice(1),
);
for (const sides of Object.values(catalog.wonders))
  for (const side of Object.values(sides))
    sentences.push(
      ...[...side.powers, ...side.stages.flatMap((st) => stageForms(st).flatMap((f) => f.effects))].map((l) =>
        plain(l),
      ),
    );
assert.equal(catalog.edifices.length, 15);
for (const p of catalog.edifices) {
  sentences.push(...p.reward.map((l) => plain(l)));
  verify(projectFacts(p));
  verify(projectArt(p));
}
for (const line of sentences) {
  assert.match(line, /^[A-Z0-9]/, line);
  assert.doesNotMatch(line, /\d[cv]\b|\(|\bpts\b|neighbour|undefined| \/ /, line);
}
// Costs show as symbols, not words.
for (const [name, island] of Object.entries(catalog.islands)) {
  const html = details(name, { cards: catalog.islands });
  verify(html);
  assert.match(html, new RegExp(`Level ${island.level} island`));
}
const words = (html) => html.replace(/<[^>]*>/g, " ");
const facts = (n) =>
  Object.fromEntries(
    [
      ...details(n, catalog).matchAll(
        /<div class="fact"><b>(.*?)<\/b><span>(.*?)<\/span><\/div>/gs,
      ),
    ].map((m) => [m[1], m[2]]),
  );
// What a card does: when it counts, and the sentence beside its symbol.
const effects = (n) =>
  Object.fromEntries(
    [...details(n, catalog).matchAll(/<small>(.*?)<\/small>(.*?)<\/span><\/div>/gs)].map((m) => [m[1], m[2]]),
  );
for (const n of Object.keys(catalog.cards)) {
  verify(details(n, catalog));
  assert(facts(n).Cost, n);
  const rows = Object.entries(effects(n));
  assert(rows.length, n);
  for (const [when, line] of rows) {
    assert(when, n);
    assert.match(line, /^[A-Z0-9].{4,}/, `${n}: ${line}`);
    assert.doesNotMatch(line, /undefined|\bnow\b.*\bnow\b|\s{2}/, n);
  }
}
// Each effect says when it applies.
for (const [n, label] of Object.entries({
  Sawmill: "Each turn",
  Berenice: "Each turn",
  Vineyard: "Now",
  Nitocris: "Now",
  Barracks: "In military conflicts",
  Consulate: "In military conflicts",
  Maecenas: "From now on",
  Haven: "Now and at the end",
  "Workers Guild": "At the end",
  Theater: "At the end",
}))
  assert(effects(n)[label], `${n}: ${label}`);
assert.equal(effects("Workers Guild")["At the end"], "1 point for each brown card your neighbors have");
assert.equal(effects("Sawmill")["Each turn"], "2 wood");
for (const [w, sides] of Object.entries(catalog.wonders))
  for (const side of Object.values(sides)) {
    const html = boardNotes(side);
    verify(html);
    for (const st of side.stages)
      if (st.cost !== "Same cost")
        for (const { cost } of stageForms(st))
          assert.doesNotMatch(words(stageSymbols(cost)), /[a-z]{3}/i, w);
  }
const lines = (n) => cardLines(n, catalog).slice(2).join(". ");
assert.equal(
  lines("East Trading Post"),
  "Buy wood, stone, clay and ore from your right neighbor for 1 coin each. Lets you build Forum for free later",
);
assert.equal(
  lines("Haven").split(". ")[0],
  "1 coin now and 1 point at the end for each brown card you have",
);
assert.equal(lines("Sawmill"), "Gives you 2 wood each turn");
assert.equal(
  lines("Cells"),
  "2 points at the end for each Age I victory token you have",
);
console.log(`Verified ${new Set(sentences).size} plain card and Wonder texts.`);
if (process.argv.includes("--texts")) console.log([...new Set(sentences)].filter((l) => !/^Cost|Lets you|Free if/.test(l)).sort().join("\n"));
// The page loads every script into one scope, so no name may be declared twice.
new Script(
  [...read("web/index.html").matchAll(/<script src="(.+?)"/g)].map(([, name]) => read("web/" + name)).join("\n"),
);
const releases = runInNewContext(read("web/js/releases.js") + "\nreleases");
assert.equal(new Set(releases.map((r) => r.version)).size, releases.length);
let lastTime = Infinity;
for (const release of releases) {
  const time = Date.parse(release.date);
  assert.ok(time < lastTime && release.title && release.notes.length);
  lastTime = time;
}
console.log("Verified release dates", releases[0].version);

// Every preview, including the Guide, has a keyboard-readable control for
// each stage. Only the actual side selection screen can submit a choice.
const core = publicFiles[2],
  boards = read("web/js/boards.js");
const preview = runInNewContext(
  [
    "var document = { documentElement: { dataset: {} } };",
    read("web/js/artwork.js"),
    core.slice(core.indexOf("const esc ="), core.indexOf("function notify")),
    core.slice(core.indexOf("const paths ="), core.indexOf("let hub,")),
    read("web/js/cards.js"),
    read("web/js/wonders.js"),
    read("web/js/edifice.js"),
    read("web/js/babel.js"),
    read("web/js/card-data.js"),
    read("web/js/voices.js"),
    read("web/js/armada.js"),
    boards.slice(0, boards.indexOf("function explainStage(")),
    "({catalogData,compareBoards})",
  ].join("\n"),
);
const wonderNames = Object.keys(preview.catalogData.wonders);
assert.equal(wonderNames.length, 18);
for (const w of wonderNames) {
  const view = { ...preview.catalogData, me: 0, players: [{ side: "B" }] };
  const { A, B } = view.wonders[w];
  const html = preview.compareBoards(view, w);
  verify(html);
  assert.equal(
    html.match(/class="stage-key"/g)?.length,
    A.stages.length + B.stages.length,
  );
  assert.equal(
    html.match(/data-reward="/g)?.length,
    A.stages.length + B.stages.length,
  );
  assert.equal(html.match(/<details class="stage-list">/g)?.length, 2);
  assert.doesNotMatch(html, /data-cmd="side:/);
  const choose = preview.compareBoards(view, w, true);
  assert.match(choose, /data-cmd="side:A"/);
  assert.match(choose, /data-cmd="side:B" disabled/);
}
console.log("Verified interactive stage comparisons on all 36 Wonder sides.");

Object.assign(state, {
  decision: "play",
  hints: {},
  actions: [
    { name: "Well", kind: "build", index: 4, cost: 0 },
    { name: "Well", kind: "discard", index: 7, cost: 0 },
  ],
  blocked_stages: [{ stage: 1, reason: "coins", cost: 4, short: 2 }],
});
const menu = () => cardActions(state, "Well", "Build");
assert.match(menu(), /class="wide blocked-action" disabled/);
assert.match(menu(), /Build Wonder · Stage 1/);
assert.match(menu(), /2 more coins needed/);
assert.deepEqual(menu().match(/pick:[0-9]+/g), ["pick:4", "pick:7"]);
state.decision = "draft";
assert.doesNotMatch(menu(), /Build Wonder/);
state.decision = "recruit";
state.blocked_stages = [{ stage: 1, reason: "resources", missing: ["glass"] }];
state.actions.push({
  name: "Well",
  kind: "wonder",
  index: 11,
  stage: 2,
  cost: 0,
});
assert.match(menu(), /Missing .*glass/i);
assert.match(menu(), /data-cmd="pick:11"/);
assert.match(menu(), /Build Wonder · Stage 2/);
state.actions.pop();
state.blocked_stages = [{ reason: "complete" }];
assert.match(menu(), /All stages built/);

const breakdown = {
  military: -1,
  treasury: -1,
  wonders: 3,
  civilian: 3,
  commercial: 2,
  guilds: 4,
  science: 12,
  leaders: 1,
  cities: 1,
  edifices: 2,
  fleet: 1,
  naval: 2,
  islands: 3,
  total: 32,
};
const scored = {
  ...finalCity,
  debt: 2,
  coins: 5,
  score_breakdown: breakdown,
  breakdown,
};
const archive = savedScores({ scores: [scored] });
for (const key of [...Object.keys(breakdown), "debt"]) {
  assert.ok(archive.includes('data-category="' + key + '"'));
  if (key !== "total")
    assert.ok(cityScores(scored).includes('data-category="' + key + '"'));
}
assert.match(cityScores(scored), /Debt<\/span><b>-2<\/b>/);
assert.equal(breakdown.treasury, -1);
assert.equal(breakdown.total, 32);
console.log(
  "Verified disabled Wonder choices, original move indices and score categories.",
);

const copies = [1, 3].flatMap((index) => [
  { index, name: "Brickyard", kind: "build", cost: 1 },
  { index: index + 1, name: "Brickyard", kind: "discard", cost: 0 },
]);
Object.assign(state, {
  decision: "play",
  actions: copies,
  blocked_stages: [{ stage: 2, reason: "coins", cost: 3, short: 2 }],
});
const brickyard = cardActions(state, "Brickyard", "Build");
assert.deepEqual(brickyard.match(/pick:[0-9]+/g), ["pick:1", "pick:2"]);
assert.equal(brickyard.match(/Build Wonder/g).length, 1);
assert.match(brickyard, /2 more coins needed/);

// A fleet move stands under the use it belongs to, and a stage shows its reward once.
Object.assign(state, {
  decision: "draft",
  blocked_stages: [],
  actions: [
    { name: "Well", kind: "build", index: 0, cost: 0 },
    { name: "Well", kind: "wonder", index: 1, stage: 1, cost: 0, detail: "3 points" },
    { name: "Well", kind: "discard", index: 2, cost: 0 },
    { name: "Well", kind: "build", index: 3, cost: 0, sail: "yellow" },
    { name: "Well", kind: "discard", index: 4, cost: 0, sail: "yellow" },
    { name: "Well", kind: "wonder", index: 5, stage: 1, cost: 1, detail: "3 points", sail: "red" },
  ],
});
state.cities[state.me].shipyard = { linked: "red", fleets: { red: 0, yellow: 0, blue: 0, green: 0 }, costs: { red: [["wood"]], yellow: [["stone"]], blue: [0, 0, 0, 0, ["ore"]], green: [2] } };
const fleetMenu = menu();
assert.deepEqual(fleetMenu.match(/pick:[0-9]+/g), ["pick:0", "pick:3", "pick:1", "pick:5", "pick:2", "pick:4"]);
assert.deepEqual(fleetMenu.match(/(Build only|Stage only|Take the coins|Also move the \w+ fleet|Move the \w+ fleet instead)/g), ["Build only", "Also move the yellow fleet", "Stage only", "Also move the red fleet", "Take the coins", "Move the yellow fleet instead"]);
const reward = fleetMenu.match(/Stage 1<\/b><div>(.+?)<\/div>/)[1];
assert.equal(fleetMenu.split(reward).length, 2);

// Without the means for both, the card says what the next space costs.
{
  const { decision, actions } = state;
  Object.assign(state, { decision: "play", actions: [{ name: "Well", kind: "build", index: 0, cost: 0 }] });
  const color = state.cards.Well.color, yard = state.cities[state.me].shipyard;
  assert.match(menu(), new RegExp(`The next ${color} space costs .+You cannot pay for both`));
  yard.fleets[color] = yard.costs[color].length;
  assert.doesNotMatch(menu(), /You cannot pay for both/);
  yard.fleets[color] = 0;
  Object.assign(state, { decision, actions });
}

// A chain is free, so a price on it is Babel's. A fleet says what it adds, not only its new total.
state.cities[state.me].shipyard.fleets.blue = 4;
state.actions = [
  { name: "Well", kind: "build", index: 0, cost: 3, tax: 3, detail: "Chain" },
  { name: "Well", kind: "build", index: 1, cost: 3, tax: 3, detail: "Chain", sail: "blue" },
  { name: "Well", kind: "wonder", index: 2, stage: 1, cost: 5, tax: 3, detail: "3 points" },
];
assert.match(menu(), /Free through a chain/);
assert.match(menu(), /The Tower of Babel asks for these 3 coins/);
assert.match(menu(), /of this is for the Tower of Babel/);
assert.match(menu(), /2 more points, 8 in all/);

// The script docks the hand on exactly the screens the phone styles are for.
const phoneScreen = read("web/js/table.js").match(/phoneScreen =\s*"([^"]+)"/)[1];
assert.ok(read("web/css/phone.css").includes(`@media ${phoneScreen} {`));

// The log starts with the newest turn, and keeps the order of events within a turn.
{
  const box = { hidden: false, dataset: {}, innerHTML: "", querySelector: () => null };
  const log = read("web/js/log.js");
  const body = log.slice(log.indexOf("const logViews"), log.indexOf("// Who still has to choose"));
  const { renderLog } = runInNewContext(
    `const $ = () => box, map = (l, f) => l.map(f).join(""), mySeat = () => 0, btn = () => "", names = [], cityRows = () => [], waitingLine = () => "", esc = String, avatar = () => "", logName = () => "", cityName = String, day = String, coinCount = String, logEvent = (s, e) => "[" + e.id + "]";
     box.querySelector = () => (box.innerHTML ? { scrollHeight: 0, scrollTop: 0 } : null);
     ${body}; ({ renderLog })`,
    { box },
  );
  const event = (id, age, turn, decision) => ({ id, age, turn, decision });
  renderLog(
    { players: [{}], cities: [], phase: "playing", journal: [event("tile", 1, 1, "tile"), event("a", 1, 1, "play"), event("b", 1, 1, "loss"), event("c", 1, 2, "play"), event("d", 2, 1, "play")] },
    "all",
  );
  assert.equal(box.innerHTML.match(/\[\w+\]/g).join(""), "[d][c][a][b][tile]");
}

// The music changes when an Age begins, not when someone opens another page.
{
  const sounds = read("web/js/sounds.js");
  const body = sounds.slice(sounds.indexOf("let following"), sounds.indexOf("function keepPlace"));
  const music = runInNewContext(
    `const store = {}, sessionStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => (store[k] = v) }, sound = { track: "follow" }, tracks = { follow: 1, oasis: 1 };
     let state = null, places = {}; ${body}; ({ at: (s) => ((state = s), pieceFor()), choose: (t) => (sound.track = t) })`,
  );
  const at = (age, code = "ABCDE") => ({ phase: "playing", age, code, round: 1 });
  assert.deepEqual([null, at(1), null, at(1), at(2), null, at(2), at(3), at(1, "OTHER"), null].map(music.at), ["lobby", "lobby", "lobby", "lobby", "age2", "age2", "age2", "age3", "age3", "age3"]);
  music.choose("oasis");
  assert.equal(music.at(at(2)), "oasis");
}

console.log("Verified the order of the log and when the music changes");

// The board has one place for every player: it leaves room for the tallest city at the table.
{
  const wonders = read("web/js/wonders.js");
  const body = wonders.slice(wonders.indexOf("function cityRise"), wonders.indexOf("// Five fixed columns"));
  const { cityRise } = runInNewContext(`${body}; ({ cityRise })`);
  const cards = { a: { color: "brown" }, b: { color: "grey" }, c: { color: "blue" }, d: { color: "white" }, e: { color: "purple" }, f: { color: "black" } };
  const rise = (...names) => Math.round(cityRise({ cards }, { cards: names }));
  assert.deepEqual([rise(), rise("c"), rise("a", "b"), rise("a", "a", "b", "b"), rise("d"), rise("e", "f", "e", "f")], [1, 43, 87, 130, 1, 35]);
}

// Stonehenge counts each stone on brown cards, and a card with a choice once.
{
  const { cards, wonders } = JSON.parse(read("web/js/card-data.js").replace(/^[^{]*/, "").replace(/[^}]*$/, ""));
  const stones = (...names) => {
    const s = { me: 0, cards, cities: [{ cards: names, board: { stages: wonders.Stonehenge.A.stages } }] };
    return stageRewards(s, 3, "2 VP per stone on your brown cards").match(/You have (\d+) stone now/)?.[1];
  };
  assert.deepEqual([stones(), stones("Quarry", "Timber Yard", "Clay Pool", "Well")], ["0", "3"]);
  assert.doesNotMatch(stageRewards({ me: 0, cards, cities: [{ cards: ["Quarry"], board: { stages: wonders.Stonehenge.A.stages } }] }, 1, "3 Victory pts"), /stone now/);
}

// A card that counts something says what it gives now, with every city that counts.
{
  const words = (html) => html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
  const table = (outlook) => ({ me: 0, players: [{}, {}, {}], cities: [{ name: "Me" }, { name: "Ann" }, { name: "Bob" }], outlook });
  const row = (name, gain) => words(gainRow(table({ [name]: { points: 0, coins: 0, science: [0, 0], ...gain } }), name));
  assert.match(row("Vineyard", { coins: 6, counts: { 0: 3, 1: 1, 2: 2 } }), /^Right now You 3 \+ Ann 1 \+ Bob 2 = 6$/);
  assert.match(row("Bazar", { coins: 4, counts: { 0: 1, 1: 0, 2: 1 } }), /\(You 1 \+ Ann 0 \+ Bob 1 \) × 2 = 4$/);
  assert.match(row("Workers Guild", { points: 4, counts: { 1: 2, 2: 1 } }), /Ann 2 \+ Bob 1 = 4 points 1 point of this from your other cards$/);
  assert.match(row("Gamers Guild", { points: 10, counts: { 1: 9, 2: 4 } }), /= 10 points$/);
  assert.match(row("Library", { points: 3, science: [1, 4] }), /Science 1 → 4 = 3 points$/);
  assert.equal(row("Tavern", { coins: 5 }), "");
  assert.match(row("Tavern", { coins: 7 }), /^Right now 7$/);
  // Cards that score under a condition say so while they give nothing.
  for (const name of ["Decorators Guild", "Port Customs", "Justinian"]) assert.match(row(name, {}), /^Right now 0 points$/, name);
  assert.match(row("Decorators Guild", { points: 7 }), /^Right now 7 points$/);
  assert.equal(gainRow(table({}), "Vineyard"), "");
  assert.equal(words(gainBadge(table({ Haven: { points: 2, coins: 2, counts: { 0: 2 } } }), "Haven")), "+ 2 +2 VP");
}
