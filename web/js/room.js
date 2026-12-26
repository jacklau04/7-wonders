// Create game and the waiting room, up to the choice of a Wonder.
const modes = {
  random: "Random",
  choice: "Choose from",
  pick: "Free pick",
  draft: "Draft",
};
const sideNames = { free: "Player’s choice", A: "Day", B: "Night" };
const paces = {
  off: "No timer",
  blitz: "Fast",
  normal: "Normal",
  casual: "Slow",
  days: "Over days",
};
function invitation(r) {
  if (r.mine) return api("sync", { code: r.code, version: null });
  const late = r.status === "playing";
  if (r.status !== "open" && !late)
    return notify("This game is full. You can watch it when it starts.");
  if (!r.locked) return late ? watchGame(r.code) : api("join", { code: r.code });
  modal(
    `<h2>${icon("lock")} ${esc(r.title)}</h2><p>Hosted by ${esc(r.host)} · ${r.code}</p><form id="join"><label>Room password<input name="password" type="password" autocomplete="off" required></label><div class="error" role="alert"></div><button class="primary">${late ? "Watch" : "Join game"}</button></form>`,
  );
  $("#join").onsubmit = (e) => {
    e.preventDefault();
    const password = new FormData(e.target).get("password");
    if (late) watchGame(r.code, password);
    else api("join", { code: r.code, password });
  };
  $("#join input").focus();
}
// Every choice is a tile of one size. Ticking one changes its color and nothing else.
function options(name, values, descriptions, selected) {
  return `<div class="options">${map(Object.entries(values), ([k, v], i) =>
    tile(["expansions", "variants"].includes(name) ? "checkbox" : "radio", name, k, [].concat(selected).includes(k), v, descriptions[i],
      name === "expansions" ? `<a href="#rules-${k}" target="_blank" title="How ${v} works" aria-label="How ${v} works, opens a new tab">?</a>` : ""))}</div>`;
}
const tile = (type, name, value, on, title, about, extra = "") =>
  `<label class="tile"><input type="${type}" name="${name}" value="${value}" ${on ? "checked" : ""}><div><i class="tick"></i><span><b>${title}</b>${about}</span></div>${extra}</label>`;
// The rulebook suggests Day sides and random boards for the first few games.
const presets = {
  first: {
    name: "Beginner",
    about: "Day sides, no expansions, no timer",
    sides: "A",
    expansions: [],
  },
  classic: {
    name: "Base game",
    about: "Choose Day or Night, no expansions",
    sides: "free",
    expansions: [],
  },
  full: {
    name: "All expansions",
    about: "Every card and all 18 Wonders",
    sides: "free",
    expansions: ["leaders", "cities", "wonderpack", "edifice", "promos", "babel", "armada"],
  },
};
function usePreset(key) {
  const form = $("#game-form"),
    p = presets[key];
  form.elements.mode.value = "random";
  form.elements.pace.value = "off";
  form.elements.sides.value = p.sides;
  for (const box of form.elements.variants) box.checked = false;
  for (const box of form.elements.expansions)
    box.checked = p.expansions.includes(box.value);
  form.onchange();
}
const leaderCount = (g) =>
  34 +
  15 * g.expert +
  6 * (g.expansions.includes("cities") && g.bonus) +
  g.expansions.includes("promos") * (5 + g.expansions.includes("babel"));
