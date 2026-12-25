// Full prints and cropped examples in the supplied rulebook.
const ruleFaces = {
  School: 13,
  "Lumber Yard": 14,
  Stockade: 15,
  Excavation: 17,
  Press: 18,
  Barracks: 19,
  Scriptorium: 20,
  "Guard Tower": 21,
  Theater: 22,
  Gardens: 23,
  Walls: 24,
  "Chamber of Commerce": 25,
  Lodge: 26,
  Foundry: 28,
  "Stone Pit": 29,
  Statue: 32,
  Aqueduct: 33,
  "Shipowners Guild": 34,
  Apothecary: 35,
  Laboratory: 37,
  Dispensary: 38,
  University: 39,
  "Ore Vein": 527,
};
const shortPrints = {
  14: 774 / 575,
  15: 489 / 546,
  17: 749 / 575,
  22: 686 / 559,
  23: 686 / 559,
  527: 301 / 324,
};

// The original painting sheet has six scenes across the top and eight below.
const paintedScenes = {};
const bounds = [0, 209, 383, 555, 728, 899, 1065, 1254];
[
  "Clay Pool|Ore Vein|Tree Farm|Timber Yard|Forest Cave|Loom",
  "Glassworks|Well|Baths|Altar|Tavern|East Trading Post|West Trading Post|Marketplace",
  "Workshop|Sawmill|Quarry|Brickyard|Temple|Courthouse|Forum|Caravansery",
  "Vineyard|Bazar|Training Ground|Stables|Archery Range|Library|Pantheon|Town Hall",
  "Palace|Senate|Haven|Lighthouse|Ludus|Arena|Fortifications|Circus",
  "Arsenal|Siege Workshop|Observatory|Academy|Study|Workers Guild|Craftsmen Guild|Traders Guild",
  "Philosophers Guild|Spies Guild|Decorators Guild|Scientists Guild|Magistrates Guild|Builders Guild|Castrum|Court",
].forEach((row, y) => {
  const cells = row.split("|");
  cells.forEach((n, x) => {
    const width = 1254 / cells.length - 4,
      height = bounds[y + 1] - bounds[y] - 4;
    paintedScenes[n] =
      `background-size:${125400 / width}% ${125400 / height}%;background-position:${(100 * ((x * 1254) / cells.length + 2)) / (1254 - width)}% ${(100 * (bounds[y] + 2)) / (1254 - height)}%`;
  });
});
const leaderArt = [
  "Sappho",
  "Zenobia",
  "Nefertiti",
  "Cleopatra",
  "Caesar",
  "Hannibal",
  "Euclid",
  "Ptolemy",
  "Pythagoras",
  "Croesus",
  "Midas",
  "Amytis",
  "Alexander",
  "Phidias",
  "Varro",
  "Hypatia",
  "Nebuchadnezzar",
  "Praxiteles",
  "Hiram",
  "Pericles",
  "Aristotle",
  "Justinian",
  "Plato",
  "Nero",
  "Xenophon",
  "Vitruvius",
  "Hatshepsut",
  "Bilkis",
  "Maecenas",
  "Ramses",
  "Solomon",
  "Archimedes",
  "Leonidas",
  "Hammurabi",
  "Imhotep",
  "Tomyris",
  "Aganice",
  "Enheduanna",
  "Gorgo",
  "Cynisca",
  "Agrippina",
  "Nitocris",
  "Berenice",
  "Telesilla",
  "Cornelia",
  "Theano",
  "Eurypyle",
  "Phryne",
  "Makeda",
  "Darius",
  "Diocletian",
  "Caligula",
  "Octavia",
  "Aspasia",
  "Arsinoe",
];
const streetArt = [
  "Smugglers Cache",
  "West Clandestine Wharf",
  "East Clandestine Wharf",
  "Secret Warehouse",
  "City Gates",
  "Customs",
  "Dive",
  "Opium Stash",
  "Hideout",
  "Raider Camp",
  "Cells",
  "Militia",
  "Residence",
  "Pigeonhole",
  "Black Market",
  "Architect Firm",
  "Tabularium",
  "Trade Center",
  "Gambling Den",
  "Opium Den",
  "Lair",
  "Sepulcher",
  "Raider Fort",
  "Guardhouse",
  "Mercenaries",
  "Consulate",
  "Band of Spies",
  "Forging Agency",
  "Capitol",
  "Mint",
  "Opium Distillery",
  "Brotherhood",
  "Chamber of Builders",
  "Cenotaph",
  "Secret Network",
  "Slave Market",
  "Raider Garrison",
  "Prison",
  "Contingent",
  "Embassy",
  "Memorial",
  "Torture Chamber",
  "Clay Pit",
  "Mine",
];
// Leader cards and player pictures: 55 equal cells in the order of leaderArt.
const portraitCell = (sheet, index) =>
  `background-image:url(/art/${sheet}.webp);background-size:800% 700%;background-position:${(100 * (index % 8)) / 7}% ${(100 * Math.floor(index / 8)) / 6}%`;
