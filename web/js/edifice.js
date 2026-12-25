// The Edifice expansion: one shared project per Age, and the pawns of those who joined.
const pawnShapes = {
  1: "M2 22V8l10-6 10 6v14h-6v-6a4 4 0 0 0-8 0v6Z",
  2: "M12 2 23 8v3H1V8ZM3 12h4v7H3Zm7 0h4v7h-4Zm7 0h4v7h-4ZM1 20h22v2H1Z",
  3: "M12 1a7 7 0 0 1 7 7h4v3H1V8h4a7 7 0 0 1 7-7ZM3 12h3v7H3Zm5 0h3v7H8Zm5 0h3v7h-3Zm5 0h3v7h-3ZM1 20h22v2H1Z",
};
const pawn = (age, taken = false) =>
  `<svg class="pawn age-${age} ${taken ? "taken" : ""}" viewBox="0 0 24 24" role="img" aria-label="Age ${names[age]} pawn"><path d="${pawnShapes[age]}"/></svg>`;
const pawnLine = /^Age (I+) participation pawn$/;
// Rewards the ordinary cards and boards have no symbol for.
const rewardMarks = {
  "1 VP / wonder stages (you)": () => `${medallion(1)}<i>per stage</i>`,
  "1 VP / blue (you)": () => `${medallion(1)}<i>per</i>${swatch("blue")}`,
  "2 VP per set of a brown and a grey card": () =>
    `${medallion(2)}<i>per</i>${swatch("brown")}${swatch("grey")}`,
  "1 VP per different color of your Age cards": () =>
    `${medallion(1)}<i>per color</i>`,
  "score one of your purple cards a second time": () =>
    `${swatch("purple")}<i>× 2</i>`,
  "discard all your defeat tokens": () =>
    `<span class="struck">${piece("-1")}</span>`,
};
function rewardMark(line) {
  const token = line.match(/^\+war token \((\d)\)$/);
  return rewardMarks[line]?.() || (token ? piece(token[1]) : boardEffect(line));
}
function penaltyMark(p) {
  if (p.color) return `<span class="struck">${swatch(p.color)}</span>`;
  return p.coins ? `−${coinCount(p.coins)}` : `−2 ${piece("3", "victory tokens")}`;
}
const penaltyText = (p) =>
  p.color
    ? `lose a ${p.color} card`
    : p.coins
      ? `lose ${count(p.coins, "coin")}`
      : "lose two victory tokens";
const projectArt = (p) =>
  `<span class="project-art ${p.state}" style="background-image:url(/art/e-${p.name.toLowerCase().replaceAll(" ", "-")}.jpg)"></span>`;
