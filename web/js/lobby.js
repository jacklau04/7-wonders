// The lobby: practice games, the list of games and joining one.
const tabs = { open: "Open", full: "Full", playing: "In progress" };
const practiceSetup = { capacity: 3, strategy: "greedy", step: 0, rule: "" };
function startPractice() {
  Object.assign(practiceSetup, {
    capacity: +$("#practice-players").value,
    strategy: $("#practice-level").value,
    step: +$("#practice-cards").value,
    rule: $("#practice-rule").value,
  });
  const { step, rule, ...setup } = practiceSetup;
  return api("practice", { ...setup, variants: rule ? [rule] : [], expansions: steps[step][1] });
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
 <p>${hub.records.length ? `No timer, no rating${hub.expert_bot ? ", with a coach" : ""}` : "New here? Start with the base game."}</p>
 <div class="practice-options">
 <select id="practice-players" aria-label="Players">${map([3, 4, 5, 6, 7], (n) => `<option value="${n}" ${n === practiceSetup.capacity ? "selected" : ""}>${n} players</option>`)}</select>
 <select id="practice-level" aria-label="Level of the bots">${map(Object.entries(botLevels).filter(([id]) => id !== "neural" || hub.expert_bot), ([id, label]) => `<option value="${id}" ${id === practiceSetup.strategy ? "selected" : ""}>${label} bots</option>`)}</select>
 <select id="practice-cards" aria-label="Expansions">${map(steps, ([name], i) => `<option value="${i}" ${i === practiceSetup.step ? "selected" : ""}>${name}</option>`)}</select>
 <select id="practice-rule" aria-label="House rules"><option value="">Standard rules</option>${map(Object.entries(houseRules), ([k, [name]]) => `<option value="${k}" ${k === practiceSetup.rule ? "selected" : ""}>${name}</option>`)}</select>
 <button type="button" id="practice" class="primary"></button></div></div></div>
 <form id="quick"><label for="room-code">Join by code</label>
 <div><input id="room-code" required aria-label="Room code" name="code" placeholder="ABCDE" minlength="5" maxlength="5" autocomplete="off" autocapitalize="characters" spellcheck="false"><button>Join</button></div></form>
 </section>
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
    const [, expansions] = steps[$("#practice-cards").value], rule = $("#practice-rule");
    for (const o of rule.options) o.disabled = !!clash[o.value]?.some((x) => expansions.includes(x));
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
  const practice = hub.rooms.find((r) => r.solo && r.mine && r.status === "playing");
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
// Who is in a room of yours, and where its game stands.
function roomPeople(r) {
  const names = [...(r.mine ? ["You"] : []), ...r.people.map(esc), ...(r.bots ? [count(r.bots, "bot")] : [])];
  return names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0] || esc(r.host);
}
function roomState(r) {
  // The server gives this time to five minutes.
  const recent = Date.now() / 1000 - r.active < 900, when = recent ? "a few minutes ago" : ago(r.active);
  if (r.status === "closed") return { admin: "Closed by an admin", empty: "Closed because everyone left" }[r.closed] || "Closed by the host";
  if (r.status === "finished") return `Game ${r.round} finished ${when}`;
  if (r.status === "playing") return `Game ${r.round} · ${recent ? "Playing now" : `Paused, last move ${when}`}`;
  return `Waiting to start · ${r.count} of ${r.capacity} seats taken`;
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
  const actions = trashed
    ? btn("Restore", "restoreRoom:" + r.code, "admin-only") +
      btn("Delete forever", "purgeRoom:" + r.code, "admin-only")
    : open + (r.manage ? `<button type="button" class="room-more" data-cmd="roomMenu:${r.code}" aria-label="More for ${esc(r.title)}" title="${closed ? "Reopen or delete" : "End or delete"} this room">⋯</button>` : "");
  const rules = [modes[r.mode], r.pace === "off" ? "" : paces[r.pace], r.teams && "Teams", r.variants?.length && ruleNames(r.variants), ...(r.expansions.length > 1 ? r.expansions.filter((x) => x !== "base").map((x) => expand[x]) : ["Base game"])].filter(Boolean).join(" · ");
  const known = r.people && !trashed;
  return `<div class="roomline"><div><h3>${r.locked ? icon("lock") : ""}${esc(r.title)} ${r.solo ? '<span class="kind-badge">Practice</span>' : rankedBadge(r.ranked)}${r.turn ? ' <span class="your-turn">Your turn</span>' : ""}</h3>${known ? roomPeople(r) : esc(r.host)} · ${r.code}
 ${known ? `<div class="room-state ${r.status}">${roomState(r)}</div>` : ""}<div>${trashed ? "Deleted " + new Date(r.deleted_at * 1000).toLocaleDateString() : rules}</div></div>
 ${known ? "" : `<b>${r.count} / ${r.capacity}</b>`}<span class="room-actions">${actions}</span></div>`;
}
// Both of these end something for everyone, so they are not next to Resume, and each says what it does.
function roomMenu(code) {
  const r = hub.rooms.find((r) => r.code === code);
  if (!r?.manage) return notify("This room is no longer available.");
  const over = ["finished", "closed"].includes(r.status), games = r.manage.results;
  const choice = (cmd, title, text) => `<button type="button" class="wide admin-only" data-cmd="${cmd}:${code}"><b>${title}</b><span>${text}</span></button>`;
  modal(`<div class="room-menu"><h2>${esc(r.title)}</h2><p>${r.people ? roomPeople(r) : esc(r.host)} · ${code}</p>
 ${over ? "" : choice("closeRoom", r.status === "playing" ? "End this game" : "Close this room", `${r.status === "playing" ? "It ends without a result. " : ""}You can reopen it later under Closed rooms.${games ? ` Its ${count(games, "finished game")} ${games === 1 ? "stays" : "stay"} and still count${games === 1 ? "s" : ""}.` : ""}`)}
 ${r.manage.reopen ? choice("reopenRoom", "Reopen this room", "It goes on where it stopped.") : ""}
 ${choice("deleteRoom", "Delete this room", `${games ? `Its ${count(games, "finished game")} no longer count${games === 1 ? "s" : ""} for the ratings. ` : ""}You can restore it later under Deleted rooms.`)}
 ${btn("Cancel", "closePanel", "wide")}</div>`);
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
    : "This removes the room for everyone, including all its games and leaderboard results. You can restore it from My games → Deleted rooms.";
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