function streetCell(index) {
  const w = 1254,
    xs = [0, 188, 376, 553, 745, 923, 1087, 1254],
    ys = [0, 179, 359, 538, 700, 864, 1029, 1254];
  const x = index % 7,
    y = Math.floor(index / 7);
  const cw = xs[x + 1] - xs[x] - 8,
    ch = ys[y + 1] - ys[y] - 8;
  return `background-image:url(/art/streets.webp);background-size:${(100 * w) / cw}% ${(100 * w) / ch}%;background-position:${(100 * (xs[x] + 4)) / (w - cw)}% ${(100 * (ys[y] + 4)) / (w - ch)}%`;
}
leaderArt.forEach((n, i) => (paintedScenes[n] = portraitCell("portraits", i)));
streetArt.forEach((n, i) => (paintedScenes[n] = streetCell(i)));

// Each row is one Age on the Armada sheet or one level on the Island sheet.
for (const [sheet, rows] of Object.entries({
  "armada-cards": [
    "Pontoon|Coastal Defenses|Dry Hold|Construction Zone|Pirate Hideout|Eastern Emporium|Helmsman’s Rest|Cabinet of Explorers",
    "Ballista|Fortified Port|Ship Repair|Boathouse|Pirate’s Den|Western Emporium|Cartographer’s Office|Navigation Firm",
    "Pier|Coastal Fortifications|Harbor Master’s Office|Naval Headquarters|Pirate Crew|Port Customs|Nautical Archives|Circle of Captains",
  ],
  "armada-islands": [
    "Overgrown Island|Virgin Island|Bronze Island|Whistling Island|Foggy Island|Topaz Island|Amber Island|Lost Island|Inhabited Island",
    "Abandoned Oasis|Iron Island|Windy Island|Forgotten Island|Ancient Island|Stormy Island|Wonderous Island|Oasis of Statues|Pirate Oasis",
    "Scarlet Island|Breezy Island|Torrential Island|Golden Island|Emerald Island|Royal Island|Lush Island|Rainbow Island|Sheltered Island",
  ],
})) {
  rows.forEach((row, y) => {
    const names = row.split("|");
    names.forEach((name, x) => {
      paintedScenes[name] = `background-image:url(/art/${sheet}.webp);background-size:${100 * names.length}% 300%;background-position:${(100 * x) / (names.length - 1)}% ${50 * y}%`;
    });
  });
}

// Printed promo cards. The others borrow a scene that fits their name.
for (const [n, file, similar] of [
  ["Architects Guild", "architects", "Builders Guild"],
  ["Engineers Guild", "engineers", "Siege Workshop"],
  ["Mourners Guild", "mourners", "Temple"],
  ["Gamers Guild", "gamers", "Tavern"],
  ["Shadow Guild", "shadow", "Spies Guild"],
  ["Cédrick & Thomas", "cedrick", "Court"],
])
  paintedScenes[n] = printedArt
    ? `background-image:url(/art/p-${file}.webp);background-size:cover;background-position:center`
    : "background-image:url(/art/atlas.webp);" + paintedScenes[similar];
paintedScenes.Louis = "background-image:url(/art/atlas.webp);" + paintedScenes.Court;
paintedScenes["Forgers Guild"] = paintedScenes["Forging Agency"];
paintedScenes["Diplomats Guild"] = paintedScenes.Embassy;
paintedScenes["Courtesans Guild"] = paintedScenes.Aspasia;
paintedScenes["Societas Pictorium"] = paintedScenes.Phidias;
paintedScenes.Stevie = paintedScenes.Sappho;
paintedScenes.Esteban = paintedScenes["Golden Island"];
paintedScenes.Wil = paintedScenes["Gambling Den"];
paintedScenes.Nimrod = paintedScenes.Nebuchadnezzar;