const debtTokens = { 1: 2, 2: 3, 3: 5 };
function projectState(s, p) {
  if (p.state === "built") return "Built";
  if (p.state === "failed") return "Failed";
  return s.age === p.age
    ? `${p.pawns} of ${p.total} pawns left`
    : `Age ${names[p.age]}`;
}
const joinedSeats = (p) => p.holders.flatMap((n, i) => Array(n).fill(i));
function projectRow(s) {
  if (!s.projects?.length) return "";
  return `<div class="projects">${map(s.projects, (p, k) => {
    const label = `${p.name}. Age ${names[p.age]} Edifice. ${projectState(s, p)}. Costs ${count(p.cost, "coin")} to join. If it is built: ${p.reward.map((l) => plain(l)).join(", ")}. If it fails: ${penaltyText(p.penalty)}.`;
    return `<button type="button" class="project ${p.state} ${s.age === p.age && p.state === "open" ? "now" : ""}" data-cmd="project:${k}" aria-label="${esc(label)}" title="${esc(label)}">
 ${projectArt(p)}<span class="project-name"><small>${projectState(s, p)}</small><strong>${esc(p.name)}</strong></span>
 <span class="project-deal"><span class="if-built">✓ ${map(p.reward, rewardMark)}</span>${p.state === "built" ? "" : `<span class="if-failed">× ${penaltyMark(p.penalty)}</span>`}</span>
 <span class="project-pawns">${map(joinedSeats(p), (i) => avatar(s.players[i].avatar ?? i))}${p.state === "open" ? pawn(p.age).repeat(p.pawns) : ""}</span></button>`;
  })}</div>`;
}
// The project you can join now, and how the other two stand.
function projectChips(s) {
  if (!s.projects?.length) return "";
  const at = Math.max(0, s.projects.findIndex((p) => p.age === Math.max(s.age, 1)));
  const p = s.projects[at];
  return `<div class="expansion edifice ${p.state}" data-cmd="project:${at}"><button type="button" class="expansion-main" data-cmd="project:${at}" title="${esc(`${p.name}. If it is built: ${p.reward.map((l) => plain(l)).join(", ")}. If it fails: ${penaltyText(p.penalty)}.`)}"><small>Edifice · Age ${names[p.age]}</small><strong>${esc(p.name)}</strong></button>
 <span class="project-deal"><span class="if-built">✓ ${map(p.reward, rewardMark)}</span>${p.state === "built" ? "" : `<span class="if-failed">× ${penaltyMark(p.penalty)}</span>`}</span>
 <span class="project-pawns">${map(joinedSeats(p), (i) => avatar(s.players[i].avatar ?? i))}${p.state === "open" ? `<span title="${count(p.pawns, "pawn")} left. The project is built when the last one is taken.">${p.pawns} × ${pawn(p.age)}</span>` : `<b>${p.state === "built" ? "Built" : "Failed"}</b>`}</span></div>`;
}
const projectFacts = (p) =>
  `${factRow("Join for", coinCount(p.cost))}${factRow("✓ Built", map(p.reward, (l) => `<span class="effect">${rewardMark(l)}</span><span>${esc(plain(l))}</span>`))}${factRow("× Failed", `<span class="effect">${penaltyMark(p.penalty)}</span><span>If you did not join, ${penaltyText(p.penalty)}, or take ${debtTokens[p.age]} debt if you cannot</span>`)}`;
function projectPanel(s, k) {
  const p = s.projects[k];
  const joined = joinedSeats(p).map((i) =>
    logName(s, i),
  );
  const status = {
    built: "The last pawn was taken, so it is built.",
    failed: "Pawns were left at the end of the Age, so it failed.",
    open:
      s.age === p.age
        ? `When you build a Wonder stage this Age, you can also join. It is built as soon as the last ${p.pawns === 1 ? "pawn is" : `${p.pawns} pawns are`} taken.`
        : `You can join it in Age ${names[p.age]}, when you build a Wonder stage.`,
  }[p.state];
  modal(`<nav class="project-tabs" aria-label="Projects">${map(s.projects, (other, j) => `<button type="button" data-cmd="project:${j}" aria-pressed="${j === k}" class="${j === k ? "selected" : ""}">Age ${names[other.age]} · ${esc(other.name)}${{ open: "", built: " ✓", failed: " ×" }[other.state]}</button>`)}</nav><div class="project-card">${projectArt(p)}<div><small>Age ${names[p.age]} Edifice</small><h2>${esc(p.name)}</h2>
 <p>${status}</p>${projectFacts(p)}${factRow("Joined", joined.join(", ") || "Nobody yet")}
 <p class="muted">Points come only from the reward. Joining itself scores nothing, but it protects you from the penalty.</p>${filmButton("edifice")}</div></div>`);
}
// What happened to a project this turn, for the log.
function projectEvent(s, e) {
  const who = (i) => logName(s, i);
  if (e.kind === "built")
    return `<div class="log-note good"><b>${esc(e.name)} is built.</b> ${[...new Set(e.seats)].map(who).join(", ")} gained its reward.</div>`;
  const losses = map(
    e.penalties,
    (p) =>
      `<span>${who(p.seat)} ${p.card ? `lost ${cardChip(s, p.card)}` : p.coins ? `lost ${coinCount(p.coins)}` : p.tokens ? `lost ${map(p.tokens, (v) => warPoints(v))}` : `took ${p.debt} debt`}</span>`,
  );
  return `<div class="log-note bad"><b>${esc(e.name)} failed.</b> Pawns were left at the end of the Age. ${losses}</div>`;
}
