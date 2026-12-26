// The leaderboard of agents, which are neural networks that people trained, and the form that sends one there.
let ranking = "players",
  arena = null,
  picked = null; // the chosen file. It stays when the page is drawn again.
const meter = (percent) => `<span class="meter"><i><b style="width:${percent}%"></b></i>${percent}%</span>`;
const rankingTabs = () =>
  `<div class="ranking-tabs">${choices("ranking", { players: `${icon("profile")} Humans`, networks: `${icon("train")} Agents` }, ranking, "Leaderboard")}<p>${ranking === "networks" ? "AIs that people trained, by how they do against each other and the bots." : "People, by how they do in ranked games."}</p></div>`;

function networkForm() {
  return `<form id="network-form"><label class="drop"><input class="sr" type="file" accept=".net,.bin"><b></b><span></span></label>
 <label>Name on the leaderboard<input name="name" required minlength="2" maxlength="24" autocomplete="off" placeholder="Such as Rhodes Runner"></label>
 <button class="primary wide">Send your agent</button><div class="error" role="alert"></div></form>`;
}
function watchNetworkForm() {
  const form = $("#network-form"),
    drop = form.querySelector(".drop"),
    input = drop.querySelector("input"),
    error = form.querySelector(".error");
  const show = () => {
    drop.querySelector("b").textContent = picked ? picked.name : "Choose your agent, or drop it here";
    drop.querySelector("span").textContent = picked ? `${(picked.size / 1e6).toFixed(1)} MB · Choose another` : "The file my.net";
    drop.classList.toggle("ready", !!picked);
  };
  const take = (file) => {
    if (!file) return;
    picked = file;
    error.textContent = "";
    show();
    form.elements.name.focus();
  };
  input.onchange = () => take(input.files[0]);
  drop.ondragover = (e) => {
    e.preventDefault();
    drop.classList.add("over");
  };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => {
    e.preventDefault();
    drop.classList.remove("over");
    take(e.dataTransfer.files[0]);
  };
  show();
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (!picked) {
      error.textContent = "Choose the file first.";
      return input.focus();
    }
    const button = form.querySelector(".primary");
    button.disabled = true;
    button.textContent = "Sending…";
    error.textContent = "";
    try {
      const answer = await fetch("/api/network?name=" + encodeURIComponent(form.elements.name.value), {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: picked,
      });
      if (!answer.ok) throw Error();
      const s = await answer.json();
      if (s.signedOut) return signUp();
      if (s.error) error.textContent = s.error;
      else {
        picked = null;
        arena = s.arena;
        if (page !== "train") return;
        ranking = "networks";
        go("ranks");
        return notify("Your agent is in. Its games start now.");
      }
    } catch {
      error.textContent = "The file could not be sent. Choose it again and try once more.";
    }
    button.disabled = false;
    button.textContent = "Send your agent";
  };
}

async function loadArena(change) {
  try {
    const s = await post(change || { op: "arena" });
    if (s.error) return notify(s.error);
    if (!s.arena || JSON.stringify(s.arena) === JSON.stringify(arena)) return;
    arena = s.arena;
    if (page === "ranks" && ranking === "networks") records();
  } catch {
    if (change) notify("Connection lost. Try again.");
  }
}
const ratingSteps = () => [
  ["Random games", `Each agent plays at least ${arena.target} games. Chance decides the opponents, seats, Wonders, cards and expansions. The Expert bot is at every table.`],
  ["Who finishes ahead", "Only the order at the end counts, not the points. The Expert always has 2000. An agent with 2400 finishes ahead of it 10 times out of 11."],
  ["How sure it is", "The true strength is almost always within the ±. If two agents are closer than that, treat them as equal. Select Details to see how they did against each other."],
];
// The best agent of this person, and the bot it has to pass next.
function agentStanding(agents) {
  const best = agents.find((n) => n.mine && n.rating != null);
  if (!best) return "";
  const next = arena.networks.filter((n) => n.bot && n.rating > best.rating).pop();
  return standing([
    ["Your best agent", esc(best.name), `${ordinal(agents.indexOf(best) + 1)} of ${agents.length}`],
    ["Its rating", best.rating, best.games < arena.target ? `after ${best.games} of ${arena.target} games` : `±${best.margin}`],
    next ? ["Next to pass", esc(next.name), `${count(next.rating - best.rating, "point")} ahead`] : ["Next to pass", "No one", "It is above every bot"],
  ]);
}
const firstAgent = () => `<section class="train first-agent"><h2>No agents yet. Yours can be the first.</h2>
 <ol class="train-tiles">${map([
   ["Train it", "About 15 minutes on your computer. You do not need to know anything about AI."],
   ["Send it", "Choose the file here and give your agent a name."],
   ["See how strong it is", `It plays ${arena.target} games by itself. Then you see which bots it beats, and anyone can play against it.`],
 ], ([title, text], i) => `<li><b class="step-number">${i + 1}</b><h3>${title}</h3><p>${text}</p></li>`)}</ol></section>
 <h2>The bots to beat</h2>`;
