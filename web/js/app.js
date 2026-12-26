// Starts the page: the menu, the connection to the server and what each button does.
const titles = {
  profile: "Profile",
  lobby: "Lobby",
  create: "Create game",
  ranks: "Leaderboard",
  history: "My games",
  library: "Rulebooks",
  rules: "How to play",
  train: "Train an AI",
  sound: "Sound",
  credits: "Credits",
  logout: "Log out",
};
const heading = (k, subtitle, action = "") =>
  `<div class="topline"><div><h1>${icon(k)}${titles[k]}</h1>${subtitle && `<div>${subtitle}</div>`}</div>${action}</div>`;
const panelError = (message) => {
  const box = dialog.open
    ? dialog.querySelector(".error")
    : main.querySelector(".error");
  if (box) box.textContent = message;
  else {
    dialog.close();
    notify(message);
  }
};
// Every page has its own address, so it can be opened, shared and reached with Back. The server knows them too: PAGES in server.py.
const pagePaths = { lobby: "/", create: "/create", ranks: "/leaderboard", history: "/games", library: "/rulebooks", rules: "/how-to-play", train: "/train-an-ai", credits: "/credits", profile: "/profile" };
const boardPaths = { players: "", networks: "/agents", scores: "/scores" }, countingPaths = { every: "", base: "/ranked-base", all: "/ranked-all" };
const roomPath = (code) => "/room/" + code;
const address = () => (state ? roomPath(state.code) : (pagePaths[page] || "/") + (page === "ranks" ? boardPaths[ranking] + (ranking === "scores" ? "" : countingPaths[counting]) : ""));
function visit(path, how = "push") {
  if (path !== location.pathname + location.hash) history[how + "State"](null, "", path);
}
// Show the page of an address. Links from before version 1.41 were /#CODE and /#rules-edifice.
function openAddress(path) {
  const [, first, second] = path.replace("/#rules-", "/how-to-play/").replace("/#", "/room/").split("/");
  if (first === "room" && second) {
    const room = second.toUpperCase();
    if (state?.code === room) return;
    go("lobby", null);
    return () => api("inspect", { code: room });
  }
  const key = Object.keys(pagePaths).find((k) => pagePaths[k] === "/" + first) || "lobby";
  if (key === "ranks") {
    const named = (list, first) => Object.keys(list).find((k) => list[k] && path.includes(list[k])) || first;
    [ranking, counting] = [named(boardPaths, "players"), named(countingPaths, "every")];
  }
  go(key, "replace");
  if (key === "rules" && second) {
    visit(pagePaths.rules + "/" + second, "replace");
    $("#rules-" + CSS.escape(second))?.scrollIntoView();
  }
}
addEventListener("popstate", () => {
  if (!hub) return;
  // An answer that is still on its way belongs to the page before.
  serial++;
  held?.abort();
  busy = polling = false;
  delete root.dataset.busy;
  const then = openAddress(location.pathname + location.hash);
  (then || refresh)();
});
// The game you are in or left open. The menu offers it instead of a new one.
let lastGame = "";
function unfinishedGame() {
  if (state && !state.watching) return state.phase === "finished" ? "" : state.code;
  const open = hub.rooms?.find((r) => r.mine && !["finished", "closed"].includes(r.status) && r.deleted_at == null);
  return lastGame || open?.code || "";
}
// The tab bar of a phone has these, Chat and More. The other pages are under More.
const phoneMenu = ["lobby", "create", "ranks"];
// Pages are links, so that they also open in a new tab.
const pageLink = (k, content, attributes = "", cmd = "nav:" + k, to = pagePaths[k]) =>
  to ? `<a href="${to}" data-cmd="${cmd}" ${attributes}>${content}</a>` : `<button type="button" data-cmd="${cmd}" ${attributes}>${content}</button>`;
