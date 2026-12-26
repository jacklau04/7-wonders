// Signing in, My games, Rulebooks and Version history.
function releaseDate(r, includeTime = false) {
  return new Date(r.date).toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...(includeTime
      ? { hour: "numeric", minute: "2-digit", timeZoneName: "short" }
      : {}),
  });
}
function versionLink() {
  const latest = releases[0];
  return `<div class="version-link">${btn("Version history · v" + esc(latest.version), "releases", "link")} <span>Updated ${esc(releaseDate(latest))}</span></div>`;
}
function showReleases() {
  modal(`<section class="releases">
    <h2>Version history</h2>
    ${map(
      releases,
      (r, i) => `<details${i < 3 ? " open" : ""}>
      <summary><h3>${esc(r.title)}</h3>
      <span class="release-label"><b>v${esc(r.version)}</b>${i ? "" : "<strong>Current</strong>"}<time datetime="${esc(r.date)}">${esc(releaseDate(r, true))}</time></span></summary>
      <ul>${map(r.notes, (note) => `<li>${esc(note)}</li>`)}</ul>
    </details>`,
    )}
  </section>`);
}
// A person or an AI agent. Sign up and Edit profile both ask.
const accountKinds = (agent) =>
  map([["no", "profile", "Human"], ["yes", "train", "Agent"]], ([value, symbol, name]) =>
    `<label><input type="radio" name="agent" value="${value}" ${(value === "yes") === agent ? "checked" : ""}><span>${icon(symbol)} ${name}</span></label>`);
