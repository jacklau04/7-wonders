// The lobby: practice games, the list of games and joining one.
const tabs = { open: "Open", full: "Full", playing: "In progress" };
const practiceSetup = { capacity: 3, strategy: "greedy", all: false, rule: "" };
function startPractice() {
  Object.assign(practiceSetup, {
    capacity: +$("#practice-players").value,
    strategy: $("#practice-level").value,
    all: $("#practice-cards").value === "1",
    rule: $("#practice-rule").value,
  });
  const { all, rule, ...setup } = practiceSetup;
  return api("practice", { ...setup, variants: rule ? [rule] : [], expansions: all ? Object.keys(expand).slice(1) : [] });
}
function directory() {
  main.innerHTML =
    heading(
      "lobby",
      '<span id="counts"><span id="online"></span><span id="in-lobby"></span></span>',
      btn(icon("plus") + " Create game", "nav:create", "primary"),
    ) +
    `
 <section class="lobby-play" aria-label="Play now">
 <div class="practice"><div><h2>Play against bots</h2>
 <p>No timer, not ranked${hub.expert_bot ? ", with a coach" : ""}</p>
 <div class="practice-options">
 <select id="practice-players" aria-label="Players">${map([3, 4, 5, 6, 7], (n) => `<option value="${n}" ${n === practiceSetup.capacity ? "selected" : ""}>${n} players</option>`)}</select>
 <select id="practice-level" aria-label="Level of the bots">${map(Object.entries(botLevels).filter(([id]) => id !== "neural" || hub.expert_bot), ([id, label]) => `<option value="${id}" ${id === practiceSetup.strategy ? "selected" : ""}>${label} bots</option>`)}</select>
 <select id="practice-cards" aria-label="Expansions">${map(["Base game", "All expansions"], (label, all) => `<option value="${all}" ${all === +practiceSetup.all ? "selected" : ""}>${label}</option>`)}</select>
 <select id="practice-rule" aria-label="House rules"><option value="">Standard rules</option>${map(Object.entries(houseRules), ([k, [name]]) => `<option value="${k}" ${k === practiceSetup.rule ? "selected" : ""}>${name}</option>`)}</select>
 <button type="button" id="practice" class="primary"></button></div></div></div>
 <form id="quick"><label for="room-code">Join by code</label>
 <div><input id="room-code" required aria-label="Room code" name="code" placeholder="ABCDE" minlength="5" maxlength="5" autocomplete="off" autocapitalize="characters" spellcheck="false"><button>Join</button></div></form>
 </section>
 <div id="special-games"></div>
 <div class="filters"><div>${map(Object.entries(tabs), ([key, n]) => `<button type="button" data-cmd="filter:${key}" aria-pressed="${key === filter}" class="${key === filter ? "selected" : ""}">${n}</button>`)}</div>
 <div><label for="sort">Sort by</label><select id="sort">${map(["Newest", "Name", "Players"], (n) => `<option ${sort === n ? "selected" : ""}>${n}</option>`)}</select><button type="button" aria-label="Refresh" title="Refresh" data-cmd="refresh">${icon("refresh")}</button></div></div>
 <div id="rooms"></div>
 ${versionLink()}`;
  $("#quick").onsubmit = (e) => {
    e.preventDefault();
    api("inspect", {
      code: new FormData(e.target).get("code").trim().toUpperCase(),
    });
  };
  // Quick game and Siege do not work with every expansion.
  const fit = () => {
    const all = $("#practice-cards").value === "1", rule = $("#practice-rule");
    for (const o of rule.options) o.disabled = all && o.value in clash;
    if (rule.selectedOptions[0].disabled) rule.value = "";
  };
  $("#practice-cards").onchange = fit;
  fit();
  $("#sort").onchange = (e) => {
    sort = e.target.value;
    roomList();
  };
  roomList();
}
function showCounts() {
  $("#online").textContent = `${hub.online} online · ${hub.playing} playing`;
  $("#in-lobby").textContent = ` · ${hub.online - hub.playing} in lobby`;
}
function roomList() {
  showCounts();
  const special = specialGames();
  if ($("#special-games").lastListing !== special) {
    $("#special-games").innerHTML = special;
    $("#special-games").lastListing = special;
  }
  const practice = hub.rooms.find((r) => r.solo && !r.special && r.mine && r.status === "playing");
  const launch = $("#practice");
  launch.dataset.cmd = practice ? "open:" + practice.code : "practice";
  launch.textContent = practice ? "Resume practice" : "Play now";
  launch.parentElement.classList.toggle("resume", Boolean(practice));
  let rooms = hub.rooms.filter((r) => r.status === filter);
  if (sort === "Name") rooms.sort((a, b) => a.title.localeCompare(b.title));
  if (sort === "Players") rooms.sort((a, b) => b.count - a.count);
  const mine = hub.rooms.filter(
    (r) =>
      r.mine &&
      r !== practice &&
      r.status !== filter &&
      !["finished", "closed"].includes(r.status),
  );
  const listing =
    (rooms.length
      ? map(rooms, roomRow)
      : `<div class="empty">${filter === "open" ? "No open games. Create a game to invite friends." : "No " + tabs[filter].toLowerCase() + " games."}</div>`) +
    (mine.length ? `<h3>Your other games</h3>${mine.some((r) => r.pace === "days") ? notifyButton() : ""}` + map(mine, roomRow) : "");
  if ($("#rooms").lastListing !== listing) {
    $("#rooms").innerHTML = listing;
    $("#rooms").lastListing = listing;
  }
}
function roomRow(r) {
  const trashed = r.deleted_at != null;
  const closed = r.status === "closed";
  const label = r.mine
    ? r.status === "finished"
      ? "Results"
      : "Resume"
    : r.status === "open"
      ? "Join"
      : r.status === "playing"
        ? "Watch"
        : tabs[r.status];
  const open = closed || (r.status === "finished" && !r.mine)
    ? ""
    : btn(label, "open:" + r.code, r.status === "playing" && !r.mine ? "" : "primary", !r.mine && r.status === "full");
  const remove = r.manage
    ? btn("Delete", "deleteRoom:" + r.code, "admin-only")
    : "";
  const actions = trashed
    ? btn("Restore", "restoreRoom:" + r.code, "admin-only") +
      btn("Delete forever", "purgeRoom:" + r.code, "admin-only")
    : open + remove + (hub.admin && !closed && r.status !== "finished" ? btn("Close", "closeRoom:" + r.code, "admin-only") : "");
  return `<div class="roomline"><div><h3>${r.locked ? icon("lock") : ""}${esc(r.title)}${r.turn ? ' <span class="your-turn">Your turn</span>' : ""}</h3>${esc(r.host)} · ${r.code}
 <div>${trashed ? "Deleted " + new Date(r.deleted_at * 1000).toLocaleDateString() : closed ? "Closed room" : [modes[r.mode], r.pace === "off" ? "" : paces[r.pace], r.teams && "Teams", r.variants?.length && ruleNames(r.variants), ...r.expansions.filter((x) => x !== "base").map((x) => expand[x])].filter(Boolean).join(" · ")}</div></div>
 <b>${r.count} / ${r.capacity}</b><span class="room-actions">${actions}</span></div>`;
}
function manageGame(op, roomCode) {
  const list = op === "delete" ? hub.rooms : hub.deleted;
  const room = list?.find((r) => r.code === roomCode);
  if (!room?.manage) return notify("This game is no longer available.");
  const request = {
    code: room.code,
    created: room.created,
    version: room.manage.version,
  };
  if (op === "restore") return api(op, request);
  const permanent = op === "purge";
  const results = room.manage.results;
  const effect = permanent
    ? "The saved game, room chat, scores and game logs of every game in this room will be erased from this server. This cannot be undone."
    : "This removes the room for everyone, including all its games and leaderboard results. You can restore it from My games → Deleted games.";
  const warning =
    !permanent && room.status === "playing"
      ? "<p><b>This game is in progress. It will end for everyone.</b></p>"
      : "";
  modal(`<h2>${permanent ? "Delete forever?" : "Delete game?"}</h2>
    <p><b>${esc(room.title)}</b> · ${room.code} · ${room.count} ${room.count === 1 ? "player" : "players"}</p>
    ${warning}<p>${effect}</p>
    ${results ? `<p>${results} completed ${results === 1 ? "game" : "games"} in this room.</p>` : ""}
    <form id="manage-game">
      <label>Type DELETE to confirm<input name="confirm" autocomplete="off" autocapitalize="characters" spellcheck="false" required maxlength="6"></label>
      <div class="error" role="alert"></div>
      <div class="actions">${btn("Cancel", "cancelManage")}<button class="confirm-delete">${permanent ? "Delete forever" : "Delete game"}</button></div>
    </form>`);
  $("#manage-game").onsubmit = (event) => {
    event.preventDefault();
    request.confirm = event.target.elements.confirm.value.trim().toUpperCase();
    if (request.confirm !== "DELETE") return panelError("Type DELETE to confirm.");
    api(op, request);
  };
  $("#manage-game input").focus();
}
// People without a seat can follow a game. They see what everyone at the table sees.
let watchPassword = "";
function watchGame(room, password = "", seat = 0) {
  watchPassword = password;
  api("watch", { code: room, password, seat, version: null });
}
