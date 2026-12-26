// The rules of the second edition base game, then what each expansion adds.
const supplied = (books) => (printedArt ? books : {});
const sample = (n, note) =>
  `<figure>${card(n, "info", true, catalogData)}<figcaption>${note}</figcaption></figure>`;
// The publisher's own documents for each expansion.
const asmodee = "https://cdn.svc.asmodee.net/";
const rulebooks = {
  ...supplied({
    base: { "Base rules": "/rulebooks/rules.pdf", "Cards and chains": "/rulebooks/cards.pdf", "Card effects": "/rulebooks/effects.pdf" },
  }),
  leaders: {
    "Leaders rulebook": asmodee + "production-rprod/storage/downloads/games/7wonders-leaders/en/7le-en02-rules-159889321597WYA.pdf",
    ...supplied({ "Leaders card effects": "/rulebooks/leaders.pdf" }),
  },
  cities: {
    "Cities rulebook": asmodee + "production-rprod/storage/downloads/games/7wonders-cities/en/7ci-en02-rules-1598902741Hvn9n.pdf",
    ...supplied({ "Cities card effects": "/rulebooks/cities.pdf" }),
  },
  wonderpack: {
    "Wonder Pack rules": "https://desktopgames.com.ua/games/647/7_wonders_wonder_pack_rules_en.pdf",
  },
  babel: {
    "Babel rulebook": "https://cdn.1j1ju.com/medias/86/90/72-7-wonders-babel-rulebook.pdf",
  },
  armada: {
    "Armada rulebook": asmodee + "production-rprod/storage/downloads/games/7wonders-armada/en/7ar-en02-rules-1598904236sa0W2.pdf",
    "Armada card effects": "https://play.7wonders-online.com/assets/rules/2nd/armada-effects.pdf",
  },
  edifice: {
    "Edifice rulebook": asmodee + "production-asmodeeca/uploads/2023/01/7ED_EN02_Rules.pdf",
    "Edifice card effects": asmodee + "production-rprod/storage/downloads/games/7wonders-edifice/7ed-en02-effects-description-1674056739jgWJn.pdf",
  },
};
// One video for each topic: its title and what it is about. The build is in the address, so nobody sees an old copy.
let videoFolder = "";
const videos = {
  screen: ["The game table", "Where to find everything"],
  ending: ["Ages and scoring", "What is scored, and in which order"],
  leaders: ["Leaders", "Famous people with special powers"],
  cities: ["Cities", "Black cards, debt and diplomacy"],
  edifice: ["Edifice", "Projects the whole table builds"],
  babel: ["Tower of Babel", "Tiles that change the rules"],
  armada: ["Armada", "Fleets, islands and the naval conflict"],
};
const videoFile = (name) => `${videoFolder}${name}?v=${root.dataset.build}`;
const videoButton = (key) =>
  videoFolder ? `<button type="button" class="watch-video" data-cmd="video:${key}">▶ Watch</button>` : "";
function playVideo(key) {
  modal(`<div class="video"><h2>${videos[key][0]}</h2><video id="video" controls playsinline preload="metadata" poster="${videoFile(key + ".jpg")}" src="${videoFile(key + ".mp4")}"><track kind="captions" srclang="en" label="English" src="${videoFile(key + ".vtt")}"></video></div>`);
  const video = $("#video");
  // The game's own music waits while the video plays.
  video.onplay = video.onpause = updateMusic;
  video.play().catch(() => {});
}
const videoList = (part) =>
  videoFolder
    ? `<section class="videos" aria-label="Videos">${map(Object.entries(videos).filter(([key]) => key in expand === part), ([key, [title, about]]) => `<button type="button" data-cmd="video:${key}"><img src="${videoFile(key + ".jpg")}" alt=""><span><b>${title}</b>${about}</span></button>`)}</section>`
    : "";
const chapter = (id, title, body) =>
  `<section class="chapter" id="rules-${id}"><h3>${title}</h3>${body}${rulebooks[id] ? `<p class="rulebooks">${map(Object.entries(rulebooks[id]), ([name, link]) => `<a target="_blank" rel="noopener" href="${link}">${name} (PDF) ↗</a>`)}</p>` : ""}</section>`;