// Coordinates on the supplied 820-unit chain chart. Each pair is keyed by
// the destination so its incoming and outgoing symbols always agree.
const chainCenters = {
  Statue: [572, 93],
  Aqueduct: [572, 139],
  Pantheon: [634, 184],
  Gardens: [634, 230],
  Caravansery: [572, 272],
  Lighthouse: [694, 272],
  Forum: [572, 317],
  Haven: [694, 317],
  Stables: [572, 383],
  Arena: [694, 381],
  Dispensary: [572, 407],
  Lodge: [694, 407],
  "Archery Range": [572, 476],
  "Siege Workshop": [694, 471],
  Laboratory: [572, 499],
  Observatory: [694, 499],
  Courthouse: [572, 565],
  Senate: [694, 561],
  Library: [572, 588],
  University: [694, 588],
  Academy: [694, 651],
  Study: [694, 678],
  Fortifications: [694, 723],
  Circus: [694, 767],
};
function linkMark(n) {
  if (!printedArt) return `<span class="mark drawn">${esc(n.slice(0, 2))}</span>`;
  const [x, y] = chainCenters[n];
  return `<span class="mark" style="background-position:${0.5 - x / 19}em ${0.5 - y / 19}em"></span>`;
}
const pieceFiles = {
  wood: "e646",
  stone: "e650",
  bricks: "e758",
  ore: "e738",
  glass: "e694",
  linen: "e754",
  paper: "e762",
  gear: "e682",
  tablet: "e686",
  compass: "e690",
  shield: "r820",
  coin: "r129",
  gold: "r125",
  vp: "r149",
  "-1": "r388",
  1: "r181",
  3: "r177",
  5: "r173",
};
function piece(key, label = key) {
  const file = pieceFiles[key];
  return file
    ? `<img class="piece" src="${symbolArt(file)}" alt="${esc(label)}" title="${esc(label)}">`
    : esc(label);
}
const effectArt = {
  "Tree Farm": 766,
  "Clay Pit": 658,
  "Timber Yard": 770,
  "Forest Cave": 654,
  Mine: 662,
  Tavern: 702,
  "East Trading Post": 710,
  "West Trading Post": 706,
  Marketplace: 714,
  Forum: 670,
  Caravansery: 666,
  Vineyard: 722,
  Bazar: 718,
  Haven: 146,
  Lighthouse: 186,
  Ludus: 150,
  Arena: 138,
  "Workers Guild": 726,
  "Craftsmen Guild": 734,
  "Traders Guild": 750,
  "Philosophers Guild": 742,
  "Spies Guild": 730,
  "Decorators Guild": 158,
  "Scientists Guild": 698,
  "Magistrates Guild": 746,
  "Builders Guild": 142,
};
function medallion(value, key = "vp") {
  return `<span class="medal ${key}">${piece(key)}<b>${value}</b></span>`;
}
const expansionArt = {
  Midas: "l161",
  Amytis: "l81",
  Alexander: "l147",
  Phidias: "l105",
  Varro: "l88",
  Hypatia: "l100",
  Nebuchadnezzar: "l112",
  Praxiteles: "l119",
  Hiram: "l126",
  Pericles: "l95",
  Aristotle: "l154",
  Justinian: "l133",
  Plato: "l140",
  Nero: "l53",
  Xenophon: "l60",
  Vitruvius: "l67",
  Hatshepsut: "l320",
  Bilkis: "l46",
  Maecenas: "l39",
  Ramses: "l32",
  Solomon: "c30",
  Archimedes: "l174",
  Leonidas: "l168",
  Hammurabi: "l179",
  Imhotep: "l74",
  Tomyris: "l327",
  Aganice: "l334",
  Enheduanna: "l278",
  Gorgo: "l292",
  Cynisca: "l285",
  Agrippina: "l299",
  Nitocris: "l271",
  Berenice: "l313",
  Telesilla: "l306",
  Cornelia: "l360",
  Theano: "l365",
  Eurypyle: "l348",
  Phryne: "l353",
  Makeda: "l341",
  Darius: "l425",
  Diocletian: "l439",
  Caligula: "l432",
  Octavia: "l446",
  Arsinoe: "l418",
  "Smugglers Cache": "c223",
  "West Clandestine Wharf": "c216",
  "East Clandestine Wharf": "c209",
  "Secret Warehouse": "c237",
  "Black Market": "c230",
  Dive: "c58",
  "Gambling Den": "c51",
  "Raider Camp": "c72",
  "Raider Fort": "c65",
  "Raider Garrison": "c79",
  Cells: "c251",
  Guardhouse: "c244",
  Prison: "c258",
  Pigeonhole: "c271",
  "Band of Spies": "c271",
  "Torture Chamber": "c271",
  "Secret Network": "c202",
  "Slave Market": "c195",
  Memorial: "c44",
  "Forging Agency": "c30",
};
function emblem(file) {
  const address = symbolArt(file);
  return address && `<img class="emblem" src="${address}" alt="">`;
}
// The sentence for one effect, from the Guide's list of a card's texts.
const catalogLine = (name, e, d) =>
  (catalogData.cards[name] || catalogData.islands[name]).text
    .filter((l) => !l.startsWith("Cost"))[d.effects.indexOf(e)];