function morePages() {
  // During a game the bar is hidden, so then every page is here.
  const table = page === "playing";
  const pages = Object.entries(titles).filter(([k]) => (table ? k !== "create" : !phoneMenu.includes(k)));
  modal(`<h2>${table ? "Menu" : "More"}</h2><div class="more-list">${map(pages, ([k, n]) => pageLink(k, `${k === "profile" ? avatar(hub.avatar) : icon(k)}<span>${n}</span>`, k === page ? 'aria-current="page"' : ""))}</div>${table && state.phase === "playing" && !state.watching ? btn(state.solo ? "End this practice game" : "Leave this game", "leaveRoom", "wide") : ""}`);
}
function navigation() {
  const game = unfinishedGame();
  $("#rail").innerHTML = map(Object.entries(titles), ([k, n]) => {
    const resume = k === "create" && game;
    if (resume) n = "Resume";
    const active = resume ? state?.code === game : k === page;
    return pageLink(
      k,
      `${k === "profile" ? avatar(hub.avatar) : icon(resume ? "resume" : k)}<span>${n.replace(" game", "<i> game</i>")}</span>`,
      `aria-label="${resume ? "Resume game" : n}" class="${active ? "active" : ""}${phoneMenu.includes(k) ? "" : " extra"}"${active ? ' aria-current="page"' : ""}`,
      ...(resume ? ["open:" + game, roomPath(game)] : []),
    );
  }) + `<button type="button" class="phone-chat" data-cmd="roomChat">${icon("chat")}<span>Chat</span></button><button type="button" class="more-pages${phoneMenu.includes(page) || !titles[page] ? "" : " active"}" data-cmd="morePages" aria-haspopup="dialog" aria-label="More pages">${icon("more")}<span>More</span></button>`;
  $("#talk").hidden = false;
  $("#talk").innerHTML = icon("chat");
}
function screen(key) {
  hidePeek();
  dialog.close();
  $("#chat").hidden = true;
  if (!["playing", "finished"].includes(key)) $("#game-log").hidden = true;
  page = key;
  document.title = (key !== "lobby" && titles[key] ? titles[key] + " · " : "") + "7 Wonders";
  document.body.className = key;
  window.scrollTo(0, 0);
  if (hub) navigation();
}
function go(key, how = "push") {
  lastGame = state ? unfinishedGame() : lastGame;
  state = null;
  held?.abort();
  polling = false;
  code = "";
  root.removeAttribute("data-unread");
  screen(key);
  if (how) visit(address(), how);
  if (key === "create") createGame();
  else if (key === "lobby") directory();
  else if (key === "history" || key === "ranks" || key === "profile") records();
  else if (key === "train") showTraining();
  else if (key === "credits") {
    main.innerHTML = heading(key, "") + creditsPage();
    creditsPictures();
  }
  else library();
}
const clientProtocol = 2;
const offlineMessage = "Connection lost. Reconnecting…";
async function post(data, signal) {
  const r = await fetch("/api", {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ...data, clientProtocol,
      as: hub?.name,
      build: root.dataset.build,
    }),
  });
  if (!r.ok) throw Error("Server unavailable");
  return r.json();
}
// Seconds the server holds a refresh until something changes at the table.
const holdFor = 20;
let serial = 0,
  polling = false,
  held;
