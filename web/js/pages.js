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
function signUp(register = false) {
  hub = null;
  state = null;
  chat.innerHTML = "";
  $("article").innerHTML = "";
  screen("auth");
  $("#talk").hidden = true;
  $("#rail").innerHTML = "";
  const label = register ? "Create account" : "Log in";
  const note = [code && "Invitation to room " + esc(code), register && "Choose a password you do not use anywhere else."].filter(Boolean).join(" · ");
  main.innerHTML = `<div class="signin"><img class="crest" src="logo.png" alt=""><h1>7 Wonders</h1>
 <div class="ornament">Play with friends</div>
 <form id="signin"><div class="authtabs">${btn("Log in", "loginTab", register ? "" : "selected")}${btn("Sign up", "signupTab", register ? "selected" : "")}</div>
 <label>Username<input name="name" required minlength="2" maxlength="20" autocomplete="username"></label>
 <label>Password<input type="password" name="password" required minlength="8" maxlength="128" autocomplete="${register ? "new" : "current"}-password" ${register ? 'placeholder="At least 8 characters"' : ""}></label>
 ${register ? '<label>Confirm password<input name="confirm" type="password" required autocomplete="new-password"></label>' : ""}
 <div class="error" role="alert"></div><button class="primary wide">${label}</button>
 </form>${note && `<p>${note}</p>`}</div>`;
  $("#signin").onsubmit = (e) => {
    e.preventDefault();
    const { name, password, confirm } = Object.fromEntries(
      new FormData(e.target),
    );
    if (register && password !== confirm)
      return panelError("The passwords do not match.");
    api(register ? "register" : "login", { name, password });
  };
}
function records() {
  const mine = hub.rooms.filter((r) => r.mine);
  const others = hub.rooms.filter((r) => !r.mine && ["finished", "closed"].includes(r.status)); // admins only
  const networks = page === "ranks" && ranking === "networks";
  const since = page === "ranks" && !networks && hub.ranks_since;
  main.innerHTML = heading(
    page,
    since
      ? `Games since ${new Date(since * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}`
      : "",
    networks
      ? `<div class="actions">${btn("Enter an AI agent", "enterAgent")}${arena && !arena.networks.some((n) => !n.bot) ? btn("Train a network", "nav:train", "primary") : btn("Send your network", "sendNetwork", "primary")}</div>`
      : page === "ranks" && hub.admin
      ? `<div class="actions">${btn("Create ranked game", "rankedGame", "primary")}${since ? btn("Count all games", "allRanks", "admin-only") : ""}${btn("Reset", "resetRanks", "admin-only", !hub.leaders.length)}</div>`
      : page === "ranks"
      ? btn("Create ranked game", "rankedGame", "primary")
      : "",
  );
  if (page === "ranks") {
    main.innerHTML += rankingTabs();
    if (ranking === "networks") return showArena();
    main.innerHTML += hub.leaders.length
      ? leaderboard(hub.leaders)
      : myStanding([]) + humanGuide();
    return;
  }
  if (page === "profile") {
    main.innerHTML += profileCard();
    return;
  }
  main.innerHTML +=
    "<h3>Your rooms</h3>" +
    (map(mine, roomRow) || '<div class="empty">No rooms yet.</div>') +
    (others.length ? "<h3>Finished games of other players</h3>" + map(others, roomRow) : "") +
    (hub.deleted?.length
      ? `<h3>Deleted games · ${hub.deleted.length}</h3>${map(hub.deleted, roomRow)}`
      : "") +
    "<h3>Finished games</h3>" +
    (map(
      hub.records,
      (r) =>
        `<div class="record"><b>${esc(r.title)} · Game ${r.round}</b> ${r.solo ? "" : rankedBadge(r.ranked)} · ${new Date(r.ended * 1000).toLocaleDateString()}<p>${map(r.scores, (p) => esc(p.name) + " " + p.vp + (p.won ? " ★" : "") + " &nbsp; ")}</p>${teamLine(r.scores)}${savedScores(r)}${r.review ? `<div class="actions">${btn("Watch replay", "replay:" + r.code + "," + r.round)}${btn("Game log", "review:" + r.code + "," + r.round)}</div>` : ""}</div>`,
    ) || '<div class="empty">No finished games yet.</div>');
}
function library() {
  main.innerHTML =
    page === "rules"
      ? heading(page, "Videos and short explanations", btn("Card guide", "catalog", "primary")) + rulesPage()
      : heading(page, "The publisher’s own rules, as PDF files") + rulebooksPage();
}