function printEffect(name, d) {
  if (printedArt && effectArt[name]) return emblem("e" + effectArt[name]);
  if (printedArt && expansionArt[name]) return emblem(expansionArt[name]);
  return map(d.effects, (e) => {
    const mark = effectMark(name, d, e);
    if (printedArt || (mark && !mark.includes('class="power"'))) return mark;
    return `<span class="power">${boardEffect(catalogLine(name, e, d) || "Ability")}</span>`;
  });
}
function effectMark(name, d, e) {
    switch (e.type) {
      case "science":
        return piece(e.symbol);
      case "military":
        return piece("shield").repeat(e.shields);
      case "production":
        return e.choice ? `<span class="compact">${e.choice.map((r) => piece(r)).join("/")}</span>` : map(e.resources || [], (r) => piece(r));
      case "victory_points":
        return medallion(e.points);
      case "coins":
        return medallion(e.amount, "gold");
      case "diplomacy":
        return emblem("c37");
      case "grant":
        return emblem(
          { Customs: "c131", "Trade Center": "c124", Mint: "c136" }[name],
        );
      case "resource_discount":
        return emblem("c188");
      case "plunder_per":
        return emblem(name === "Chamber of Builders" ? "c93" : "c86");
      case "plunder":
        return emblem(
          {
            Hideout: "c105",
            "Opium Stash": "c105",
            "Opium Den": "c111",
            Lair: "c99",
            Brotherhood: "c111",
            "Opium Distillery": "c117",
            "Forgers Guild": "c111",
          }[name],
        );
      case "tally": {
        // What is counted, then what each one gives. Arrows point at the neighbors when theirs count.
        const counted = { coins: medallion(3, "gold"), wonder_stages: "▰", victory_tokens: piece(String(e.token_value || 1)) }[e.what] || map(e.colors, swatch),
          gives = (e.coins_each ? medallion(e.coins_each, "gold") : "") + (e.vp_each ? medallion(e.vp_each) : "");
        return `<span class="compact">${e.scope === "self" ? counted + gives : `◂${counted}${gives}▸`}</span>`;
      }
      case "pawn_set":
        return `<span class="compact">${pawn(1)}${pawn(2)}${pawn(3)}${medallion(e.points)}</span>`;
      case "fewer_victories":
        return `<span class="compact">${medallion(e.points)}−${piece("1")}</span>`;
      case "naval":
        return anchor.repeat(e.strength);
      case "advance_fleet":
        return ship(e.fleet || "any").repeat(e.count || 1);
      case "draw_island":
        return isle(e.level);
      case "boarding":
      case "far_trade":
      case "pirates":
      case "science_majority":
      case "fleet_power":
      case "commercial_points":
      case "island_points":
      case "best_color":
        return seaMark(catalogLine(name, e, d));
      case "science_wild":
        return emblem("e698");
      case "copy_leader":
        return `<span class="compact">←${swatch("white")}→</span>`;
      case "color_variety":
        return `<span class="compact">${map(["blue", "yellow", "red", "green"], swatch)}</span>${medallion(e.vp_each)}`;
      case "cash_stage":
        return `<span class="compact">▰</span>`;
      case "leader_swap":
        return `<span class="compact">⇄${swatch("white")}</span>`;
      case "freeze_passing":
        return `<span class="compact">⇄×1</span>`;
      case "tile_rewards":
        return medallion(e.coins, "gold") + medallion(e.vp_each);
      case "war_choice":
        return `<span class="compact">${emblem("c37")}/${piece("shield").repeat(2)}</span>`;
      default:
        return `<span class="power">${esc(e.type === "special" ? "Ability" : e.type.replaceAll("_", " "))}</span>`;
    }
}
function printFor(n, view = state) {
  if (view.current_chains !== false) return prints[n];
  const previous = {
    Courthouse: { chains: ["Senate"] },
    Stables: { chains: ["Arena"] },
    Library: { chains: ["University"] },
    Dispensary: { chains: ["Lodge"] },
    Arena: { requires: "Stables" },
    Senate: { requires: "Courthouse" },
  };
  return { ...prints[n], ...previous[n] };
}
function cardFront(n, view = state) {
  const c = view.cards[n],
    d = printFor(n, view),
    page = printedArt && ruleFaces[n];
  const threshold = d.players
    ? `<span class="threshold">${d.players}+</span>`
    : "";
  if (page) {
    const url = page === 527 ? "url(/pieces/r527.png)" : picture(page);
    const ratio = shortPrints[page];
    // Keep the band and cost at their printed scale on cropped examples.
    return `<span class="face scan" style='--scan:${url}'>${ratio ? `<span class="continuation" style="background-size:100% ${(100 * ratio) / (ratio - 0.62)}%"></span>${threshold}` : ""}</span>`;
  }
  const artStyle =
    paintedScenes[n] ||
    paintedScenes[c.color === "white" ? "Court" : "Castrum"];
  const cost =
    (d.coins || c.color === "white"
      ? medallion(d.coins || (n === "Stevie" ? "X" : names[view.age] || "I"), "gold")
      : "") + map(d.cost || [], (k) => piece(k));
  return `<span class="face ${c.color}">
 <span class="painting" style="${artStyle}"></span>
 <span class="print-band"><span class="papyrus"><span style="font-size:${Math.min(6, 131 / n.length)}cqw">${esc(n)}</span></span>
 <span class="benefit ${(d.effects.length > 1 || d.effects[0].shields > 3) && ["white", "black"].includes(c.color) ? "complex" : ""}">${printEffect(n, d)}</span>
 <span class="gives">${map(d.chains || [], linkMark)}</span></span>
 ${cost ? `<span class="price">${cost}</span>` : ""}
 ${d.requires ? `<span class="needs">${linkMark(n)}</span>` : ""}${threshold}</span>`;
}
const count = (n, unit) => `${n} ${unit}${Number(n) === 1 ? "" : "s"}`;
const tallied = {
  coins: "3 coins",
  "wonder stages": "Wonder stage",
  "victory tokens": "military victory token",
  white: "Leader",
};
const owners = {
  you: "you have",
  neighbours: "your neighbors have",
  "you + neighbours": "you and your neighbors have",
};
const goods = {
  raw: "wood, stone, clay and ore",
  manufactured: "glass, loom and papyrus",
};
const sentences = {
  "1 VP / coins (neighbours), up to 10":
    "1 point at the end for each 3 coins your neighbors have, up to 10 points",
  "entomb a recruited leader: twice its cost in VP":
    "Bury a recruited Leader for points worth twice its cost",
  "Any raw material": "Gives you 1 wood, stone, clay or ore each turn",
  "Any manufactured good": "Gives you 1 glass, loom or papyrus each turn",
  "Any science": "Counts as any one science symbol at the end",
  Diplomacy: "Skip the next military conflict",
  "You can stay out of naval battles": "You can stay out of naval conflicts",
};
// The general label leaves out which tokens or cards these four count.
const exceptions = {
  Aganice:
    "One of your science symbols counts as a different one. The game picks the swap worth the most points",
  Enheduanna: "Your most common science symbol counts once more",
  Cells: "2 points at the end for each Age I victory token you have",
  Guardhouse: "3 points at the end for each Age II victory token you have",
  Prison: "4 points at the end for each Age III victory token you have",
  Diocletian: "Take 2 coins each time you build a black card",
  Cornelia: "5 points if you have more yellow cards than each neighbor",
  Theano: "5 points if you have more green cards than each neighbor",
  Eurypyle: "5 points if you have more red cards than each neighbor",
  Phryne: "5 points if you have more blue cards than each neighbor",
  Makeda: "5 points if you have more coins than each neighbor",
  Agrippina: "7 points if she is your only Leader",
  Cynisca: "6 points if you have no defeat tokens",
};
// Effects arrive as short labels such as "1 VP / brown (neighbours)".
function plain(line, name) {
  if (exceptions[name] && !line.startsWith("Cost")) return exceptions[name];
  if (sentences[line]) return sentences[line];
  let m;
  if ((m = line.match(/^(?:(\d+) VP)?(?: ?\+?(\d+)c)? \/ (.+) \((.+)\)$/))) {
    const gains = [
      m[2] && count(m[2], "coin") + " now",
      m[1] && count(m[1], "point") + " at the end",
    ].filter(Boolean);
    const what =
      tallied[m[3]] ||
      m[3].replace("/", ", ").replace("/", " or ") + " card";
    return `${gains.join(" and ")} for each ${what} ${owners[m[4]]}`;
  }
  if ((m = line.match(/^Buy (raw|manufactured) \((.+)\) (\d)c$/)))
    return `Buy ${goods[m[1]]} from ${m[2] === "both" ? "either neighbor" : "your " + m[2] + " neighbor"} for ${count(m[3], "coin")} each`;
  if ((m = line.match(/^others ([+-])(\d+)c \((.+)\)$/)))
    return `${m[3] === "others" ? "Everyone else" : "Each neighbor"} ${m[1] === "+" ? "gains" : "loses"} ${count(m[2], "coin")}`;
  if ((m = line.match(/^(\d+) debt/)))
    return `Each neighbor takes ${m[1]} debt, worth −${count(m[1], "point")}`;
  if ((m = line.match(/^\+war token \((\d)\)$/)))
    return `Take a military victory token worth ${count(m[1], "point")}`;
  if ((m = line.match(/^(\d+) Victory pts?$/))) return count(m[1], "point");
  if ((m = line.match(/^\+(\d+) Coins?$/)))
    return `Take ${count(m[1], "coin")}`;
  if ((m = line.match(/^(\d+) Shields?$/)))
    return `${count(m[1], "shield")} for military conflicts`;
  if ((m = line.match(/^(Age I+) participation pawn$/)))
    return `Take an ${m[1]} participation pawn`;
  if (/^(Compass|Gear|Tablet)$/.test(line))
    return `Science symbol: ${line.toLowerCase()}`;
  line = line
    .replaceAll("neighbour", "neighbor")
    .replaceAll("colour", "color")
    .replace("guild (purple)", "purple")
    .replace("once/turn", "Once per turn,")
    .replace(/^\+(\d+) coins each/, "Take $1 coins each")
    .replace(/^\+(\d+) VP/, "$1 extra points")
    .replace(/^(\d+) VP/, (_, n) => count(n, "point"))
    .replace(/(\d+) VP/, (_, n) => count(n, "point"));
  return line[0].toUpperCase() + line.slice(1);
}
const isResource = (l) =>
  l
    .split(" / ")
    .every((k) =>
      /^(Wood|Stone|Clay|Ore|Glass|Loom|Papyrus)$/.test(k),
    );