async function api(op, props = {}, background = false) {
  if (busy || (background && polling)) return;
  // Explicit input always wins over an in-flight background refresh.
  const request = ++serial;
  held?.abort();
  held = background ? new AbortController() : null;
  if (background) polling = true;
  else {
    busy = true;
    polling = false;
    root.dataset.busy = "";
  }
  let after, responseReceived = false;
  try {
    const target = props.code ?? code;
    const s = await post({
      op,
      code: target,
      directoryVersion: op === "directory" && background ? hub?.directoryVersion : undefined,
      version: state?.version,
      step: state?.step,
      round: state?.round,
      playing: atTable(),
      legacy: target
        ? sessionStorage[target] || localStorage[target]
        : undefined,
      ...props,
    }, held?.signal);
    if (request !== serial) return;
    responseReceived = true;
    if (s.refresh) {
      panelError(s.error);
      return;
    }
    if (fail) {
      fail = false;
      for (const box of document.querySelectorAll(".error"))
        if (box.textContent === offlineMessage) box.textContent = "";
      notify("Reconnected");
    }
    if (s.accountChanged) return location.reload();
    if (s.signedOut) {
      if (op === "logout") {
        code = "";
        visit("/", "replace");
      }
      signUp();
      return;
    }
    if (s.error) {
      if (op === "sync" || (op === "watch" && state)) {
        go("lobby", "replace");
        after = refresh;
      } else if (op === "inspect") visit(address(), "replace");
      panelError(s.error);
      return;
    }
    if (s.unchanged) {
      if (op === "directory") {
        hub.online = s.online;
        hub.playing = s.playing;
        if (page === "lobby") showCounts();
      }
      return;
    }
    if (s.left || (!s.watching && s.players?.[s.me].away === "left")) {
      state = null;
      go("lobby", "replace"); // Back would otherwise join again
      after = refresh;
      return;
    }
    if (s.rooms) {
      if (["delete", "restore", "purge"].includes(op)) {
        dialog.close();
        $("#game-log").hidden = true;
        notify(
          {
            delete: "Game moved to Deleted games",
            restore: "Game restored",
            purge: "Game permanently deleted",
          }[op],
        );
      }
      if (["profile", "password", "ranks"].includes(op)) {
        hub = s;
        dialog.close();
        navigation();
        records();
        if (op === "password") notify("Password changed.");
        if (op === "profile") notify("Profile saved.");
        if (op === "ranks")
          notify(hub.ranks_since ? "Leaderboard reset." : "All games count again.");
        return;
      }
      if (page === "boot" || page === "auth") {
        hub = s;
        after = openAddress(location.pathname + location.hash);
      } else {
        if (hub.name !== s.name) {
          hub = s;
          go("lobby");
        }
        const changed =
          JSON.stringify([s.rooms, s.records, s.leaders, s.ranked_leaders, s.deleted]) !==
          JSON.stringify([hub.rooms, hub.records, hub.leaders, hub.ranked_leaders, hub.deleted]);
        const before = unfinishedGame();
        hub = s;
        turnNews(s.rooms);
        lastGame = "";
        if (unfinishedGame() !== before) navigation();
        if (page === "lobby") roomList();
        else if (changed && ["history", "profile", "ranks"].includes(page))
          records();
      }
      return;
    }
    if (s.review) {
      archivedLog = s.review;
      archivedLog.about = props.about;
      if (props.replay) return openReplay(archivedLog, props.about);
      $("#chat").hidden = true;
      $("#game-log").hidden = false;
      renderLog(archivedLog, "all");
      return;
    }
    if (s.room) {
      after = () => invitation(s.room);
      return;
    }
    if (
      state?.step !== s.step ||
      state?.phase !== s.phase ||
      (state?.drafting == null) !== (s.drafting == null) ||
      // Another player's pick must not close the Wonder you are reading about.
      (s.drafting && !s.offer.includes(state?.offer[0])) ||
      !["sync", "watch"].includes(op)
    )
      dialog.close();
    const previous = state;
    if (!s.can_freeze || previous?.step !== s.step) freezing = false;
    if (s.pick >= s.actions?.length) {
      s.pick -= s.actions.length;
      freezing = true;
    }
    state = s;
    if (previous?.phase !== s.phase)
      screen(["lobby", "setup"].includes(s.phase) ? "table" : s.phase);
    else if (op === "pick" && previous.step !== s.step) window.scrollTo(0, 0);
    code = s.code;
    visit(roomPath(code));
    if (s.phase === "lobby" && previous?.drafting != null && s.drafting == null)
      notify("Someone left, so the draft will start over.");
    if (atTable() && previous?.code === s.code && previous.round === s.round)
      announceAbsence(s, previous);
    offset = s.now * 1000 - Date.now();
    const peeking = peekTarget !== null;
    hidePeek();
    // Drawing the table again must not send keyboard players back to the top of the page.
    const focused = main.contains(document.activeElement) && document.activeElement.dataset.cmd;
    main.innerHTML =
      s.phase === "lobby"
        ? lobby(s)
        : s.phase === "setup"
          ? sideSetup(s)
          : game(s, previous);
    if (focused) main.querySelector(`[data-cmd="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
    const myTurn =
      s.phase === "lobby"
        ? !!s.drafting?.includes(s.me)
        : s.phase === "setup"
          ? !s.players[s.me].side
          : s.actions.length > 0 && s.pick == null;
    if (myTurn && s.pace === "days" && previous?.code === s.code && previous.step !== s.step) tellTurn(s.title);
    document.title = (myTurn ? "● Your turn · " : "") + "7 Wonders";
    if (op === "ping") notify("Pinged " + s.players[props.seat].name);
    showPing(s);
    if (playing) updateMusic();
    if (s.cities) {
      if (!$("#game-log").hidden) renderLog(s);
      fitHand();
      effects(s, previous);
      ageRecap(s, previous);
      keepPeek(peeking);
      document.fonts.ready.then(fitHand);
    }
    if (s.deadline) {
      main
        .querySelector("h2")
        .insertAdjacentHTML("beforeend", ' <span id="clock"></span>');
      tick();
    }
  } catch (err) {
    if (request !== serial || err.name === "AbortError") return;
    console.error(err);
    if (responseReceived) {
      // The server may have committed a move. Never retry a write on a
      // display failure. Reloading the room only reads the saved table.
      if (op === "create" && state?.code) {
        const form = $("#game-form");
        if (form)
          form.onsubmit = (e) => {
            e.preventDefault();
            location.reload();
          };
      }
      panelError(
        op === "create" && state?.code
          ? "Room " + state.code + " was created. Refresh to open it."
          : "The page could not display the latest update. Refresh this tab.",
      );
    } else {
      fail = true;
      (background ? notify : panelError)(offlineMessage);
    }
  } finally {
    // A newer request may have replaced this one and still be running.
    if (background && request === serial) polling = false;
    if (!background && request === serial) {
      busy = false;
      delete root.dataset.busy;
    }
    if (after) after();
    else if (request === serial && !fail) setTimeout(watch, 100);
  }
}
// Someone is waiting for you. Say so once, also when this tab is in the background.
let lastPing = 0;
function showPing(s) {
  if (!s.ping || s.ping.time <= lastPing) return;
  lastPing = s.ping.time;
  notify(s.ping.by + " is waiting for you");
  playEffect("bell");
  navigator.vibrate?.(200);
  if (!document.hidden) return;
  const title = document.title;
  const blink = setInterval(() => {
    const plain = !document.hidden || state?.ping?.time !== lastPing;
    document.title = plain || document.title !== title ? title : `🔔 ${s.ping.by} is waiting`;
    if (plain) clearInterval(blink);
  }, 1000);
}
// Say when a bot starts or stops covering for someone.
function announceAbsence(s, previous) {
  if (s.back) notify("Welcome back. A bot covered for you while you were away.");
  s.players.forEach((p, i) => {
    const was = previous.players[i]?.away;
    if (i === s.me || !was === !p.away) return;
    notify(
      p.away
        ? `${p.name} ${p.away === "left" ? "left" : "is offline"}. A bot is playing for them.`
        : `${p.name} is back.`,
    );
  });
}
// Runs in the background, because clicks are ignored during a foreground request.
function refresh() {
  polling = false;
  return api("directory", {}, true);
}
const timeLeft = (s) => (s < 120 ? s + "s" : s < 7200 ? Math.round(s / 60) + " min" : Math.round(s / 3600) + " h");
function tick() {
  if ($("#clock"))
    $("#clock").textContent = timeLeft(Math.max(0, Math.ceil((state.deadline * 1000 - Date.now() - offset) / 1000)));
}
setInterval(tick, 500);
document.addEventListener("click", async (e) => {
  let el = e.target.closest("[data-cmd]");
  if (!el) return;
  if (el.href) {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
  }
  if (busy) return;
  let [cmd, arg] = el.dataset.cmd.split(":"),
    s = el.closest("#replay") ? replayTable() : state,
    me = s?.players[s.me];
  switch (cmd) {
    case "releases":
      return showReleases();
    case "loginTab":
      return signUp();
    case "signupTab":
      return signUp(true);
    case "nav":
      if (arg === "logout") return api("logout");
      if (arg === "sound") return soundPanel();
      go(arg);
      return refresh();
    case "refresh":
      return refresh();
    case "filter":
      filter = arg;
      for (const tab of document.querySelectorAll('[data-cmd^="filter:"]')) {
        tab.classList.toggle("selected", tab === el);
        tab.setAttribute("aria-pressed", tab === el);
      }
      roomList();
      return refresh();
    case "deleteRoom":
      return manageGame("delete", arg);
    case "restoreRoom":
      return manageGame("restore", arg);
    case "purgeRoom":
      return manageGame("purge", arg);
    case "cancelManage":
      return dialog.close();
    case "open":
      return api("inspect", { code: arg });
    case "chatWith":
      return openChat(arg ? teamCode(state) : state.code);
    case "closeChat":
      chat.hidden = true;
      return;
    case "watchSeat":
      return watchGame(state.code, watchPassword, Number(arg));
    case "leaveRoom":
      if (s.solo && s.phase !== "finished")
        return modal(
          `<div class="ask"><h2>End this practice game?</h2><p>You cannot come back to it.</p><div class="actions">${btn("Keep playing", "closePanel")}${btn("End game", "leave", "primary")}</div></div>`,
        );
      if (atTable())
        return modal(
          "<h2>Leave this game?</h2><p>A bot plays for you from here. To take your seat back, open the game again from the lobby.</p>" +
            btn("Leave game", "leave", "primary"),
        );
      if (s.me === 0)
        return modal(
          "<h2>Close this room?</h2><p>The game will end for everyone.</p>" +
            btn("Close room", "leave", "primary"),
        );
      if (s.drafting != null)
        return modal(
          "<h2>Leave this draft?</h2><p>The other players will have to draft again.</p>" +
            btn("Leave room", "leave", "primary"),
        );
      return api("leave");
    case "copy":
      if (["localhost", "127.0.0.1"].includes(location.hostname))
        return modal(
          "<h3>Play on your home network</h3><p>This address only works on this computer. For Docker, set GAME_BIND to your computer’s Wi-Fi IPv4 address in .env and run docker compose up -d again. For the Mac launcher, use Host on Wi-Fi.command. Everyone should open the same Wi-Fi address and port, then join with the room code.</p>",
        );
      try {
        await navigator.clipboard.writeText(location.href);
        notify("Room link copied");
      } catch {
        modal(
          "<h3>Share this link</h3><p>" +
            esc(location.href) +
            "</p>",
        );
      }
      return;
    case "keep":
      return api("seat", { wonder: Object.keys(s.wonders)[arg] });
    case "settings":
      return changeSettings(s);
    case "closePanel":
      return dialog.close();
    case "trainWay":
      trainWay = arg;
      return redraw(el, showTraining);
    case "trainSystem":
      trainSystem = arg;
      return redraw(el, showTraining);
    case "ranking":
      ranking = arg;
      if (page !== "ranks") return go("ranks");
      visit(address());
      return redraw(el, records);
    case "sendNetwork":
      go("train");
      return $("#send").scrollIntoView({ block: "center" });
    case "enterAgent":
      return enterAgent();
    case "renewAgent":
      return agentPass({ id: +arg });
    case "network":
      return networkPanel(+arg);
    case "watchMatch":
      return api("match", { id: +arg, about: { code: "arena", title: "Agents", round: +arg }, replay: true });
    case "rankedGame":
      remember.set("ranked", arg);
      return go("create");
    case "playNetwork":
      return playNetwork(+arg);
    case "withdrawNetwork":
      return withdrawNetwork(+arg);
    case "withdrawNow":
      dialog.close();
      return loadArena({ op: "withdraw", id: +arg });
    case "shuffle":
      return api("shuffle");
    case "wonder":
      if (s.mode === "draft") return offerPanel(arg - 1);
      return api("seat", { wonder: ["", ...Object.keys(s.wonders)][arg] });
    case "compare":
      return previewWonder(arg);
    case "side":
      return api("side", { wonder: me.wonder, side: arg });
    case "ready":
      return api("ready", { ready: !me.ready });
    case "remove":
      return api("remove", { seat: +arg, name: s.players[arg].name });
    case "up":
      return api("up", { seat: +arg, name: s.players[arg].name });
    case "freeze":
      freezing = !freezing;
      if (s.pick != null) return api("pick", { index: s.pick + freezing * s.actions.length });
      el.outerHTML = freezeButton(s);
      return main.querySelector('[data-cmd="freeze"]').focus();
    case "partner":
      return modal(`<h2>${esc(s.players[s.partner].name)}’s cards</h2>${partnerCards(s)}`);
    case "pick":
      return api("pick", { index: +arg + freezing * s.actions.length });
    case "lossPlan": {
      lossPlan = { step: s.step, debt: +arg };
      const box = main.querySelector(".settle.loss"),
        at = [...box.querySelectorAll(".loss-tokens button")].indexOf(document.activeElement);
      box.outerHTML = lossChoice(s);
      main.querySelectorAll(".loss-tokens button")[at]?.focus();
      return;
    }
    case "who":
      return showWho(!whoOpen);
    case "ping":
      return api("ping", { seat: +arg });
    case "card":
      return play(+arg);
    case "practice":
      return startPractice();
    case "coach":
      return coachPanel(s);
    case "coachMove": {
      const move = s.actions[+arg];
      const at = s.hand.indexOf(move.name);
      return at < 0 ? dialog.close() : play(at, move);
    }
    case "hint": {
      const move = s.actions[s.suggestion];
      return play(s.hand.indexOf(move.name), move);
    }
    case "browse": {
      const index = +el.closest(".hand-switch").dataset.index;
      play((index + +arg + s.hand.length) % s.hand.length);
      return dialog.querySelector(`[data-cmd="browse:${arg}"]`).focus({ preventScroll: true });
    }
    case "built": {
      const [seat, index] = arg.split(",").map(Number);
      const name = s.cities[seat]?.cards[index];
      if (name)
        modal(
          `<div class="play">${card(name, "info", true, s)}<div class="play-info"><small class="whose">${s === state && isYou(s, seat) ? "Your city" : esc(s.cities[seat].name)}</small>${details(name, s, s === state ? countsNow(s, s.cities[seat], name) : "")}</div></div>`,
        );
      return;
    }
    case "board":
      return inspectBoard(arg, s);
    case "city":
      return city(+arg);
    case "reserve":
      return modal(
        `<h2>Leaders in reserve</h2><div class="hand">${map(s.reserve, (n) => card(n, "info"))}</div>`,
      );
    case "roomChat":
      return $("#talk").click();
    case "catalog":
      return openGuide();
    case "review":
    case "replay": {
      const [room, rnd] = arg.split(",");
      const { code, round, title } = hub.records.find((r) => r.code === room && r.round === +rnd);
      return api("review", { code, round, about: { code, round, title }, replay: cmd === "replay" });
    }
    case "replayLog":
      return s ? openReplay(s, s) : openReplay(archivedLog, archivedLog.about);
    case "saveLog":
      return saveLog(s ? { g: s, about: s } : { g: archivedLog, about: archivedLog.about });
    case "replaySave":
      return saveLog(replay);
    case "replayClose":
      return closeReplay();
    case "replayGo":
      return replayGo(arg);
    case "replayAge":
      pauseReplay();
      return showFrame(replay.frames.findIndex((f) => f.age === +arg));
    case "replaySeat":
      replay.seat = +arg;
      return showFrame(replay.at);
    case "history":
      return historyPanel(s);
    case "logAge":
      return renderLog(s || archivedLog, arg);
    case "logWho":
      return renderLog(s || archivedLog, null, arg);
    case "logClose":
      $("#game-log").hidden = true;
      return;
    case "editProfile":
      return editProfile();
    case "shipyard":
      return shipyardPanel(s, +arg);
    case "island":
      return islandPanel(arg);
    case "tower":
      return towerPanel(s);
    case "roomMenu":
      return roomMenu(arg);
    case "counting":
      counting = arg;
      visit(address());
      return redraw(el, records);
    case "mix":
      mix = arg;
      return redraw(el, records);
    case "closeRoom": {
      const r = hub.rooms.find((r) => r.code === arg);
      return modal(
        `<h2>${r.status === "playing" ? "End this game" : "Close " + esc(r.title)}?</h2><p>${r.status === "playing" ? "This game is in progress. It ends without a result" : "Everyone in it goes back to the lobby"}. You can reopen the room later in My games, under Closed rooms.</p><div class="actions">${btn("Cancel", "closePanel")}${btn(r.status === "playing" ? "End game" : "Close room", "closeNow:" + arg, "confirm-delete")}</div>`,
      );
    }
    case "closeNow":
      dialog.close();
      return api("close", { code: arg });
    case "reopenRoom":
      dialog.close();
      return api("reopen", { code: arg });
    case "resetRanks":
      return modal(
        `<h2>Reset the leaderboard?</h2><p>Everyone starts again from zero. Finished games stay in My games, and you can count them again later.</p>${btn("Reset leaderboard", "resetRanksNow", "primary")}`,
      );
    case "resetRanksNow":
      return api("ranks");
    case "allRanks":
      return api("ranks", { undo: true });
    case "inviteAgent":
      return agentPanel(s);
    case "copyText":
      return copyText($("#" + arg).textContent, el);
    case "scoreNow":
      return scorePanel(s);
    case "project":
      return projectPanel(s, +arg);
    case "video":
      return playVideo(arg);
    case "videos":
      return modal(`<h2>Videos</h2>${videoList()}`);
    case "chapter":
      visit(pagePaths.rules + "/" + arg, "replace");
      return $("#rules-" + arg).scrollIntoView({ behavior: "smooth" });
    case "preset":
      return usePreset(arg);
    case "password":
      return changePassword();
    case "tip":
      dismissTip();
      el.closest(".tip").remove();
      return fitHand();
    case "tipsOff":
      dismissTip(true);
      el.closest(".tip").remove();
      notify("You can turn tips on again in How to play.");
      return fitHand();
    case "tipsOn":
      return restartTips();
    case "morePages":
      return morePages();
    case "reviewSeat":
    case "reviewRival":
      return chooseReview(cmd, +arg);
    case "lately":
      latelyKind = arg;
      return redraw(el, drawLately);
    case "checkChoices":
      return checkChoices();
    case "branch":
      return api("branch", { step: +arg });
    case "sharePicture":
      return sharePicture(s);
    case "allowNotices":
      await Notification.requestPermission();
      el.remove();
      return;
    case "reactMenu":
      return modal(
        `<h3>Send a reaction</h3><div class="reactions">${map(reactions, (emoji, j) => btn(emoji, "react:" + j))}</div>`,
      );
    case "react":
      dialog.close();
      return api("react", { symbol: reactions[arg] });
    default:
      return api(cmd);
  }
});
// Ask for the next change at the table. The answer comes as soon as there is one.
function watch() {
  // After a lost connection, an answer without a wait shows right away that it is back.
  const wait = fail ? 0 : holdFor;
  if (state?.watching) api("watch", { wait, seat: state.me, password: watchPassword }, true);
  else if (state) api("sync", { wait }, true);
}
api("directory");
let pollTimer;
function poll() {
  clearTimeout(pollTimer);
  if (state) watch();
  else if (page !== "auth") api("directory", {}, true);
  if (page === "ranks" && ranking === "networks" && !document.hidden) loadArena();
  if (!chat.hidden && !document.hidden) messages();
  const interval = state && !state.solo ? 1500 : 4000;
  pollTimer = setTimeout(poll, document.hidden ? 10000 : interval);
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    polling = false;
    poll();
  }
});
pollTimer = setTimeout(poll, 1500);
setInterval(() => state && !state.solo && !document.hidden && chat.hidden && checkUnread(), 5000);

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("dialog").open) $("#game-log").hidden = true;
  const tabs = $("dialog[open] .seat-tabs"),
    step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
  const browse = step && $(`dialog[open] [data-cmd="browse:${step}"]`);
  if (browse && !e.altKey && !e.ctrlKey && !e.metaKey) {
    e.preventDefault();
    browse.click();
  } else if (tabs && step) {
    const all = [...tabs.children],
      now = all.findIndex((t) => t.matches(".selected"));
    all.at((now + step) % all.length).click();
  }
});