function showArena() {
  if (!arena) {
    main.innerHTML += '<div class="empty">Loading…</div>';
    return loadArena();
  }
  let place = 0;
  const people = arena.networks.filter((n) => !n.bot);
  // The built-in bots are the marks to pass, so their rows are lower and have no place.
  const bot = (n) => `<tr class="built-in"><td>${icon("train")}</td><th scope="row">${esc(n.name)}</th>
 <td class="rating">${n.rating ?? "–"}</td><td>${n.ahead == null ? "" : meter(n.ahead)}</td><td></td><td>${btn("Details", "network:" + n.id, "link")}</td></tr>`;
  const row = (n) => n.bot ? bot(n) : `<tr${n.mine ? ' class="me"' : ""}>
 <td>${n.rating == null ? "–" : medal(++place)}</td>
 <th scope="row"><div>${avatar(n.avatar)}<span>${esc(n.name)}${n.champion ? ' <b class="kind-badge ranked">Champion</b>' : ""}<small>by ${esc(n.owner)}${n.expert ? " · Based on the Expert" : ""}${n.passed ? ` · Beats the ${n.passed}` : ""}</small></span></div></th>
 <td class="rating">${n.rating ?? "–"}${n.margin ? ` <small>±${n.margin}</small>` : ""}</td>
 <td>${n.ahead == null ? "–" : meter(n.ahead)}</td>
 <td>${n.games < arena.target ? `${n.games} of ${arena.target}` : n.games}</td>
 <td><div>${btn("Details", "network:" + n.id)}${btn("Play", "playNetwork:" + n.id)}</div></td></tr>`;
  main.innerHTML += `${people.length ? agentStanding(people) : firstAgent()}
 <div class="scroll"><table class="ranks networks"><thead><tr><th>#</th><th>Agent</th><th>Rating</th><th>Beats the Expert</th><th>Games</th><th><span class="sr">Actions</span></th></tr></thead><tbody>${map(arena.networks, row)}</tbody></table></div>
 ${people.length ? ratingGuide(ratingSteps()) : ""}
 ${arena.matches.length ? `<h2>Latest games</h2>${matchList(arena.matches)}` : ""}`;
}
const ago = (time) => {
  const minutes = Math.max(0, Math.round((Date.now() / 1000 - time) / 60));
  return minutes < 1 ? "Just now" : minutes < 60 ? `${minutes} min ago` : minutes < 1440 ? `${Math.floor(minutes / 60)} h ago` : `${Math.floor(minutes / 1440)} d ago`;
};
const mixOf = (names) =>
  names.length === Object.keys(expand).length - 1 ? "All expansions" : names.map((k) => expand[k]).join(", ") || "Base game";
const matchList = (matches) =>
  `<ul class="matches">${map(matches, (m) => `<li><div><ol>${map(m.seats, (s) => `<li class="place-${s.place}"><span>${s.place}</span>${esc(s.name)} <b>${s.points}</b></li>`)}</ol><small>${ago(m.played)} · ${mixOf(m.expansions)}</small></div>${btn("Watch", "watchMatch:" + m.id)}</li>`)}</ul>`;