function cardLines(n, view = state) {
  const d = printFor(n, view);
  const text = view.cards[n].text.filter((l) => !/^(Free if|Unlocks)/.test(l));
  const made = text.filter(isResource);
  return [
    n,
    ...text.filter((l) => !isResource(l)).map((l) => plain(l, n)),
    ...(made.length
      ? [
          `Gives you ${made.length} ${made[0].toLowerCase().replaceAll(" / ", " or ")} each turn`,
        ]
      : []),
    ...(d.requires ? [`Free if you have ${d.requires}`] : []),
    ...(d.chains
      ? [`Lets you build ${d.chains.join(" and ")} for free later`]
      : []),
  ];
}
// Symbols that explain themselves. Other effects also get a sentence.
const anyOf = {
  "Any raw material": ["Wood", "Stone", "Clay", "Ore"],
  "Any manufactured good": ["Glass", "Papyrus", "Loom"],
  "Any science": ["Compass", "Tablet", "Gear"],
};
const needsNoWords = (l) =>
  /^\+?\d+ (Victory pts?|Coins?|Shields?)$|^(Compass|Gear|Tablet)$|^Any (raw|manufactured|science)/.test(
    l,
  );
function effectLine(l, name) {
  const sentence = esc(plain(l, name));
  return needsNoWords(l) && !exceptions[name]
    ? `<span class="effect" role="img" aria-label="${sentence}" title="${sentence}">${anyOf[l] ? anyOf[l].map(stageSymbols).join("/") : boardEffect(l)}</span>`
    : `<span class="effect">${name ? "" : stageArt(l)} ${sentence}</span>`;
}
// When each kind of printed effect does something for its owner.
const timing = {
  production: "Each turn",
  trade: "Each turn",
  starting_resource_discount: "Each turn",
  produce_owned: "Each turn",
  produce_unowned: "Each turn",
  bank_purchase: "Each turn",
  coins: "Now",
  grant: "Now",
  copy_leader: "Now",
  cash_stage: "Now",
  leader_swap: "Now",
  freeze_passing: "Once per game",
  tile_rewards: "From now on",
  plunder: "Now",
  plunder_per: "Now",
  gain_token: "Now",
  debt: "Now",
  build_from_discard: "Now",
  cash_defeats: "Now",
  military: "In military conflicts",
  war_choice: "In military conflicts",
  diplomacy: "In military conflicts",
  redirect_defeats: "In military conflicts",
  victory_income: "In military conflicts",
  resource_discount: "From now on",
  build_free: "From now on",
  build_income: "From now on",
  naval: "In naval conflicts",
  boarding: "In military conflicts",
  advance_fleet: "Now",
  pirates: "Now",
  draw_island: "Now",
  far_trade: "Each turn",
  fleet_power: "From now on",
};
const abilityTiming = {
  Nitocris: "Now",
  Telesilla: "Now",
  Arsinoe: "Now",
  Berenice: "Each turn",
  Caligula: "Each Age",
  Octavia: "From now on",
};
const whenApplies = (e, name) =>
  e.type === "tally" && e.coins_each
    ? e.vp_each
      ? "Now and at the end"
      : "Now"
    : abilityTiming[name] || timing[e.type] || "At the end";
