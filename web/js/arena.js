// The leaderboard of neural networks, and the form that sends one there.
let ranking = "players",
  arena = null,
  picked = null; // the chosen file. It stays when the page is drawn again.
const meter = (percent) => `<span class="meter"><i><b style="width:${percent}%"></b></i>${percent}%</span>`;
const rankingTabs = () =>
  `<div class="ranking-tabs">${choices("ranking", { players: "Players", networks: "Neural networks" }, ranking, "Leaderboard")}</div>`;

function networkForm() {
  return `<form id="network-form"><label class="drop"><input class="sr" type="file" accept=".net,.bin"><b></b><span></span></label>
 <label>Name on the leaderboard<input name="name" required minlength="2" maxlength="24" autocomplete="off" placeholder="Such as Rhodes Runner"></label>
 <button class="primary wide">Send your network</button><div class="error" role="alert"></div></form>`;
}
function watchNetworkForm() {
  const form = $("#network-form"),
    drop = form.querySelector(".drop"),
    input = drop.querySelector("input"),
    error = form.querySelector(".error");
  const show = () => {
    drop.querySelector("b").textContent = picked ? picked.name : "Choose your network, or drop it here";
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
        return notify("Your network is in. Its games start now.");
      }
    } catch {
      error.textContent = "The file could not be sent. Choose it again and try once more.";
    }
    button.disabled = false;
    button.textContent = "Send your network";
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
function showArena() {
  if (!arena) {
    main.innerHTML += '<div class="empty">Loading…</div>';
    return loadArena();
  }
  let place = 0;
  const people = arena.networks.filter((n) => !n.bot);
  const row = (n) => `<tr class="${n.mine ? "me" : n.bot ? "built-in" : ""}">
 <td>${n.bot || n.rating == null ? "–" : ++place}</td>
 <th scope="row"><div>${n.bot ? `<i class="portrait bot">${icon("train")}</i>` : avatar(n.avatar)}<span>${btn(esc(n.name), "network:" + n.id, "link")}<small>${n.bot ? "Built in" : esc(n.owner)}</small></span></div></th>
 <td class="rating">${n.rating ?? "–"}</td>
 <td>${n.ahead == null ? "–" : meter(n.ahead)}</td>
 <td>${n.bot ? "–" : n.games < arena.target ? `${n.games} of ${arena.target}` : n.games}</td>
 <td>${n.bot ? "" : `<div>${btn("Play", "playNetwork:" + n.id)}${n.mine || hub.admin ? btn("Withdraw", "withdrawNetwork:" + n.id, n.mine ? "" : "admin-only") : ""}</div>`}</td></tr>`;
  main.innerHTML += `${people.length ? "" : '<div class="empty">No one has sent a network yet. Yours can be the first.</div>'}
 <div class="scroll"><table class="ranks networks"><thead><tr><th>#</th><th>Network</th><th>Rating</th><th>Ahead of the Expert</th><th>Games</th><th><span class="sr">Actions</span></th></tr></thead><tbody>${map(arena.networks, row)}</tbody></table></div>
 <p class="ranks-note">Each network plays at least ${arena.target} games, against the others and the built-in bots, with every mix of expansions. Until then its rating can still move a lot. The Expert always has 2000. You can have ${arena.each} networks here.</p>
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
async function networkPanel(id) {
  try {
    const { network: n, error } = await post({ op: "network", id });
    if (error) return notify(error);
    modal(`<div class="network-panel"><h2>${esc(n.name)}</h2>
 ${n.against.length ? `<h3>How often it finishes ahead</h3><dl>${map(n.against, (o) => `<div><dt>${esc(o.name)} <small>${o.games} ${o.games === 1 ? "game" : "games"}</small></dt><dd>${meter(o.ahead)}</dd></div>`)}</dl>` : "<p>Its first games start soon.</p>"}
 ${n.matches.length ? `<h3>Latest games</h3>${matchList(n.matches)}` : ""}</div>`);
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