const cardColors = [
  ["Lumber Yard", "Brown", "Make wood, stone, clay or ore. Neighbors can buy it."],
  ["Loom", "Grey", "Make glass, loom or papyrus. Neighbors can buy it."],
  ["Baths", "Blue", "Give the points printed on them."],
  ["Tavern", "Yellow", "Give coins, cheaper trade, or resources only you can use."],
  ["Barracks", "Red", "Add shields for the military conflict at the end of each Age."],
  ["Workshop", "Green", "Collect science symbols that grow in value."],
  ["Workers Guild", "Purple", "Age III only. Score for what you and your neighbors built."],
];
const scoring = [
  ["Military", "Add your victory tokens and subtract your defeats."],
  ["Treasury", "1 point for every 3 coins you have left."],
  ["Wonder", "The points on the stages you built."],
  ["Civilian", "The points on your blue cards."],
  ["Commercial", "End points on some Age III yellow cards."],
  ["Guilds", "What each of your purple cards counts."],
  ["Science", "See the example below."],
];
const chapters = {
  goal: [
    "Goal",
    () =>
      `<p>You lead an ancient city. Over three Ages you build it up one card at a time. After Age III, the city with the most points wins.</p>
 <p class="note"><b>First game?</b> Choose <b>Base game</b> when you create a game. The rulebook suggests playing the Day sides until you know the cards.</p>`,
  ],
  setup: [
    "Setup",
    () =>
      `<ul><li>Everyone gets one Wonder and plays its Day or Night side.</li><li>Everyone starts with ${coinCount(3)} and the resource printed on their Wonder.</li><li>Each Age starts with a new hand of 7 cards.</li><li>Your neighbors are the players directly to your left and right. You only trade and fight with them.</li></ul>`,
  ],
  turn: [
    "Your turn",
    () => `<p>Everyone plays at the same time. Choose one card from your hand and do one of three things with it:</p>
 <div class="uses"><div><b>Build it</b>Pay its cost and add it to your city. You can never have two cards with the same name.</div><div><b>Build a Wonder stage</b>Pay the cost on your Wonder. The card goes face down underneath, so any card works. Stages go from left to right.</div><div><b>Discard it</b>Take ${coinCount(3)}.</div></div>
 <p>Then pass the rest of your hand: to the <b>left</b> in Ages I and III, to the <b>right</b> in Age II. An Age has six turns. On the last one you choose between two cards and the other is discarded.</p>`,
  ],
  paying: [
    "Paying for cards",
    () => `<ul><li><b>Your own resources</b> are never used up. Every symbol in your city works once each turn.</li><li><b>Missing something?</b> Buy it from a neighbor who makes it, for ${coinCount(2)} per resource. They cannot refuse, and they keep using it too.</li><li>You can buy from their Wonder’s starting resource and their brown and grey cards. You cannot buy from yellow cards or Wonder stages.</li><li>Coins you receive this turn can only be spent from the next turn.</li><li><b>Chains</b> make some later cards free if you built the card before them. The game marks these with ⛓.</li></ul>
 <p class="note">You do not need to work this out. The label under each card shows the cheapest price, or what is missing.</p>`,
  ],
  war: [
    "Military conflicts",
    () => `<p>At the end of each Age, compare your ${piece("shield", "shields")} with each neighbor separately.</p>
 <table class="rules-table"><tr><th></th><th>Age I</th><th>Age II</th><th>Age III</th></tr><tr><td>More shields</td><td>${piece("1", "1 point")} +1</td><td>${piece("3", "3 points")} +3</td><td>${piece("5", "5 points")} +5</td></tr><tr><td>Fewer shields</td><td>${piece("-1", "minus 1 point")} −1</td><td>${piece("-1", "minus 1 point")} −1</td><td>${piece("-1", "minus 1 point")} −1</td></tr><tr><td>The same</td><td colspan="3">Nothing happens</td></tr></table>`,
  ],
  cards: [
    "Card colors",
    () =>
      `<div class="samples">${map(cardColors, ([n, color, note]) => sample(n, `<b>${color}</b>${note}`))}</div>`,
  ],
  scoring: [
    "Scoring",
    () => `<table class="rules-table">${map(scoring, ([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`)}</table>
 <h4>Science example</h4>
 <p>Each kind of symbol scores its count times itself, so 1, 2, 3 or 4 of a kind give 1, 4, 9 or 16 points. Every set of three different symbols adds 7 more.</p>
 <p class="sum"><span>${piece("tablet").repeat(3)} 9</span> + <span>${piece("gear").repeat(2)} 4</span> + <span>${piece("compass")} 1</span> + <span>1 set 7</span> = <b>21 points</b></p>
 <p>On a tie, the player with more coins wins. If that is also equal, they share the win.</p>`,
  ],
  leaders: [
    "Leaders",
    () => `${videoButton("leaders")}<ul><li>Start with ${coinCount(6)} instead of 3.</li><li>Before Age I, draft four Leaders. Keep one and pass the rest to the right each time.</li><li>At the start of each Age, use one of your Leaders: pay its coins to recruit it, put it under a Wonder stage, or discard it for ${coinCount(3)}.</li></ul>`,
  ],
  cities: [
    "Cities",
    () => `${videoButton("cities")}<ul><li>Black cards join each Age. Hands have 8 cards, so an Age has seven turns.</li><li><b>Coin losses</b> hit other players. Pay with coins. For each coin you do not have, take 1 debt, worth −1 point at the end. You may also take debt to keep your coins.</li><li><b>Diplomacy</b> ${emblem("c37")} lets you skip the next military conflict. Your two neighbors then face each other.</li></ul>`,
  ],
  wonderpack: [
    "Wonder Pack",
    () => `<p>This expansion adds Wonders and changes no other rule.</p><ul><li><b>Great Wall</b> has four stages. Build them in any order.</li><li><b>Stonehenge</b> scores for the stone on your brown cards. On the Night side, the last stage also scores for the color of the card you put under it: 1 point for each card of that color your neighbors have.</li><li><b>Manneken Pis</b> starts with 4 extra coins and no resource. Its Day stages copy your neighbors: the first stage on your left, the second on your right and the last on your left, for the same cost. Its Night side has one large stage.</li></ul>`,
  ],
  edifice: [
    "Edifice",
    () => `${videoButton("edifice")}<p>An official expansion from 2023. Everyone can help build one large project in each Age, and those who did not help pay if it fails. It also adds the Wonders Carthage and Ur.</p><ul><li>Each Age has one shared project with a few pawns: two for 3 players, three for 4 or 5, four for 6 and five for 7.</li><li>When you build a Wonder stage, you can also <b>join</b> the project. Pay its coins and take a pawn ${pawn(1)}${pawn(2)}${pawn(3)}. You can join once each Age.</li><li><b>Built</b> as soon as the last pawn is taken. Everyone with a pawn gets the reward at once.</li><li><b>Failed</b> if pawns are left when the Age ends, before the military conflicts. Everyone without a pawn pays the penalty. If you cannot, take debt: 2, 3 or 5 points in Ages I, II and III.</li></ul>
 <p class="note">Some values were not in any public source, so we chose them: the penalties of Artisan District, Factory, Agora and Money Changer, the shields of Concentric Castle, and parts of the Night sides of Carthage and Ur.</p>`,
  ],
  promos: [
    "Promos",
    () => `<ul><li><b>Bonus guilds</b> join the pool of purple cards in Age III. Shadow and Forgers need Cities, Diplomats and Courtesans need Leaders and Engineers needs Edifice.</li><li><b>Courtesans Guild</b> copies a Leader that a neighbor recruited. The copy works like the original but is not a Leader in your city.</li><li><b>Louis</b> and <b>Cédrick & Thomas</b> join the Leaders. Recruit Cédrick & Thomas and you decide at the end of that Age whether there are no military conflicts or two.</li><li><b>Stevie</b> builds a Wonder stage when you recruit him. He costs 1 coin for each resource of that stage.</li><li><b>Esteban</b> can freeze passing once per game. Select <b>Freeze passing</b> before you pick your card. After that turn everyone keeps their hand and plays another card from it. Nobody can copy him.</li><li><b>Wil</b> makes each opponent give up a Leader in secret. You play one of them for free and they draw new ones.</li><li><b>Nimrod</b> needs Tower of Babel. He pays 3 coins for each tile you lay after recruiting him, and 1 point at the end for each tile you laid.</li><li><b>Catan</b> needs Leaders. It starts without a resource. Its harbor turns two equal resources from your brown or grey cards into any one resource, once per turn. The game does this for you when it makes a card cheaper.</li></ul>`,
  ],
  babel: [
    "Tower of Babel",
    () => `${videoButton("babel")}<ul><li>Before Age I everyone gets three tiles, keeps one and passes the rest to the right, until everyone has three again.</li><li>Each turn you can <b>discard your card to lay a tile</b> instead of taking ${coinCount(3)}. You can also discard a Leader for it.</li><li>Tiles are revealed at the end of the turn, lowest number first. They count for <b>everyone</b> from the next turn.</li><li>Three tiles are visible with 3 or 4 players and four with 5 or more. A new tile covers the oldest one, which then stops counting.</li><li>The tiles you laid score <b>2 points for one, 5 for two or 10 for three</b>, also after they are covered. Tiles you still hold score nothing.</li></ul>
 <h4>All tiles</h4><ul class="tile-list">${map(Object.keys(catalogData.tiles), (n) => `<li>${tileLine(n)}</li>`)}</ul>`,
  ],
  armada: [
    "Armada",
    () => `${videoButton("armada")}<p>Start each Age with 8 cards, or 9 with Cities. Everyone gets a Shipyard with four fleets. If you play <b>Siracusa</b>, build its stages in any order.</p>
 <h4>Moving a fleet</h4>
 <ul>
 <li>When you build a red, yellow, blue or green card, you can also pay for the next space on the track of that color. Your fleet then moves one space. You can do this with a free card too, but you still pay for the space.</li>
 <li>You pay both prices in the same turn, so each resource counts once. If the card and the space both need wood, you need two wood. You can buy what you lack from your neighbors.</li>
 <li>Other colors and Leaders do not let you pay for a move. A free move printed on a card is extra.</li>
 <li>A Wonder stage lets you move the fleet marked with the Wonder symbol. With Edifice, choose either naval construction or joining the project. You cannot do both on one stage.</li>
 <li>When you discard, you can move your yellow fleet for free instead of taking ${coinCount(3)}.</li>
 </ul>
 <h4>How the fleets become points</h4>
 <ul>
 <li><b>Red</b> adds naval strength. It scores nothing by itself, but you compare it with everyone at the end of each Age and win or lose points. <b>Blue</b> scores 1, 2, 4, 6, 8 or 10 points for the space you reach by the end of the game. Only the last space counts.</li>
 <li><b>Yellow</b> gives coins, raises your commercial level and can tax other players. Only the highest tax applies each turn. Subtract your commercial level from the tax you owe. Each pirate attack costs you one coin per commercial level.</li>
 <li><b>Green</b> lets you explore Islands. If you alone explore a level, choose one of four cards. Otherwise split that level’s deck evenly among the explorers and keep one each. Neighbors cannot buy Island resources.</li>
 </ul>
 <h4>At the end of each Age</h4>
 <p><b>Boarding</b> adds a military conflict, even with Diplomacy. As printed, Pier boards the player to the right of your right neighbor.</p>
 <p>After the military conflicts, compare <b>naval strength</b> with everyone taking part. In Ages I, II and III, last place loses 1, 2 or 3 points, first gains 3, 5 or 7 and second gains 1, 3 or 5. Tied leaders each get the second prize and nobody else wins. A tie for second earns nothing. All tied for last lose points unless everyone ties, in which case nobody scores.</p>
 <p>Each Guild scores at most 10 points. For ties between your most common science symbols and for Rainbow Island’s color, the game automatically picks the highest score.</p>
 <h4>Teams of two</h4>
 <p>With 4 or 6 seats, the host can turn on teams. Partners sit next to each other and win or lose together.</p>
 <ul>
 <li>Partners can look at each other’s hand and Leaders, and write to each other under <b>Partner only</b> in the chat. Coins, cards and Babel tiles stay separate.</li>
 <li>You never fight your partner. Against the neighbor on your other side you win or lose <b>two</b> military tokens. A boarding still gives one.</li>
 <li><b>Diplomacy</b> works only for the player who has it. You and your opponent still fight, but for one token each. If both of you use it, there is no fight.</li>
 <li>You must build through a chain if you can, so another free build does not work on that card.</li>
 <li>Trade, naval conflicts, taxes, pirates and coin losses treat your partner like any other player.</li>
 <li>At the end, add both partners’ points. On a tie, the team with more coins wins. If that is also equal, they share the win.</li>
 </ul>`,
  ],
  house: [
    "House rules",
    () => `<p>These are our own additions, not part of the printed game. The host turns them on under <b>House rules</b> in a normal game. Ranked games never have them.</p><ul><li><b>Quick game</b> ends after Age II.</li><li><b>Secret ambitions</b> gives everyone a goal that only they see. Reach it by the end for 6 points.</li><li><b>Age decrees</b> adds one rule for everyone in Age II and another in Age III. You learn each one an Age ahead.</li><li><b>Siege</b> replaces the military conflicts. At the end of each Age an empire attacks every city. Yours holds if your shields, plus half of each neighbor’s, reach its strength. The table starts with two more walls than players and loses one for each city that falls. While a wall stands at the end, everyone wins.</li></ul>
 <h4>Other ways to play</h4><ul><li><b>Over days</b> gives everyone up to 24 hours for each turn. The lobby shows where it is your turn.</li><li>The <b>Warlord</b>, the <b>Merchant</b> and the <b>Scholar</b> play as well as a Hard bot, each in their own way.</li></ul>`,
  ],
  online: [
    "Playing online",
    () => `<ul><li>With a timer, the game plays the first available move for anyone who runs out of time.</li><li>If you leave or lose your connection, a bot covers for you until you open the game again. A game over days waits for you instead.</li><li>Your moves stay secret until everyone has chosen. Until then you can undo yours or pick another card.</li><li><b>AI agents</b> such as Claude or ChatGPT can take a seat too. The host selects <b>+ AI agent</b> in the waiting room and sends the agent the message shown there.</li></ul>`,
  ],
};
const chapterLinks = (fits) => `<nav class="chapter-links" aria-label="Chapters">${map(Object.entries(chapters).filter(([k]) => fits(k)), ([k, [title]]) => btn(title, "chapter:" + k))}</nav>`;
function rulesPage() {
  return `<p>${btn("Show the tips again", "tipsOn")}</p><h2>Start with the base game</h2>${videoList(false)}${chapterLinks((k) => !(k in expand) && !["house", "online"].includes(k))}<h2>Then add one expansion at a time</h2>${videoList(true)}${chapterLinks((k) => k in expand)}<h2>On this site</h2>${chapterLinks((k) => ["house", "online"].includes(k))}<h2>Rules</h2>${map(Object.entries(chapters), ([k, [title, body]]) => chapter(k, title, body()))}`;
}
// The publisher's own documents, sorted by game. How to play has our explanation and the videos.
const rulebooksPage = () =>
  map(Object.entries(rulebooks), ([set, books]) => `<section class="book-set"><h2>${expand[set]}</h2><div class="books">${map(Object.entries(books), ([name, link]) => `<a class="roomline" target="_blank" rel="noopener" href="${link}">${icon("library")}<h3>${name}</h3><span>PDF ↗</span></a>`)}</div></section>`);