const swatch = (color) =>
  `<span class="swatch ${color}" role="img" aria-label="${types[color]} card" title="${types[color]} card"></span>`;
const factRow = (label, content) =>
  `<div class="fact"><b>${label}</b><span>${content}</span></div>`;
// One effect: its printed symbol, when it counts and what it does in words.
const effectRow = (symbol, when, words) =>
  `<div class="does">${symbol ? `<span class="symbol" aria-hidden="true">${symbol}</span>` : ""}<span class="words"><small>${when}</small>${words}</span></div>`;
function effectSymbol(e, l, n, d) {
  if (e.type === "tally")
    return `${e.coins_each ? medallion(e.coins_each, "gold") : ""}${e.vp_each ? medallion(e.vp_each) : ""}${map(e.colors || [], swatch)}`;
  if (needsNoWords(l) && !exceptions[n])
    return anyOf[l] ? anyOf[l].map(stageSymbols).join("/") : boardEffect(l);
  return d.effects.length === 1 ? printEffect(n, d) : stageArt(l);
}
// The label above a sentence tells when, so the sentence leaves it out.
const saidAlready = {
  Now: / now\b/,
  "At the end": / at the end\b|^At game end, /,
  "Each turn": /^Gives you | each turn$|^Once per turn,? |,? once per turn$/g,
  "Each Age": / each Age$/,
};
function effectRows(n, view) {
  const d = printFor(n, view);
  const lines = view.cards[n].text.filter((l) => !/^(Free if|Unlocks|Cost)/.test(l));
  const rows = new Map();
  d.effects.forEach((e, k) => {
    const l = lines[k],
      made = isResource(l),
      when = whenApplies(e, n);
    const row = rows.get(l) || { when, made: 0, e, l };
    if (made) row.made++;
    rows.set(made ? l : k, row);
  });
  return map([...rows.values()], ({ when, made, e, l }) => {
    if (made)
      return effectRow(
        l.split(" / ").map(stageSymbols).join("/").repeat(made),
        when,
        `${made} ${l.toLowerCase().replaceAll(" / ", " or ")}`,
      );
    const words = plain(l, n).replace(saidAlready[when] || "", "");
    return effectRow(effectSymbol(e, l, n, d), when, esc(words[0].toUpperCase() + words.slice(1)));
  });
}
// Their words, with where they come from, and their voice.
function leaderQuote(n) {
  const [line, source] = leaderLines[n] || [];
  return line ? `<blockquote class="quote"><button type="button" data-cmd="hear:${esc(n)}" aria-label="Hear ${esc(n)}" title="Hear ${esc(n)}">${icon("sound")}</button><p>“${esc(line)}”<small>${esc(source || "Written for this game")}</small></p></blockquote>` : "";
}
function details(n, view = state, extra = "", source = "") {
  const d = printFor(n, view),
    color = view.cards[n].color;
  const cost = view.cards[n].text.find((l) => l.startsWith("Cost"))?.slice(6);
  const price =
    cost === "free"
      ? "Free"
      : /^1 coin (per|for each) /.test(cost)
        ? `${coinCount(1)}<i>${cost.slice(7)}</i>`
        : /coin/.test(cost || "")
          ? stageSymbols(cost) + (/,/.test(cost) ? `<i>${esc(cost.toLowerCase())}</i>` : "")
          : `${stageSymbols(cost || "")}<i>${esc((cost || "").toLowerCase())}</i>`;
  return `<div class="card-details"><header><small class="kind ${color}">${types[color] || `Level ${view.cards[n].level || catalogData.islands[n].level} island`}</small>${source && `<small class="source">${esc(source)}</small>`}<strong>${esc(n)}</strong></header>
 ${effectRows(n, view)}<div class="facts">${cost ? factRow("Cost", price) : ""}${d.requires ? factRow("Chain", `Free if you have ${esc(d.requires)}`) : ""}${d.chains ? factRow("Later", `Makes ${esc(d.chains.join(" and "))} free`) : ""}</div>${leaderQuote(n)}${extra}</div>`;
}
// Two copies of a structure have the same legal actions. Keep the original
// server indices so a saved, locked choice still refers to the same move.
function choicesFor(actions, name) {
  const seen = new Set();
  return actions.filter(({ index, ...move }) => {
    if (move.name !== name) return false;
    const key = JSON.stringify(move);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
const hintTextSafe = (h) => (h ? hintText(h) : "");
function card(n, cmd, playable = true, view = state, chosen = false) {
  const hint =
    cmd.startsWith("card:") && typeof hintFor === "function"
      ? hintFor(n)
      : null;
  const chained =
    cmd.startsWith("card:") &&
    view.actions.some((a) => a.name === n && a.detail === "Chain");
  const label = esc(
    cardLines(n, view).join(" · ") +
      (playable ? "" : " · Cannot build") +
      (hintTextSafe(hint) ? " · " + hintTextSafe(hint) : ""),
  );
  // The printed name is tiny at hand size, so repeat it over the illustration.
  const caption = cmd.startsWith("card:")
    ? `<span class="card-name">${esc(n)}</span>`
    : "";
  const content = `<span class="front" aria-hidden="true">${cardFront(n, view)}${caption}</span>`;
  if (cmd === "info")
    return `<div class="printed" role="img" aria-label="${label}">${content}</div>`;
  return `<button type="button" class="printed ${playable ? (chained ? "chained" : "") : "blocked"}${chosen ? " chosen" : ""}" data-cmd="${esc(cmd)}" aria-label="${label}${chosen ? " · Your choice" : ""}">${content}${chosen ? '<span aria-hidden="true" class="price-tag chosen">✓ Your choice</span>' : hint ? priceTag(hint, playable) : ""}</button>`;
}
function coinCount(n) {
  const unit = n === 1 ? "coin" : "coins";
  return `<span class="balance" aria-label="${n} ${unit}">${n} ${piece("coin", unit)}</span>`;
}
const signed = (n) => (n < 0 ? "−" : n ? "+" : "") + Math.abs(n);
// Points on one military token, or on all of them: green for a gain, red for a loss.
const warPoints = (n, title = "") =>
  `<span class="war-points ${n > 0 ? "win" : n < 0 ? "loss" : ""}"${title ? ` title="${title}"` : ""}>${signed(n)}</span>`;
const debtOf = (c) => c.debt + (c.edifice_debt || 0);
const warTotal = (c) => c.tokens.reduce((a, b) => a + b, 0);
// "2 victory tokens (+4 VP) · 1 defeat token (−1 VP)"
function warRecord(c) {
  return [
    [c.tokens.filter((v) => v > 0), "victory token"],
    [c.tokens.filter((v) => v < 0), "defeat token"],
  ]
    .filter(([list]) => list.length)
    .map(
      ([list, word]) =>
        `${count(list.length, word)} (${signed(list.reduce((a, b) => a + b, 0))} VP)`,
    )
    .join(" · ");
}
// Every number at the table has its own cell and name, so strength and points
// cannot be mistaken for each other.
const stat = (kind, label, value, title) =>
  `<span class="stat ${kind}" title="${title}"><span class="stat-value">${value}</span><small>${label}</small></span>`;
const coinStat = (c) =>
  stat("coins", "Coins", coinCount(c.coins), "Coins in the treasury");
const shieldStat = (c) =>
  stat(
    "shields",
    "Shields",
    `${c.shields} ${piece("shield", "")}`,
    "Military strength for the next military conflict, not points",
  );
const navalStat = (c) =>
  c.shipyard ? stat("naval", "Naval", `${c.shipyard.naval} ${anchor}`, "Strength for the next naval conflict, not points") : "";
const pointStats = (c) =>
  stat(
    "war",
    "Military VP",
    warPoints(warTotal(c)),
    warRecord(c) || "No victory or defeat tokens yet",
  ) +
  stat(
    "science",
    "Science VP",
    `${c.score_breakdown.science} ${piece("gear", "")}`,
    "Points from science",
  ) +
  debtStat(c);
const debtStat = (c) =>
  debtOf(c)
    ? stat(
        "owed",
        "Debt",
        `<span class="debt">−${debtOf(c)}</span>`,
        `Debt costs ${debtOf(c)} VP at the end`,
      )
    : "";
// During play only what you decide with. The points are one click away, in the city.
function stats(c, brief = false) {
  return `<span class="stats">${coinStat(c)}${shieldStat(c)}${navalStat(c)}${c.diplomacy ? stat("peace", "Diplomacy", emblem("c37"), "Diplomacy: skips the next military conflict") : ""}${brief ? debtStat(c) : pointStats(c)}</span>`;
}
function resources(c, tradeOnly = false) {
  return `<span class="production" title="${tradeOnly ? "Tradeable production" : "Production"}">${map(tradeOnly ? c.trade_production || c.production : c.production, (slot) => `<span>${slot.map((r) => piece(r, { bricks: "clay", paper: "papyrus", linen: "loom" }[r] || r)).join("/")}${slot.length === 1 && c.plenty?.includes(slot[0]) ? "∞" : ""}</span>`)}</span>`;
}

// Stage descriptions are supplied as display strings by the board API.
// Preserve the text for compound or special costs we cannot represent.
function stageSymbols(line) {
  const keys = {
    wood: "wood",
    stone: "stone",
    clay: "bricks",
    ore: "ore",
    loom: "linen",
    papyrus: "paper",
    glass: "glass",
  };
  const group = line.split(", ").map((part) => {
    const [, count, kind] = part.match(/^([+]?\d+)?\s*([a-z ]+)$/i) || [];
    if (!kind) return null;
    const k = kind.toLowerCase(),
      n = Number(count || 1);
    if (keys[k]) return piece(keys[k], kind).repeat(n);
    if (k === "shield" || k === "shields") return piece("shield").repeat(n);
    if (k === "victory pts" || k === "victory pt") return medallion(n);
    if (k === "coins" || k === "coin") return coinCount(n);
    if (k === "any science") return emblem("e698");
    if (["compass", "gear", "tablet"].includes(k)) return piece(k);
    return null;
  });
  return group.every(Boolean)
    ? `<span class="stage-print" role="img" aria-label="${esc(line)}" title="${esc(line)}">${group.join("")}</span>`
    : txt(line);
}