const rankedText = "all expansions with every Leader, keep one of three Wonders, choose Day or Night yourself, random seats, no teams and no house rules";
const defaults = {
  title: "",
  capacity: 7,
  mode: "random",
  choice_count: 2,
  sides: "free",
  pace: "off",
  seating: "random",
  expansions: [],
  expert: true,
  bonus: true,
  teams: false,
};
const teamSeats = (g) => g.expansions.includes("armada") && [4, 6].includes(g.capacity);
// The host gets the same form again in the room, filled with its settings.
// Every row is always there. One that does not apply is dimmed and says why.
function gameForm(g, room) {
  const row = (name, fields, note = "", cls = "") =>
    `<div class="setting ${cls}"><div>${name}</div><div>${fields}${note && `<p class="setting-note" id="${note}" aria-live="polite"></p>`}</div></div>`;
  const seats = map([3, 4, 5, 6, 7], (n) => `<label><input type="radio" name="capacity" value="${n}" ${n === g.capacity ? "checked" : ""}><div>${n}</div></label>`);
  const group = (symbol, title, rows, cls = "") => `<section class="settings ${cls}"><h3>${icon(symbol)}${title}</h3>${rows}</section>`;
  return `<form id="game-form">
 <section class="game-kind">${options("ranked", { yes: `${icon("ranks")} Ranked`, no: `${icon("dice")} Normal` }, ["Counts on the leaderboard. The rules are always the same.", "Does not count. You choose the rules."], g.ranked ? "yes" : "no")}
 <p class="ranked-only"><b>Every ranked game has the same rules:</b> ${rankedText}. You choose the number of players and the timer.</p></section>
 <section class="presets normal-only"><b>Quick setup</b>${map(Object.entries(presets), ([k, p]) => btn(`<b>${p.name}</b>${p.about}`, "preset:" + k))}</section>
 ${group("lobby", "Room",
   row("Name", `<input aria-label="Game name" name="title" placeholder="Family game" maxlength="36" value="${esc(g.title)}">`) +
   row("Password", `<input aria-label="Room password" type="password" name="password" placeholder="${room?.locked ? "Leave empty to keep the password" : "Leave empty for an open game"}" autocomplete="new-password" maxlength="72">${room?.locked ? '<label class="unlock"><input type="checkbox" name="unlock"> Remove the password</label>' : ""}`) +
   row("Players", `<div class="seats">${seats}</div>`, "seat-note") +
   row("Seat order", options("seating", { random: "Random", fixed: "As they joined" }, ["New neighbors every game", "The host can shuffle"], g.seating), "", "normal-only") +
   row("Turn timer", options("pace", paces, ["Take as long as you like", "5s + 3s per card", "10s + 5s per card", "30s + 15s per card", "Up to 24 hours for each turn"], g.pace), "timer-info"))}
 ${group("library", "Expansions",
   row(`Add to the game${videoFolder ? btn("▶ Watch", "videos", "link") : ""}`, options("expansions", { leaders: "Leaders", cities: "Cities", wonderpack: "Wonder Pack", edifice: "Edifice", promos: "Promos", babel: "Tower of Babel", armada: "Armada" }, ["Draft people with powers", "Black cards and debt", "Three more Wonders", "Projects you build together", "Extra guilds and Leaders", "Tiles that change the rules", "Ships, islands and sea battles"], g.expansions)) +
   row("Extra Leaders", `<div class="options" id="leader-options">${tile("checkbox", "expert", "on", g.expert, "Expert Leaders", "15 more cards")}${tile("checkbox", "bonus", "on", g.bonus, "Cities Leaders", "6 more cards")}</div>`, "leader-note") +
   row("Teams", `<div class="options" id="team-options">${tile("checkbox", "teams", "on", g.teams, "Teams of two", "Partners add up their points")}</div>`, "team-note"), "normal-only")}
 ${group("dice", "House rules",
   row("Add a twist", options("variants", Object.fromEntries(Object.entries(houseRules).map(([k, [n]]) => [k, n])), Object.values(houseRules).map(([, about]) => about), g.variants || []), "variant-note"), "normal-only")}
 ${group("ranks", "Wonders",
   row("How to choose", options("mode", { random: "Random", choice2: "Choose from 2", choice3: "Choose from 3", pick: modes.pick, draft: modes.draft }, ["One is dealt to you", "Two that only you see", "Three that only you see", "Claim any that is left", "Keep one of three"], g.mode === "choice" ? "choice" + g.choice_count : g.mode), "offer-limit") +
   row("Sides", options("sides", sideNames, ["Each player decides", "Day for everyone", "Night for everyone"], g.sides)) +
   '<div class="available-boards"></div>', "normal-only")}
 <div class="error" role="alert"></div><div class="actions create-actions"><p id="game-summary" aria-live="polite"></p>${room ? btn("Cancel", "closePanel") : btn("Cancel", "nav:lobby")}<button class="primary">${room ? "Save changes" : icon("plus") + " Create game"}</button></div>
 ${room ? "<p>Guests are asked to get ready again after a rule change.</p>" : ""}</form>`;
}
function readForm(form) {
  const fd = new FormData(form);
  const seats = { capacity: Number(fd.get("capacity")), expansions: fd.getAll("expansions") };
  const [, mode, count] = fd.get("mode").match(/^(\D+)(\d?)$/);
  const ranked = fd.get("ranked") === "yes";
  return {
    ...Object.fromEntries(fd),
    ...seats,
    variants: fd.getAll("variants"),
    mode,
    choice_count: Number(count) || 2,
    teams: fd.has("teams") && teamSeats(seats),
    expert: fd.has("expert"),
    bonus: fd.has("bonus"),
    unlock: fd.has("unlock"),
    ranked,
    ...(ranked && { ...hub.ranked_rules, expansions: hub.ranked_rules.expansions.slice(1) }),
  };
}
function watchForm(op, seated = 0) {
  const form = $("#game-form");
  let desiredSeats = Number(form.elements.capacity.value);
  const applies = (id, on, note, why) => {
    $(id).inert = !on;
    $(note).textContent = on ? "" : why;
  };
  function updateOptions(e) {
    if (e?.target.name === "capacity") desiredSeats = Number(e.target.value);
    const g = readForm(form),
      modules = g.expansions.sort().join(",");
    form.classList.toggle("ranked", g.ranked);
    const [base, each] = { blitz: [5, 3], normal: [10, 5], casual: [30, 15] }[g.pace] || [];
    $("#timer-info").textContent = base
      ? `The first turn lasts ${base + each * handSize(modules)} seconds. When time runs out, the game plays for you.`
      : g.pace === "days"
        ? "Close the page and come back later. If someone takes more than a day, the game plays for them."
        : "The game waits for everyone.";
    // A rule that does not fit the expansions is taken off and says why.
    const blocked = Object.keys(clash).filter((v) => clash[v].some((x) => g.expansions.includes(x)));
    for (const box of form.elements.variants) {
      box.disabled = blocked.includes(box.value);
      box.checked &&= !box.disabled;
    }
    $("#variant-note").textContent = blocked.length
      ? blocked.map((v) => `${houseRules[v][0]} does not work with ${clash[v].filter((x) => g.expansions.includes(x)).map((x) => expand[x]).join(", ")}.`).join(" ")
      : "These are our own additions, not part of the printed game.";
    applies("#leader-options", modules.includes("leaders"), "#leader-note", "Needs the Leaders expansion.");
    form.elements.bonus.closest("label").inert = !modules.includes("cities");
    const boards = hub.board_pools?.[modules];
    const pool = boards?.length ?? 7;
    const strip = map(boards || [], (w) => `<span ${sceneryStyle(w)}>${esc(cityName(w))}</span>`);
    const label = `See all ${pool} Wonders`;
    if ($(".available-boards summary")?.textContent !== label) {
      const open = $(".available-boards details")?.open;
      $(".available-boards").innerHTML = `<details ${open ? "open" : ""}><summary>${label}</summary><div class="board-strip">${strip}</div></details>`;
    }
    const three = [...form.elements.mode].find((m) => m.value === "choice3");
    three.disabled = pool < 9;
    if (three.disabled && three.checked) {
      form.elements.mode.value = "choice2";
      return updateOptions(e);
    }
    const limit = g.mode === "choice" ? Math.min(7, Math.floor(pool / g.choice_count)) : 7;
    for (const seat of form.elements.capacity) {
      const n = Number(seat.value);
      seat.disabled = n > limit || n < seated;
      seat.checked = n === Math.min(desiredSeats, limit);
    }
    applies("#team-options", teamSeats(readForm(form)), "#team-note", "Needs Armada, and 4 or 6 players.");
    $("#seat-note").textContent = limit < 7 ? `Up to ${limit}, so that everyone gets ${g.choice_count} of the ${pool} Wonders to choose from.` : "Bots can fill empty seats.";
    $("#offer-limit").textContent = pool < 9 ? "Choosing from 3 needs more Wonders. Add an expansion that has some." : `${pool} Wonders are in the game.`;
    $("#game-summary").innerHTML =
      `<b>${g.ranked ? "Ranked" : "Normal"} · ${form.elements.capacity.value} players</b> · ${g.expansions.length === form.querySelectorAll("[name=expansions]").length ? "All expansions" : g.expansions.map((k) => expand[k]).join(", ") || "Base game"}${readForm(form).teams ? " · Teams of two" : ""}${readForm(form).variants.length ? " · " + ruleNames(readForm(form).variants) : ""} · ${paces[g.pace]}`;
    for (const [k, p] of Object.entries(presets))
      $(`[data-cmd="preset:${k}"]`).classList.toggle(
        "selected",
        g.mode === "random" &&
          g.pace === "off" &&
          g.sides === p.sides &&
          !readForm(form).variants.length &&
          modules === [...p.expansions].sort().join(","),
      );
  }
  form.onchange = updateOptions;
  updateOptions();
  form.onsubmit = (e) => {
    e.preventDefault();
    const g = readForm(form);
    if (op === "create") remember.set("ranked", g.ranked);
    api(op, g);
  };
}
function createGame() {
  main.innerHTML =
    heading("create", "") +
    gameForm({ ...defaults, ranked: remember.get("ranked") === true });
  watchForm("create");
}
function changeSettings(s) {
  modal(`<h2>Game options</h2>${gameForm(s, s)}`);
  watchForm("settings", s.players.length);
}
// What this room plays with. Everyone sees it and the host can change it.
function roomOptions(s) {
  const chip = (symbol, text) => `<span>${icon(symbol)}${text}</span>`;
  return `<section class="game-options"><div><b>${icon("options")}Game options ${rankedBadge(s.ranked)}</b><small>${s.ranked ? "This game counts on the leaderboard." : "This game does not count on the leaderboard."}</small><div class="chips">
 ${chip("library", s.expansions.length > 1 ? s.expansions.slice(1).map((x) => expand[x]).join(", ") : "Base game")}
 ${s.expansions.includes("leaders") ? chip("ranks", leaderCount(s) + " Leaders") : ""}
 ${chip("dice", modes[s.mode] + (s.mode === "choice" ? " " + s.choice_count : ""))}
 ${chip(s.sides === "B" ? "moon" : "sun", s.sides === "free" ? "Day or Night" : day(s.sides) + " sides")}
 ${chip("time", paces[s.pace])}${chip("profile", s.capacity + " players" + (s.seating === "random" ? " · random order" : ""))}${s.teams ? chip("react", "Teams of two") : ""}${s.variants?.length ? chip("dice", ruleNames(s.variants)) : ""}${s.locked ? chip("lock", "Password") : ""}</div></div>
 ${s.me === 0 && s.drafting == null ? btn("Change", "settings") : ""}</section>`;
}
function sideSetup(s) {
  const me = s.players[s.me];
  return `<div class="side-setup">
 <small>${esc(s.title)} · Setup · Game ${s.round}</small><h2>${esc(me.wonder)}</h2>
 <p>${me.side ? "You chose " + day(me.side) + ". You can change sides until everyone has chosen." : "Pick a side to play."}</p>
 ${compareBoards(s, me.wonder, true)}
 <h3 aria-live="polite">${s.chosen.length} of ${s.players.length} ready</h3>
 <div class="setup-seats">${map(s.players, (p, i) => `<div>${avatar(p.avatar)} <b>${esc(p.name)}</b> · ${esc(cityName(p.wonder))} · ${s.chosen.includes(i) ? "✓ Ready" : p.away ? "Away · Bot chooses" : "Choosing…"}${pingButton(s, i)}</div>`)}</div>
 ${btn("Leave game", "leaveRoom", "subtle")}</div>`;
}
function toolButton(symbol, label, command, visible = "") {
  return `<button type="button" class="tool-btn" title="${esc(label)}" aria-label="${esc(label)}" data-cmd="${esc(command)}">${icon(symbol)}${esc(visible)}</button>`;
}
function wonderTile(s, w, { command, taken, chosen } = {}) {
  const index = Object.keys(s.wonders).indexOf(w);
  const products = w
    ? [...new Set(Object.values(s.wonders[w]).map((b) => b.produces))]
    : [];
  const label = [cityName(w), ...products, taken?.name].filter(Boolean).join(" · ");
  return `<div class="wonder-tile" ${w ? `data-preview="${index}"` : ""}>
    <button type="button" class="choice ${chosen ? "chosen" : ""}" aria-pressed="${!!chosen}" aria-label="${esc(label)}" style='--image:${boardScenery(w)};--focus:${{ Alexandria: 20, Halicarnassus: 82, Rhodes: 85 }[cityName(w)] ?? 50}%' data-cmd="${command || ""}" ${command ? "" : "disabled"}>
    <span class="tile-res">${map(products, resourceMark)}</span>
    <b>${esc(cityName(w))}</b>${taken ? `<span>${esc(taken.name)}</span>` : ""}</button>
    ${w ? toolButton("magnify", "Compare sides · " + cityName(w), "compare:" + index, "Compare") : ""}
  </div>`;
}
function wonderOffer(s, me) {
  const all = Object.keys(s.wonders);
  const shown =
    s.mode === "draft" ? s.offer : s.mode === "choice" ? all : ["", ...all];
  return `<div class="choices offer-list">${map(shown, (w) => {
    const taken = w && s.players.find((p) => p !== me && p.wonder === w);
    return wonderTile(s, w, {
      taken,
      chosen: w === me.wonder,
      command: taken ? "" : "wonder:" + (all.indexOf(w) + 1),
    });
  })}</div>`;
}
// In a draft by turns, show who is next and your own Wonder.
function draftProgress(s, me) {
  const order = s.players.filter((p) => !p.bot);
  const picking = s.players[s.drafting[0]];
  return `<ol class="pick-order">${map(
    order,
    (p) =>
      `<li class="${p === picking ? "now" : p.wonder ? "done" : ""}">${avatar(p.avatar)}<span><b>${p === me ? "You" : esc(p.name)}</b>${p.wonder ? esc(cityName(p.wonder)) : p === picking ? "Choosing now" : "Waiting"}</span></li>`,
  )}</ol>${me.wonder ? compareBoards(s, me.wonder) : ""}`;
}
const botLevels = { random: "Easy", greedy: "Medium", adaptive: "Hard", warlord: "Warlord", merchant: "Merchant", scholar: "Scholar", neural: "Expert" };
function botControl(p, i, host) {
  const level = p.strategy || "adaptive";
  if (!host) return esc(botLevels[level]) + " bot";
  return `<select aria-label="Difficulty for ${esc(p.name)}" data-bot="${i}">${map(Object.entries(botLevels).filter(([id]) => id !== "neural" || state.expert_bot || level === id), ([id, label]) => `<option value="${id}" ${level === id ? "selected" : ""}>${label} bot</option>`)}</select>`;
}
document.addEventListener("change", (e) => {
  const seat = e.target.dataset.bot;
  if (seat && state?.phase === "lobby")
    api("strategy", {
      seat: +seat,
      name: state.players[seat].name,
      strategy: e.target.value,
    });
});
function lobby(s) {
  const me = s.players[s.me],
    host = s.me === 0,
    draft = s.mode === "draft",
    offer = s.mode === "choice",
    random = s.mode === "random",
    drafting = s.drafting != null,
    gathering = random || (draft && !drafting);
  const choose = !draft || s.offer.length > 0;
  const unready = s.waiting.map((i) => s.players[i]);
  const enough = s.teams ? [4, 6].includes(s.players.length) : s.players.length >= 3;
  const canStart =
    enough && (!offer || me.wonder) && !unready.length;
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  const picker = drafting ? esc(s.players[s.drafting[0]].name) : "";
  const prompt = gathering
    ? canStart
      ? "Ready to start"
      : !enough
        ? "Waiting for players"
        : `${s.players.length - unready.length} of ${s.players.length} ready`
    : !draft
      ? "Choose your Wonder"
      : choose
        ? me.wonder
          ? "You keep " + esc(cityName(me.wonder))
          : "Keep one of these Wonders"
        : me.wonder
          ? "You have " + esc(cityName(me.wonder))
          : picker + " is choosing a Wonder";
  const ahead = s.players.filter((p, i) => i < s.me && !p.bot && !p.wonder);
  const sidesNote =
    s.sides === "free"
      ? "Everyone chooses Day or Night after getting a Wonder."
      : `Everyone plays the ${day(s.sides)} side.`;
  const note = gathering
    ? ""
    : offer
      ? "Only you see these Wonders. Your pick stays private until setup."
      : !draft
        ? "Compare both sides before choosing, or leave your Wonder on Random."
        : choose
          ? me.wonder
            ? "Select another one to change your mind. This is possible until everyone has chosen."
            : "Only you see these Wonders. Select one to see both sides before you keep it." +
              (s.together
                ? ""
                : " There are fewer than two Wonders for each player, so you choose in turn. With more expansions everyone chooses at the same time.")
          : me.wonder
            ? picker + " is choosing now. " + sidesNote
            : ahead.length > 1
              ? `${ahead.length} players choose before you. You will see three Wonders.`
              : "You choose next. You will see three Wonders.";
  const seatLine = (p, i) =>
    offer && i !== s.me
      ? "Choosing in secret"
      : p.wonder || !(draft || offer)
        ? esc(cityName(p.wonder))
        : offer
          ? "Choose a Wonder"
          : p.bot
            ? "Gets a leftover Wonder"
            : s.together && i !== s.me && !s.drafting.includes(i)
              ? "Choosing in secret"
              : "No Wonder yet";
  const wait = drafting
    ? "Play begins after the last pick."
    : s.teams && !enough
      ? "Teams need 4 or 6 players."
    : s.players.length < 3
      ? host
        ? "Invite friends or add bots to reach three players."
        : "The game needs at least three players."
      : offer && !me.wonder
        ? "Pick a Wonder to continue."
        : unready.length
          ? "Not ready yet: " + unready.map((p) => esc(p.name)).join(", ")
          : host
            ? ""
            : "Waiting for " + esc(s.players[0].name) + " to start.";
  const status = (p, i) =>
    drafting && !p.bot
      ? s.drafting.includes(i)
        ? "Choosing…"
        : p.wonder || s.together
          ? "✓ Done"
          : "Waiting"
      : i === 0
        ? "Host"
        : p.bot
          ? botControl(p, i, host && !drafting)
          : p.agent
            ? s.waiting.includes(i) ? "AI · Choosing…" : "AI agent"
            : p.ready
              ? "Ready"
              : "Not ready";
  return `<div class="bar"><div><h2>${esc(s.title)}</h2></div>
 <div class="code"><small>Room code</small><strong>${s.code}</strong>${btn(local ? "How to share" : "Copy link", "copy")}</div></div>
 ${roomOptions(s)}
 <div class="lobbyGrid ${drafting || (offer && !me.wonder) ? "choosing" : ""}"><section>${gathering ? "" : `<header class="room-prompt"><h3>${prompt}</h3>${note && `<p>${note}</p>`}</header>`}
 ${gathering ? beforeStart(s) : choose ? wonderOffer(s, me) : draftProgress(s, me)}</section>
 <aside><div class="bar"><h3>Players · ${s.players.length}/${s.capacity}</h3>${host && !drafting ? `<div class="add-seats">${btn("+ Bot", "bot", "", s.players.length >= s.capacity)}${btn("+ AI agent", "inviteAgent", "", s.players.length >= s.capacity)}</div>` : ""}</div>
 ${map(s.players, (p, i) => `${s.teams && i % 2 === 0 ? `<h4 class="team-name">Team ${i / 2 + 1}</h4>` : ""}<div class="row">${avatar(p.avatar)}<div><b>${esc(p.name)}${i === s.me ? " (you)" : ""}</b>${socialLinks(p.links, p.name)}${gathering ? "" : `<div>${seatLine(p, i)}</div>`}</div><span>${status(p, i)}</span>${pingButton(s, i)}${host && s.teams && !drafting && i > 1 ? `<button type="button" class="clear" data-cmd="up:${i}" title="Move ${esc(p.name)} up one seat" aria-label="Move ${esc(p.name)} up one seat">↑</button>` : ""}${host && i ? `<button type="button" class="clear" data-cmd="remove:${i}" title="Remove ${esc(p.name)}" aria-label="Remove ${esc(p.name)}">×</button>` : ""}</div>`)}
 ${wait && `<p>${wait}</p>`}
 ${host && !drafting && (s.teams || s.seating === "fixed") && s.players.length > 2 ? btn(s.teams ? "Shuffle teams" : "Shuffle seats", "shuffle", "wide subtle") : ""}
 ${drafting ? "" : host ? btn("Start game", "start", "primary wide", !canStart) : btn(me.ready ? "Cancel ready" : "Ready to play", "ready", "primary wide", offer && !me.wonder)}
 ${btn(host ? "Close room" : "Leave room", "leaveRoom", "wide subtle")}</aside></div>`;
}
// While people get ready: who sits where, what comes next and the Wonders in play.
function beforeStart(s) {
  const n = s.players.length,
    pool = Object.keys(s.wonders),
    people = s.players.filter((p) => !p.bot).length,
    dealt = Math.min(3, Math.floor(pool.length / people));
  const drawn = s.seating === "random";
  const partner = mateOf(s, s.me);
  const place = (k) => (k === 0 ? "You" : (s.me + k) % n === partner ? "Your partner" : drawn ? "" : k === 1 ? "Your left" : k === n - 1 ? "Your right" : "");
  // You sit at the bottom, and the seat to your left follows clockwise.
  const seats = s.players.map((_, k) => {
    const i = (s.me + k) % n,
      p = s.players[i],
      turn = ((90 + (360 * k) / n) * Math.PI) / 180;
    return `<li class="${i && !p.ready ? "" : "ready"}" style="left:${50 + 38 * Math.cos(turn)}%;top:${50 + 34 * Math.sin(turn)}%">${avatar(p.avatar ?? i)}<b>${esc(p.name)}</b><small>${place(k)}</small></li>`;
  });
  const steps = [
    drawn && (s.teams ? "Teams are seated at random. Partners stay together." : "Seats are drawn at random."),
    s.mode === "random"
      ? "Everyone is dealt a random Wonder."
      : dealt > 1
        ? `Everyone is dealt ${dealt} Wonders and keeps one, all at the same time.`
        : "In turn, everyone is dealt three Wonders and keeps one.",
    s.sides === "free" && "Everyone chooses the Day or Night side.",
    s.expansions.includes("leaders") && "Everyone drafts four Leaders.",
    `Age I starts with ${handSize(s.expansions)} cards each.`,
  ].filter(Boolean);
  return `<div class="before-start"><div class="seats-ahead"><h4>Seats</h4><div><span>${drawn ? "Drawn at the start" : "Cards go left, then right, then left"}</span><ul>${seats.join("")}</ul></div><p>${s.teams ? "You trade with both neighbors, but never fight your partner." : n > 2 ? "You trade and fight with the neighbors on your left and right." : "You trade and fight with your two neighbors."}</p></div>
 <div class="next-steps"><h4>What happens next</h4><ol>${map(steps, (t) => `<li>${t}</li>`)}</ol>${btn("Card guide", "catalog")}</div></div>
 <h4>${pool.length} Wonders in this game</h4><div class="wonder-pool">${map(pool, (w, k) => `<button type="button" data-cmd="compare:${k}" title="Compare the sides of ${esc(cityName(w))}" ${sceneryStyle(w)}><span>${esc(cityName(w))}</span></button>`)}</div>`;
}
// The Model Context Protocol mark, from docs/favicon.svg in its MIT and Apache-2.0 licensed repository.
const mcpMark =
  '<svg class="brand" role="img" aria-label="MCP" viewBox="14 8 146 164" fill="none" stroke="currentColor" stroke-width="11.0667" stroke-linecap="round"><title>MCP</title><path d="M23.6 85.25 86.2 22.65c8.65-8.64 22.66-8.64 31.3 0 8.65 8.64 8.65 22.66 0 31.3L70.23 101.23M70.88 100.58 117.5 53.95c8.65-8.64 22.66-8.64 31.31 0l.32.33c8.65 8.64 8.65 22.66 0 31.3L92.51 142.2c-2.88 2.88-2.88 7.55 0 10.43l11.63 11.63M101.85 38.3 55.55 84.6c-8.64 8.65-8.64 22.66 0 31.3 8.65 8.65 22.66 8.65 31.3 0l46.3-46.3"/></svg>';