function signUp(register = false) {
  hub = null;
  state = null;
  chat.innerHTML = "";
  $("article").innerHTML = "";
  screen("auth");
  $("#talk").hidden = true;
  $("#rail").innerHTML = "";
  const label = register ? "Create account" : "Log in";
  const invited = (location.pathname + location.hash).match(/(?:^\/room\/|#)([A-Z2-9]{5})\/?$/i)?.[1];
  const note = [invited && "Invitation to room " + esc(invited.toUpperCase()), register && "Choose a password you do not use anywhere else."].filter(Boolean).join(" · ");
  main.innerHTML = `<div class="signin"><img class="crest" src="/logo.png" alt=""><h1>7 Wonders</h1>
 <div class="ornament">Play with friends</div>
 <form id="signin"><div class="authtabs">${btn("Log in", "loginTab", register ? "" : "selected")}${btn("Sign up", "signupTab", register ? "selected" : "")}</div>
 <label>Username<input name="name" required minlength="2" maxlength="20" autocomplete="username"></label>
 <label>Password<input type="password" name="password" required minlength="8" maxlength="128" autocomplete="${register ? "new" : "current"}-password" ${register ? 'placeholder="At least 8 characters"' : ""}></label>
 ${register ? '<label>Confirm password<input name="confirm" type="password" required autocomplete="new-password"></label>' : ""}
 ${register ? `<fieldset class="who"><legend>Who plays with this account?</legend><div>${accountKinds(false)}</div></fieldset>` : ""}
 <div class="error" role="alert"></div><button class="primary wide">${label}</button>
 </form>${note && `<p>${note}</p>`}</div>`;
  $("#signin").onsubmit = (e) => {
    e.preventDefault();
    const { name, password, confirm, agent } = Object.fromEntries(
      new FormData(e.target),
    );
    if (register && password !== confirm)
      return panelError("The passwords do not match.");
    api(register ? "register" : "login", { name, password, ...(register && { agent: agent === "yes" }) });
  };
}
function records() {
  const mine = hub.rooms.filter((r) => r.mine && r.status !== "closed");
  const closed = hub.rooms.filter((r) => r.mine && r.status === "closed"); // admins only
  const others = hub.rooms.filter((r) => !r.mine && ["finished", "closed"].includes(r.status)); // admins only
  const networks = page === "ranks" && ranking === "networks";
  const people = page === "ranks" && ranking === "players";
  const since = people && hub.ranks_since;
  const createButton = counting !== "every" ? btn("Create ranked game", "rankedGame:" + counting, "primary") : btn("Create game", "nav:create", "primary");
  main.innerHTML = heading(
    page,
    since
      ? `Games since ${new Date(since * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}`
      : "",
    networks
      ? `<div class="actions">${btn("Enter an AI agent", "enterAgent")}${arena && !arena.networks.some((n) => !n.bot) ? btn("Train a network", "nav:train", "primary") : btn("Send your network", "sendNetwork", "primary")}</div>`
      : people && hub.admin
      ? `<div class="actions">${createButton}${since ? btn("Count all games", "allRanks", "admin-only") : ""}${btn("Reset", "resetRanks", "admin-only", !hub.leaders.length)}</div>`
      : people
      ? createButton
      : "",
  );
  if (page === "ranks") {
    main.innerHTML += rankingTabs();
    if (networks) return showArena();
    if (!people) {
      main.innerHTML += scoresPage();
      return;
    }
    const rows = hub.ranked_leaders[counting] || hub.leaders;
    main.innerHTML += rows.length ? leaderboard(rows) : myStanding([]) + humanGuide();
    return;
  }
  if (page === "profile") {
    main.innerHTML += profileCard();
    return;
  }
  const folded = (title, list, row = roomRow) => (list.length ? `<details class="more-rooms"><summary>${title} · ${list.length}</summary>${map(list, row)}</details>` : "");
  main.innerHTML +=
    `<div id="how-you-play">${lately ? howYouPlay(lately) : ""}</div>` +
    "<h3>Your rooms</h3>" +
    (map(mine, roomRow) || '<div class="empty">No rooms yet.</div>') +
    "<h3>Finished games</h3>" +
    (map(hub.records.slice(0, 10), recordRow) || '<div class="empty">No finished games yet.</div>') +
    folded("Older games", hub.records.slice(10), recordRow) +
    folded("Closed rooms", closed) +
    folded("Rooms of other players", others) +
    folded("Deleted rooms", hub.deleted || []);
  loadLately();
}
// A finished game: everyone's place and points, and what it did to your rating.
function recordRow(r) {
  const [before, after] = r.rating || [];
  const change = after - before;
  const rating = r.rating
    ? `<div class="record-rating"><small>Your rating</small><b>${after}</b> <em class="${change > 0 ? "up" : change < 0 ? "down" : ""}">${change ? signed(change) : "±0"}</em></div>`
    : `<div class="record-rating"><small>${r.solo ? "No rating for practice" : hub.ranks_since >= r.ended ? "From before the reset" : "No rating"}</small></div>`;
  const places = placesOf(r.scores);
  return `<div class="record"><header><div><b>${esc(r.title)} · Game ${r.round}</b> ${r.solo ? '<span class="kind-badge">Practice</span>' : rankedBadge(r.ranked)}<small>${new Date(r.ended * 1000).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}</small></div>${rating}</header>
 ${r.scores[0].team == null ? `<ol class="record-scores">${map(r.scores, (p, i) => `<li class="${p.name === hub.name ? "me" : ""}"><small>${ordinal(places[i])}</small> ${esc(p.name)} <b>${p.vp}</b></li>`)}</ol>` : teamLine(r.scores)}${savedScores(r)}${r.review ? `<div class="actions">${btn("Watch replay", "replay:" + r.code + "," + r.round)}${btn("Game log", "review:" + r.code + "," + r.round)}</div>` : ""}</div>`;
}
// Places by points, then coins. Equal players share one.
const placesOf = (scores) => scores.map((p) => 1 + scores.filter((q) => q.vp > p.vp || (q.vp === p.vp && (q.coins || 0) > (p.coins || 0))).length);
function library() {
  main.innerHTML =
    page === "rules"
      ? heading(page, "Videos and short explanations", btn("Card guide", "catalog", "primary")) + rulesPage()
      : heading(page, "The publisher’s own rules, as PDF files") + rulebooksPage();
}