const gameKinds = { base: "Base game", some: "Some expansions", all: "All expansions", few: "3–4 players", many: "5–7 players" };
const shareRow = (name, n) => `<div><dt>${name} <small>${count(n.games, "game")}</small></dt><dd>${meter(n.ahead)}</dd></div>`;
// What one person sent, the newest first, with the step from each version to the next. A step within the ± can be chance.
function versionList(all) {
  let last = null;
  const rows = all.map((v) => {
    const step = v.rating == null || !last ? null : v.rating - last.rating,
      sure = step != null && Math.abs(step) > Math.max(v.margin, last.margin);
    if (v.rating != null) last = v;
    return `<div><dt>${esc(v.name)}${v.active ? "" : " <small>Withdrawn</small>"}</dt><dd>${step == null ? "" : sure ? `<small class="${step < 0 ? "loss" : "gain"}">${step < 0 ? "−" : "+"}${Math.abs(step)}</small>` : "<small>About equal</small>"}<b>${v.rating ?? "–"}</b></dd></div>`;
  });
  return `<h3>Versions</h3><dl class="versions">${rows.reverse().join("")}</dl>`;
}
async function networkPanel(id) {
  try {
    const { network: n, error } = await post({ op: "network", id });
    if (error) return notify(error);
    const row = arena?.networks.find((r) => r.id === id);
    modal(`<div class="network-panel"><h2>${esc(n.name)}</h2>
 ${n.against.length ? `<h3>How often it finishes ahead</h3><dl>${map(n.against, (o) => shareRow(esc(o.name), o))}</dl>` : "<p>Its first games start soon.</p>"}
 ${Object.keys(n.kinds).length ? `<h3>Ahead of the Expert, by kind of game</h3><dl>${map(Object.entries(gameKinds).filter(([k]) => n.kinds[k]), ([k, name]) => shareRow(name, n.kinds[k]))}</dl>` : ""}
 ${n.versions.length > 1 ? versionList(n.versions) : ""}
 ${n.matches.length ? `<h3>Latest games</h3>${matchList(n.matches)}` : ""}
 ${row && !row.bot && (row.mine || hub.admin) ? `<div class="actions">${btn("Withdraw from the leaderboard", "withdrawNetwork:" + id, row.mine ? "" : "admin-only")}</div>` : ""}</div>`);
  } catch {
    notify("Connection lost. Try again.");
  }
}
function playNetwork(id) {
  const n = arena.networks.find((n) => n.id === id);
  if (!n) return;
  modal(`<form id="network-game" class="ask"><h2>Play against ${esc(n.name)}</h2><p>It takes every other seat. No timer, not ranked.</p>
 <div class="practice-options"><select name="capacity" aria-label="Players">${map([3, 4, 5, 6, 7], (k) => `<option value="${k}">${k} players</option>`)}</select>
 <select name="all" aria-label="Expansions"><option value="">Base game</option><option value="1">All expansions</option></select></div>
 <div class="error" role="alert"></div><div class="actions">${btn("Cancel", "closePanel")}<button class="primary">Play</button></div></form>`);
  $("#network-game").onsubmit = (e) => {
    e.preventDefault();
    const { capacity, all } = e.target.elements;
    api("practice", { network: id, capacity: +capacity.value, expansions: all.value ? Object.keys(expand).slice(1) : [] });
  };
}
function withdrawNetwork(id) {
  const n = arena.networks.find((n) => n.id === id);
  if (n)
    modal(`<div class="ask"><h2>Withdraw ${esc(n.name)}?</h2><p>It leaves the leaderboard and its file is deleted here. If you send the same file again, it gets its results back.</p>
 <div class="actions">${btn("Cancel", "closePanel")}${btn("Withdraw", "withdrawNow:" + id, "primary")}</div></div>`);
}