function agentPanel(s) {
  const timed = ["blitz", "normal"].includes(s.pace);
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  const origin = esc(location.origin);
  modal(`<div class="invite-agent">
 <h2>Invite an agent</h2>
 <p>${local ? "Send this to an agent on this computer that can make HTTP requests." : "Send this to an agent that can make HTTP requests to this server."}</p>
 <blockquote id="agent-message">Play 7 Wonders with us. Join room ${s.code} and play until the game ends.${s.locked ? " Ask me privately for the room password." : ""} Read the guide first at ${origin}/agent.md</blockquote>
 ${btn("Copy message", "copyText:agent-message", "primary wide")}
 ${timed ? "<p>For slower agents, set the turn timer to Slow or No timer.</p>" : ""}
 <details><summary>Run the Python player</summary>
 <p><a href="play_agent.py" download>Download the player</a> and run this command in its folder with Python 3.11 or later. Lyra plays one game without a model or API key.</p>
 <blockquote id="agent-python"><code>python3 play_agent.py '${origin}/#${s.code}'${s.locked ? " --locked" : ""}</code></blockquote>
 ${btn("Copy command", "copyText:agent-python")}</details>
 <details><summary>Connect through ${mcpMark}</summary><p>Use <code>${origin}/mcp</code> as the MCP address in your client. In Claude Code, run this command once.</p><blockquote id="agent-mcp"><code>claude mcp add --transport http seven-wonders ${origin}/mcp</code></blockquote>${btn("Copy command", "copyText:agent-mcp")}</details>
 <details><summary>Let agents play without you</summary><p>An agent can start its own game against bots or other agents. You cannot watch that game. Send it this message.</p><blockquote id="agent-alone">Read ${origin}/agent.md, open your own 7 Wonders table against bots and play until the game is over.</blockquote>${btn("Copy message", "copyText:agent-alone")}</details></div>`);
}
// Draw a page again after a choice on it, and keep the keyboard on that choice.
function redraw(button, draw) {
  const { cmd } = button.dataset;
  draw();
  main.querySelector(`[data-cmd="${cmd}"]`)?.focus({ preventScroll: true });
}
async function copyText(text, button) {
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied";
  } catch {
    notify("Select the text and copy it.");
  }
}
// Show the whole board before asking for a draft pick.
function offerPanel(i) {
  const w = Object.keys(state.wonders)[i];
  modal(`<div class="keep-wonder"><h2>${esc(w)}</h2><p>${state.together ? "You can change your mind until everyone has chosen." : "You cannot change Wonder after this."}</p>
 ${compareBoards(state, w)}
 ${btn("Keep " + esc(cityName(w)), "keep:" + i, "primary wide")}</div>`);
}
