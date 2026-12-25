// Table feedback uses only the public city and the current seat's choices.
// A number is a painted Leader. Anything else is the address of a player's own photo.
const portraitStyle = (index) =>
  typeof index === "string"
    ? `background-image:url(${esc(/^data:/.test(index) ? index : "photo/" + index)});background-size:cover`
    : portraitCell("faces", index);
function avatar(index = 0) {
  return `<i aria-hidden="true" class="portrait" style="${portraitStyle(index)}"></i>`;
}
// The profiles a player can add. The server stores only the handle, so every address starts here.
const socialSites = {
  linkedin: { name: "LinkedIn", address: "https://www.linkedin.com/in/" },
  x: { name: "X", address: "https://x.com/" },
  instagram: { name: "Instagram", address: "https://www.instagram.com/" },
  github: { name: "GitHub", address: "https://github.com/" },
};
function socialLinks(links, who, named = false) {
  const shown = Object.entries(socialSites).filter(([site]) => links?.[site]);
  if (!shown.length) return "";
  return `<span class="social${named ? " named" : ""}">${map(shown, ([site, { name, address }]) => `<a href="${esc(address + links[site])}" target="_blank" rel="noopener noreferrer" aria-label="${esc(who)} on ${name}" title="${esc(who)} on ${name}">${icon(site)}${named ? name : ""}</a>`)}</span>`;
}
// The people who built this game.
const makers = [
  { name: "Jack Lau", links: { linkedin: "jacktlau", x: "itsjacklau", instagram: "jacklau2916" } },
  { name: "Elaine Lau", links: { linkedin: "yunglau", github: "yunglau" } },
  { name: "Smart Choi", links: { instagram: "awong13375" } },
];
function creditsPage() {
  const initials = (name) => name.split(" ").map((word) => word[0]).join("");
  return `<section class="credits"><p>Built together by</p><ul>${map(makers, (m) => `<li><i aria-hidden="true">${initials(m.name)}</i><h2>${m.name}</h2>${socialLinks(m.links, m.name, true)}</li>`)}</ul>
 <p class="credits-note">7 Wonders was designed by Antoine Bauza and is published by Repos Production. This is a fan project, and they have no part in it. The Leaders’ voices${printedArt ? " and the music" : ""} were made with ElevenLabs.</p></section>`;
}
const ordinal = (n) =>
  n + (n % 100 > 10 && n % 100 < 14 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
// Players in order of rating, with their latest change and places.
function leaderboard(rows) {
  const place = ([p, of, vp]) =>
    `<li class="place-${p}" title="${ordinal(p)} of ${of} · ${vp} points">${ordinal(p)}<small>of ${of}</small></li>`;
  const row = (r, i) => `<tr${r.name === hub.name ? ' class="me"' : ""}>
 <td>${i + 1}</td><th scope="row">${avatar(r.avatar)}<span>${esc(r.name)}</span>${socialLinks(r.links, r.name)}</th>
 <td class="rating"><b>${r.rating}</b><small title="Change in the latest game">${signed(r.change)}${r.games < 10 ? " · new" : ""}</small></td>
 <td><ol>${map(r.recent, place)}</ol></td><td>${r.wins} of ${r.games}</td><td>${r.average}</td><td>${r.best}</td></tr>`;
  return `<div class="scroll"><table class="ranks"><thead><tr><th>#</th><th>Player</th><th>Rating</th><th>Recent results</th><th>Wins</th><th>Average VP</th><th>Best VP</th></tr></thead><tbody>${map(rows, row)}</tbody></table></div>
 <p class="ranks-note"><b>Rating</b> is an Elo rating that starts at 1500. Every game counts as a match against each opponent. Half is who placed higher and half is the difference in points. Beating a stronger player earns more, and losing to a weaker one costs more. In teams, partners share the result of both. A new rating moves fast and settles as you play more, so one lucky game cannot decide it. The small number is the change in your latest game. A rating is <b>new</b> until ten games.</p>`;
}
function profileCard() {
  const mine = hub.records.flatMap((r) => r.scores.filter((p) => p.name === hub.name));
  const wins = mine.filter((p) => p.won).length;
  const number = (value, label) => `<span><b>${value}</b>${label}</span>`;
  return `<section class="profile-card">${avatar(hub.avatar)}
 <div><h3>${esc(hub.name)}</h3><div class="profile-numbers">${number(mine.length, "Games")}${number(wins, "Wins")}${number(mine.length ? Math.round((100 * wins) / mine.length) + "%" : "–", "Win rate")}${number(mine.length ? Math.max(...mine.map((p) => p.vp)) : "–", "Best score")}</div>${socialLinks(hub.links, hub.name, true)}</div>
 <div class="actions">${btn("Edit profile", "editProfile", "primary")}${btn("Change password", "password")}</div></section>`;
}
// Cut the middle square out of a photo and make it small enough to send.
async function squarePhoto(file) {
  const picture = await createImageBitmap(file, { imageOrientation: "from-image" });
  const side = Math.min(picture.width, picture.height);
  const canvas = Object.assign(document.createElement("canvas"), { width: 256, height: 256 });
  canvas
    .getContext("2d")
    .drawImage(picture, (picture.width - side) / 2, (picture.height - side) / 2, side, side, 0, 0, 256, 256);
  return canvas.toDataURL("image/jpeg", 0.85);
}
function editProfile() {
  let choice = hub.avatar;
  modal(`<form id="profile-form"><h2>Edit profile</h2>
 <div class="profile-now"><i class="portrait" style="${portraitStyle(choice)}"></i>
 <div><label>Name<input name="name" value="${esc(hub.name)}" required minlength="2" maxlength="20" autocomplete="username"></label><p>You also use this name to log in.</p>
 <label class="photo-pick">${icon("profile")} Upload a photo<input class="sr" type="file" accept="image/*"></label></div></div>
 <details class="link-fields"${Object.keys(hub.links || {}).length ? " open" : ""}><summary>Social profiles</summary><p>Optional. Everyone on this site can see them.</p><div>
 ${map(Object.entries(socialSites), ([site, { name }]) => `<label><span>${icon(site)} ${name}</span><input name="${site}" value="${esc(hub.links?.[site] || "")}" maxlength="200" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Name or link"></label>`)}</div></details>
 <h3>Painted portraits</h3>
 <div class="portrait-list">${map(leaderArt, (n, i) => `<button type="button" title="${esc(n)}" aria-label="${esc(n)}" aria-pressed="${choice === i}" data-portrait="${i}">${avatar(i)}</button>`)}</div>
 <div class="form-end"><div class="error" role="alert"></div><button class="primary">Save profile</button></div></form>`);
  const form = $("#profile-form");
  const show = (next) => {
    choice = next;
    dialog.dataset.edited = "";
    form.querySelector(".profile-now .portrait").style = portraitStyle(next);
    for (const b of form.querySelectorAll("[data-portrait]"))
      b.setAttribute("aria-pressed", next === +b.dataset.portrait);
  };
  form.querySelector(".portrait-list").onclick = (e) => {
    const picked = e.target.closest("[data-portrait]");
    if (picked) show(+picked.dataset.portrait);
  };
  form.querySelector("[type=file]").onchange = async (e) => {
    try {
      show(await squarePhoto(e.target.files[0]));
      panelError("");
    } catch {
      panelError("This file is not a photo the browser can open. Try a JPEG or PNG.");
    }
  };
  form.onsubmit = (e) => {
    e.preventDefault();
    const photo = /^data:/.test(choice) && choice.split(",")[1];
    const links = Object.fromEntries(Object.keys(socialSites).map((site) => [site, form.elements[site].value]));
    api("profile", { name: form.elements.name.value, links, ...(photo ? { photo } : { avatar: choice }) });
  };
}
// Partners sit side by side: seats 0-1, 2-3 and 4-5.
const mateOf = (s, i) => (s.teams ? i ^ 1 : null);
// The points and coins that decide a place: a player's own, or both partners' together.
function sideTotal(rows, row) {
  const team = row.team == null ? [row] : rows.filter((r) => r.team === row.team);
  const add = (value) => team.reduce((sum, r) => sum + value(r), 0);
  return { points: add((r) => r.breakdown.total), coins: add((r) => r.coins) };
}
// Best first. Partners stay next to each other.
function ranked(rows) {
  const of = new Map(rows.map((r) => [r, sideTotal(rows, r)]));
  return [...rows].sort((a, b) => {
    const [x, y] = [of.get(a), of.get(b)];
    return y.points - x.points || y.coins - x.coins || (a.team ?? 0) - (b.team ?? 0) || b.breakdown.total - a.breakdown.total || b.coins - a.coins;
  });
}
// A place for every row of a ranked list, shared by partners and by equal scores.
function rowPlaces(rows) {
  const totals = rows.map((r) => sideTotal(rows, r));
  return totals.map((t) => {
    const first = totals.findIndex((o) => o.points === t.points && o.coins === t.coins);
    return 1 + (rows[0].team == null ? first : first / 2);
  });
}
const teamsIn = (rows) => rows.filter((r, i) => rows.findIndex((o) => o.team === r.team) === i).map((r) => rows.filter((o) => o.team === r.team));
// The match history names the teams under the players.
const teamLine = (scores) =>
  scores[0].team == null
    ? ""
    : `<p>${teamsIn(scores).map((pair) => `${pair.map((p) => esc(p.name)).join(" & ")} <b>${pair.reduce((sum, p) => sum + p.vp, 0)}</b>${pair[0].won ? " ★" : ""}`).join(" &nbsp; ")}</p>`;
const reactions = ["👏", "🔥", "😮", "😂", "🤝", "🏆"];
function reaction(s, i) {
  const r = s.reactions?.find((r) => r.seat === i);
  return r
    ? `<span role="status" class="reaction" style="animation-delay:-${Math.max(0, s.now - r.time)}s">${esc(r.symbol)}</span>`
    : "";
}
function hintFor(n) {
  if (state.hints?.[n]) return state.hints[n];
  const m = state.actions
    .filter((a) => a.name === n && ["build", "free"].includes(a.kind))
    .sort((a, b) => a.cost - b.cost)[0];
  return m
    ? {
        reason: m.detail === "Chain" ? "chain" : m.kind,
        cost: m.cost,
        left: m.left,
        right: m.right,
      }
    : null;
}
const resourceName = (k) =>
  ({ bricks: "clay", paper: "papyrus", linen: "loom" })[k] || k;
function hintText(h) {
  if (!h) return "";
  const short = h.short
    ? `${h.short} more coin${h.short === 1 ? "" : "s"} needed`
    : "";
  if (h.reason === "owned") return "Already built in your city";
  if (h.reason === "complete") return "All stages built";
  if (h.reason === "resources")
    return `Needs ${h.missing.map(resourceName).join(", ")}, which you cannot make or buy this turn${short ? ". " + short + " for the remaining cost" : ""}`;
  if (h.reason === "coins") return `${short} · ${h.cost} total`;
  if (h.reason === "free")
    return state.decision === "discard_build"
      ? "Free from discard pile"
      : "Free with your ability";
  if (h.reason === "chain") return "Free through a chain";
  return h.cost
    ? `${h.cost} coin${h.cost === 1 ? "" : "s"} minimum${h.left || h.right ? " including trade" : ""}`
    : "";
}
// Why a card costs what it does, or what is still missing.
function hintNote(n) {
  const h = hintFor(n),
    text = hintText(h);
  return text ? `<p class="hint-note ${["resources", "coins", "owned", "complete"].includes(h.reason) ? "short" : ""}">${esc(text)}</p>` : "";
}
function priceTag(h, playable) {
  if (
    !h ||
    !["play", "last_card", "recruit", "leader_build"].includes(state.decision)
  )
    return "";
  const glyph = playable ? "" : '<b class="cross">×</b>';
  let line =
    h.reason === "owned"
      ? "Already built"
      : h.reason === "complete"
      ? "No stage left"
      : h.reason === "resources"
        ? "Need " +
          h.missing.map((k) => piece(k, resourceName(k))).join("") +
          (h.short ? " +" + coinCount(h.short) : "")
        : h.reason === "coins"
          ? "Short " + coinCount(h.short)
          : h.reason === "chain"
            ? "⛓ Chain"
            : h.reason === "free"
              ? "Ability"
              : h.cost
                ? ((h.left || 0) + (h.right || 0) === h.cost
                    ? "Trade "
                    : "Pay ") + coinCount(h.cost)
                : "Free";
  return `<span aria-hidden="true" class="price-tag ${h.reason}">${glyph}${line}</span>`;
}
// Keep the action order stable even when a building or stage is unaffordable.
// Disabled rows intentionally have no command and no move index.
function stageRewards(s, stage, detail) {
  const st = s.cities[s.me].board?.stages[stage - 1];
  if (!st) return "";
  // Some stages offer several effects. The move says which one it takes.
  const form =
    stageForms(st).find((f) => f.effects.join(", ") === detail) || st;
  return map(form.effects, (l) => effectLine(l));
}
function blockedAction(label, hint, reward = "") {
  let reason = hintText(hint) || "Unavailable this turn";
  if (hint?.reason === "resources") {
    const pieces = hint.missing.map((k) => piece(k, resourceName(k))).join("");
    reason = `Missing ${pieces}${hint.short ? " + " + coinCount(hint.short) : ""}`;
  } else reason = esc(reason);
  return `<button type="button" class="wide blocked-action" disabled>
    <b>${esc(label)}</b>${hint?.variant ? `<span>${txt(hint.variant)}</span>` : reward && `<div>${reward}</div>`}
    <span>${reason}</span></button>`;
}
function cardActions(s, n, build) {
  const acts = choicesFor(s.actions, n);
  const canUseCard = ["play", "last_card", "recruit"].includes(s.decision);
  const buildings = acts.filter(
    (a) => !["wonder", "discard", "tower"].includes(a.kind),
  );
  const stages = acts.filter((a) => a.kind === "wonder");
  const tiles = acts.filter((a) => a.kind === "tower");
  if (canUseCard) {
    for (const hint of s.blocked_stages || []) {
      stages.push({ kind: "wonder", stage: hint.stage, blocked: hint });
    }
    const costs = stages.filter((a) => !a.blocked).map((a) => a.cost);
    const project = s.projects?.find((p) => p.age === s.age);
    // Say what is missing when you could build the stage but not join as well.
    if (s.can_join && costs.length && !stages.some((a) => a.join)) {
      const cost = Math.min(...costs) + project.cost;
      const short = cost - s.cities[s.me].coins;
      stages.push({ kind: "wonder", join: project.cost, blocked: { reason: "coins", cost, short } });
    }
    stages.sort((a, b) => (a.stage || 9) - (b.stage || 9));
  }
  const chosen = (a) => s.pick === a.index;
  const pickButton = (a, content, look) =>
    btn(chosen(a) ? `<em>✓ Chosen</em>${content}` : content, "pick:" + a.index, look + (chosen(a) ? " chosen" : ""), chosen(a));
  const row = (a) => {
    const reward = a.stage ? stageRewards(s, a.stage, a.detail) : "";
    if (a.blocked) return blockedAction(actionName(s, a, build), a.blocked, reward);
    const notes = [
      reward ||
        (a.kind === "penalty"
          ? a.loses
            ? `This costs you ${count(a.loses, "point")} now`
            : "This costs you no points now"
          : txt(a.detail)),
      s.decision === "entomb_leader" && `Scores ${count(a.points, "point")}`,
      a.sail && sailNote(s, a),
      a.join && `${pawn(s.age)} ${coinCount(a.join)} of this joins the project`,
    ].filter(Boolean);
    return pickButton(
      a,
      `<b>${actionName(s, a, build)}${a.cost ? " · " + coinCount(a.cost) : ""}</b>${map(notes, (l) => `<div>${l}</div>`)}${payees(s, a)}`,
      "wide " + (a.kind === "discard" ? "" : "action"),
    );
  };
  // One action can have several ways to pay. Then the player chooses the seller.
  const groups = new Map();
  for (const a of [
    ...buildings,
    ...stages,
    ...acts.filter((a) => a.kind === "discard"),
  ]) {
    const key = a.blocked || [a.kind, a.stage, a.detail, a.join, a.sail].join();
    groups.set(key, [...(groups.get(key) || []), a]);
  }
  return (
    (!buildings.length && canUseCard ? blockedAction(build, hintFor(n)) : "") +
    map([...groups.values()], (ways) => {
      const [first, ...others] = ways.sort((a, b) => a.cost - b.cost);
      if (!others.length) return row(first);
      const reward = first.kind === "wonder" ? stageRewards(s, first.stage, first.detail) : "";
      return `<section class="ways"><header><b>${actionName(s, first, build)}</b>${reward}${first.sail ? `<div>${sailNote(s, first)}</div>` : ""}<small>Choose who you buy from</small></header>${map(ways, (a) =>
        pickButton(a, `<b>${coinCount(a.cost)}${a.cost === first.cost ? "" : `<small>+${a.cost - first.cost}</small>`}</b>${payees(s, a)}`, "way action"),
      )}</section>`;
    }) +
    (tiles.length ? `<section class="ways tile-ways"><header><b>Discard to lay a tile</b><small>It scores up to 10 points and changes the rules for everyone</small></header>${map(tiles, (a) => pickButton(a, tileLine(a.tile), "way action"))}</section>` : "")
  );
}
const actionName = (s, a, build) =>
  a.sail && a.kind === "discard" ? "Discard to move the yellow fleet" : ({
    build: build + (a.stage ? " and build stage " + a.stage : ""),
    free: "Build for free",
    wonder:
      "Build Wonder" +
      (a.stage ? " · Stage " + a.stage : "") +
      (a.join ? " and join " + s.projects[s.age - 1].name : ""),
    discard: "Discard for " + coinCount(3),
    penalty: "Lose this card",
  })[a.kind] + (a.sail ? ` and move the ${a.sail} fleet` : "");
// Who sells what, and for how much. Your left neighbor always stands on the left.
function payees(s, a) {
  if (!a.goods?.length) return "";
  const n = s.players.length;
  const [farLeft, farRight] = a.far || [0, 0];
  const bank = a.cost - a.left - a.right - farLeft - farRight - (a.join || 0);
  const beyond = (k) => esc(s.players[(s.me + k + n) % n].name);
  const seller = (side, name, coins) => {
    const bought = a.goods.filter(([from]) => from === side);
    return bought.length
      ? `<span class="seller ${side}"><i>${name}</i>${map(bought, ([, k]) => piece(k, resourceName(k)))}${coinCount(coins)}</span>`
      : "";
  };
  return `<div class="sellers">${seller("far_left", "« " + beyond(2), farLeft)}${seller("left", "← " + esc(s.players[(s.me + 1) % n].name), a.left)}${seller("bank", "Bank", bank)}${seller("right", esc(s.players[(s.me + n - 1) % n].name) + " →", a.right)}${seller("far_right", beyond(-2) + " »", farRight)}</div>`;
}
function miniStacks(s, c) {
  const grouped = {};
  for (const n of c.cards) (grouped[s.cards[n].color] ??= []).push(n);
  return `<span class="mini-piles">${map(
    Object.entries(types).filter(([k]) => grouped[k]),
    ([k, label]) =>
      `<span class="mini ${k}" aria-label="${label} ${grouped[k].length}" style="--layers:${Math.min(grouped[k].length - 1, 2)}">${grouped[k].length}</span>`,
  )}<span class="stage-count" aria-label="Stages">▰ ${c.stages_built}/${c.board.stages.length}</span></span>`;
}
function previewCity(s, c) {
  if (!c.cards.length) return "";
  return `<div class="peek" aria-hidden="true"><strong>${esc(c.name)} · ${esc(cityName(c.wonder))}</strong>
 <div class="peek-columns">${map(Object.entries(types), ([k, label]) => {
   const cards = c.cards.filter((n) => s.cards[n].color === k);
   return cards.length
     ? `<div><small>${label}</small>${map(cards, (n) => `<div class="peek-card ${k}">${esc(n)}</div>`)}</div>`
     : "";
 })}</div>${scienceLine(c)}</div>`;
}
const seatOn = (s, side) =>
  (s.me + (side === "left" ? 1 : s.cities.length - 1)) % s.cities.length;
const sideOf = (s, i) =>
  ["left", "right"].find((side) => seatOn(s, side) === i);
// How the next conflict with one neighbor stands, with extra shields for a card.
function conflictWith(s, i, extra = 0) {
  const mine = s.cities[s.me],
    theirs = s.cities[i];
  if (i === mateOf(s, s.me))
    return { state: "peace", result: "Partner", label: "Your partner: you never fight each other" };
  // In teams each side with diplomacy takes one of the two tokens away.
  const tokens = s.teams ? 2 - !!mine.diplomacy - !!theirs.diplomacy : 1;
  if (s.teams ? !tokens : mine.diplomacy || theirs.diplomacy)
    return { state: "peace", result: emblem("c37"), label: "Diplomacy: no conflict between you this Age" };
  const lead = mine.shields + extra - theirs.shields,
    prize = tokens * (2 * (s.age || 1) - 1);
  return lead > 0
    ? { state: "win", result: "Win +" + prize, label: `Ahead by ${lead}, worth ${count(prize, "point")}` }
    : lead < 0
      ? { state: "lose", result: "Lose −" + tokens, label: `Behind by ${-lead}, costing ${count(tokens, "point")}` }
      : { state: "tie", result: "Tie", label: "Tied, so nobody scores" };
}
const conflictTag = (s, i, extra) => {
  const d = conflictWith(s, i, extra);
  return `<span class="duel ${d.state}" title="${d.label}"><span class="sr">${d.label}</span><span aria-hidden="true">${s.cities[i].shields} ${piece("shield")}<b>${d.result}</b></span></span>`;
};
// The coming war is a forecast, so it stays apart from points already scored.
function nextWar(s, i) {
  const d = conflictWith(s, i);
  return stat("next-war", "Conflict", `<span class="duel ${d.state}"><span class="sr">${d.label}</span><b aria-hidden="true">${d.result}</b></span>`, d.label);
}
// What a neighbor sells, grouped by the price you pay for each resource.
function market(s, i) {
  const prices = s.prices[sideOf(s, i)],
    groups = {};
  for (const slot of s.cities[i].trade_production)
    (groups[Math.min(...slot.map((r) => prices[r]))] ??= []).push(slot);
  return `<div class="market"><small>${s.watching ? "For sale" : "You can buy"}</small>${
    map(
      Object.entries(groups),
      ([price, slots]) =>
        `<div><span class="production">${map(slots, (slot) => `<span>${slot.map((r) => piece(r, resourceName(r))).join("/")}</span>`)}</span><span class="each">${coinCount(price)} each</span></div>`,
    ) || "<div>Nothing yet</div>"
  }</div>`;
}
const latestTurn = (s) => {
  const events = s.events || [];
  const end = events.findIndex(
    (e, j) =>
      j > 0 &&
      (e.age !== events[0].age ||
        e.turn !== events[0].turn ||
        events[j - 1].main),
  );
  return events.slice(0, end < 0 ? events.length : end);
};
// Both neighbors stay open beside your city on wide screens.
function neighborPanel(s, side) {
  const i = seatOn(s, side),
    c = s.cities[i],
    p = s.players[i];
  const built = s.recent
    .slice(0, latestTurn(s).length)
    .flat()
    .filter(([seat]) => seat === i)
    .map(([, , name]) => name);
  const order = Object.keys(types);
  const cards = c.cards
    .map((name, index) => ({ name, index }))
    .sort(
      (a, b) =>
        order.indexOf(s.cards[a.name].color) -
        order.indexOf(s.cards[b.name].color),
    );
  return `<aside class="rival ${side}" aria-label="${esc(c.name)}, your ${side} neighbor">
 <button type="button" class="rival-head" data-cmd="city:${i}" ${sceneryStyle(c.wonder)}>${reaction(s, i)}${avatar(p.avatar ?? i)}<span><strong>${esc(c.name)}</strong><small>${side === "left" ? "←&nbsp;" : ""}${i === mateOf(s, s.me) ? "Partner" : side === "left" ? "Left" : "Right"}${side === "right" ? "&nbsp;→" : ""}${seatTag(s, i)}${turnMark(s, i)}</small></span><b>${c.score_breakdown.total} VP</b></button>
 <div class="rival-numbers">${coinStat(c)}${shieldStat(c)}${navalStat(c)}${nextWar(s, i)}${pointStats(c)}</div>
 ${market(s, i)}
 <div class="rival-cards">${map(cards, ({ name, index }) => {
   const hint = esc(cardLines(name).join(" · "));
   return `<button type="button" class="band ${built.includes(name) ? "newest" : ""}" data-cmd="built:${i},${index}" aria-label="${hint}"><span aria-hidden="true">${cardFront(name)}</span></button>`;
 })}</div>
 ${board(c.wonder, c.wonder_side, c.board, c)}</aside>`;
}
// What a card in hand would do for you with the table as it stands.
function valueNow(s, n) {
  const o = s.outlook?.[n];
  if (!o) return "";
  const me = s.cities[s.me],
    rows = [];
  const name = (i) => (i === s.me ? "You" : esc(s.cities[i].name));
  if (o.ends)
    rows.push(
      `<div class="warning"><b>${warPoints(o.points)} VP</b><span>${esc(o.ends)} gives 7 VP only while she is your one Leader. A second Leader ends that.</span></div>`,
    );
  else if (o.counts || (o.points && !["blue", "green"].includes(s.cards[n].color)))
    rows.push(
      `<div>${[o.coins && medallion(o.coins, "gold"), o.points && medallion(o.points)].filter(Boolean).join("") || "Nothing yet"}${Object.keys(o.counts || {}).length > 1 ? `<span class="tally">${map(Object.entries(o.counts), ([i, k]) => `<span>${name(+i)} <b>${k}</b></span>`)}</span>` : ""}</div>`,
    );
  if (o.science[0] !== o.science[1])
    rows.push(
      `<div><span class="tally"><span>Science <b>${o.science[0]}</b> → <b>${o.science[1]}</b></span></span>${medallion(o.science[1] - o.science[0])}</div>`,
    );
  if (o.shields)
    rows.push(
      `<div class="wars"><span>You <b>${me.shields + o.shields}</b> ${piece("shield")}</span>${map([seatOn(s, "left"), seatOn(s, "right")].filter((i) => i !== mateOf(s, s.me)), (i) => `<span>${name(i)} ${conflictTag(s, i, o.shields)}</span>`)}</div>`,
    );
  return rows.length
    ? `<div class="for-you"><b>${s.cards[n].color === "white" ? "If you recruit now" : "If you build it now"}</b>${rows.join("")}</div>`
    : "";
}
const pointsGained = (n) => (n ? `<strong>${signed(n)} VP</strong>` : "");
// Starts from the symbols you can see on the cards and the Wonder, then adds each
// flexible effect with the points it brings. The server has already picked the best use.
function scienceSteps(d) {
  const own = { ...d.counts };
  const flexible = [
    ["Copied from neighbors", d.copied],
    ["Most common symbol", d.majority],
    ["Any symbol", d.free],
    ["Enheduanna", d.doubled && [d.doubled]],
  ].filter(([, symbols]) => symbols);
  for (const [, symbols] of flexible) for (const k of symbols) own[k]--;
  const [from, to] = d.swap || [];
  if (from) {
    own[from]++;
    own[to]--;
  }
  const worth = (n) =>
    Object.values(n).reduce((sum, x) => sum + x * x, 0) + Math.min(...Object.values(n)) * d.bonus;
  const now = { ...own };
  const gain = (change) => {
    const before = worth(now);
    change();
    return worth(now) - before;
  };
  const effects = flexible.map(([who, symbols]) => [
    who,
    symbols.length
      ? map(symbols, (k) => `+1 ${piece(k)} `)
      : "Nothing, because they have no green cards",
    gain(() => symbols.forEach((k) => now[k]++)),
  ]);
  if (d.swap)
    effects.push([
      "Aganice",
      from ? `1 ${piece(from)} counts as ${piece(to)}` : "No swap gives more points",
      gain(() => {
        if (!from) return;
        now[from]--;
        now[to]++;
      }),
    ]);
  return { own, sets: Math.min(...Object.values(own)), base: worth(own), effects };
}
function scienceLine(c) {
  const d = c.science_detail || c.science;
  if (!d?.counts) return "";
  const { own, sets, base, effects } = scienceSteps(d);
  const parts = Object.entries(own)
    .filter(([, n]) => n)
    .map(([k, n]) => `<span>${piece(k)} ${n}²</span>`);
  if (sets) parts.push(`<span>${count(sets, "set")} × ${d.bonus}</span>`);
  const notes = map(effects, ([who, note, gain]) => `<li><b>${who}</b> ${note} ${pointsGained(gain)}</li>`);
  return `<div class="science-line"><b>Science</b> ${parts.join(" + ") || "No symbols yet"} <strong>= ${base} VP</strong></div>${notes ? `<ul class="science-notes">${notes}<li><b>Total</b> <strong>${d.points} VP</strong></li></ul>` : ""}`;
}
// How a built card counts at this moment, for the ones that depend on others.
function countsNow(s, c, n) {
  const d = c.science_detail;
  if (!d) return "";
  const who = printFor(n).effects.some((e) => e.type === "science_copy") ? "Copied from neighbors" : n;
  const step = scienceSteps(d).effects.find(([name]) => name === who);
  return step
    ? factRow("Right now", `<span class="science-now">${step[1]} ${pointsGained(step[2])}</span>`)
    : "";
}
const categories = {
  military: "Military",
  treasury: "Treasury",
  debt: "Debt",
  wonders: "Wonder",
  civilian: "Civilian",
  commercial: "Commercial",
  guilds: "Guilds",
  science: "Science",
  leaders: "Leaders",
  cities: "Cities",
  fleet: "Fleet",
  naval: "Naval",
  islands: "Islands",
  babel: "Babel",
  edifices: "Edifice",
  total: "Total",
};
// Categories that only count with their expansion.
const optional = ["leaders", "cities", "fleet", "naval", "islands", "babel", "edifices"];
const guides = {
  military: "Victory tokens minus defeat tokens",
  treasury: "One point per three coins",
  debt: "Each debt token worth one coin subtracts one point",
  wonders: "Completed stages and buried Leaders",
  civilian: "Points on blue cards",
  commercial: "Endgame bonuses on yellow cards",
  guilds: "Guild bonuses, including copied guilds",
  science: "Squared counts of each symbol plus complete sets",
  leaders: "Bonuses from recruited and copied Leaders",
  cities: "Points from black cards",
  fleet: "Points on the blue track of your shipyard",
  naval: "Naval victory tokens minus defeat tokens",
  islands: "Points on the islands you found",
  babel: "2, 5 or 10 points for 1, 2 or 3 tiles you laid",
  edifices: "Rewards of the Edifices you joined, minus debt from failed ones",
  total:
    "Highest score wins. More coins break a tie. Equal scores and coins share the win. In teams, both partners’ points and coins are added.",
};
const myColumn = (c) =>
  typeof hub !== "undefined" && hub?.name === c.name ? "my-column" : "";
function categoryLabel(key) {
  return `<span class="score-key" data-category="${esc(key)}" title="${esc(guides[key])}">${esc(categories[key] || key)}</span>`;
}
function splitDebt(c, breakdown) {
  // Debt is already deducted from treasury by the scoring engine.
  return {
    ...breakdown,
    treasury: Math.floor(c.coins / 3),
    debt: -(c.debt || 0),
  };
}
function cityScores(c) {
  const scores = c.debt ? splitDebt(c, c.score_breakdown) : c.score_breakdown;
  const earned = Object.entries(scores).filter(
    ([key, value]) => key !== "total" && value,
  );
  if (!earned.length) return "";
  const most = Math.max(1, ...earned.map(([, value]) => value));
  return `<div class="city-points">${map(
    earned,
    ([key, value]) =>
      `<span style="--share:${Math.max(0, value) / most}">${categoryLabel(key)}<b>${value}</b></span>`,
  )}
    </div>`;
}
// A city in numbers. The cards and stages themselves are on the board above it.
function citySummary(c) {
  const science = Object.values(c.science_detail?.counts || c.science).some(Boolean) || c.science_wilds;
  const facts = [
    ["Coins", coinCount(c.coins)],
    debtOf(c) && ["Debt", `<span class="war-points loss">−${debtOf(c)}</span> VP at the end`],
    ["Shields", `${c.shields} ${piece("shield")}${c.diplomacy ? `${emblem("c37")} skips the next military conflict` : ""}`],
    ["Military tokens", c.tokens.length ? map(c.tokens, (v) => warPoints(v)) : "None yet"],
    ["Makes", resources(c)],
  ].filter(Boolean);
  return `<div class="city-summary">
 <section><h4>Points so far</h4>${cityScores(c) || "<p>No points yet.</p>"}</section>
 <section><h4>City</h4>${map(facts, ([label, value]) => factRow(label, value))}</section>
 ${science ? `<section><h4>Science</h4>${scienceTable(c)}</section>` : ""}</div>`;
}
// Each symbol squared, then the complete sets, then what flexible effects add.
function scienceTable(c, title = "Total") {
  const d = c.science_detail || c.science;
  const { own, sets, effects } = scienceSteps(d);
  const rows = Object.entries(own)
    .filter(([, n]) => n)
    .map(([k, n]) => factRow(piece(k).repeat(n), `${n} × ${n} <b>= ${n * n} VP</b>`));
  if (sets) rows.push(factRow(map(["compass", "gear", "tablet"], (k) => piece(k)), `${count(sets, "set")} × ${d.bonus} <b>= ${sets * d.bonus} VP</b>`));
  rows.push(...effects.map(([who, note, gain]) => factRow(who, `${note} ${pointsGained(gain)}`)));
  return `<div class="science-table">${rows.join("")}${factRow(title, `<strong>${d.points} VP</strong>`)}</div>`;
}
function scoreKeys(rows, keys) {
  return keys.includes("cities") || rows.some((c) => c.debt)
    ? keys.flatMap((k) => (k === "total" ? ["debt", "total"] : [k]))
    : keys;
}
function scoreTable(rows, keys) {
  keys = scoreKeys(rows, keys);
  if (keys.includes("debt")) {
    // The engine includes debt in treasury. Separate it once for display.
    rows = rows.map((c) => ({
      ...c,
      breakdown: splitDebt(c, c.breakdown),
    }));
  }
  const place = rowPlaces(rows),
    teams = rows[0].team == null ? "" : `<tr class="team-total"><th scope="row">Team</th>${map(teamsIn(rows), (pair) => `<td colspan="${pair.length}">${sideTotal(rows, pair[0]).points}<small>${sideTotal(rows, pair[0]).coins} coins</small></td>`)}</tr>`;
  return `<div class="scroll"><table class="score-sheet"><thead><tr><th>Category</th>${map(rows, (c, i) => `<th class="${myColumn(c)}">${place[i]}. ${esc(c.name)}<small>${c.wonder ? esc(cityName(c.wonder)) + " · " : ""}${c.coins} coins</small></th>`)}</tr></thead><tbody>${map(
    keys,
    (k) => {
      const best = Math.max(...rows.map((c) => c.breakdown[k]));
      return `<tr data-category="${esc(k)}"><th scope="row">${categoryLabel(k)}</th>${map(rows, (c) => `<td class="${myColumn(c)} ${c.breakdown[k] === best && best > 0 ? "row-best" : ""}">${c.breakdown[k]}</td>`)}</tr>`;
    },
  )}${teams}</tbody></table></div><p class="score-note">Shaded cells are the best in their row.</p>`;
}
function scoreGuide(rows, keys) {
  keys = scoreKeys(rows, keys);
  const paid = (c) => {
    const coins = Math.floor(c.coins / 3);
    return factRow("Coins", `${c.coins} ÷ 3 <b>= ${coins} VP</b>`) +
      (c.debt ? factRow("Debt", `${count(c.debt, "point")} lost <b>= −${c.debt} VP</b>`) : "");
  };
  return `<details class="score-guide"><summary>How the points add up</summary>
 <dl>${map(keys, (k) => `<dt>${categoryLabel(k)}</dt><dd>${guides[k]}</dd>`)}</dl>
 <h4>Coins and science, player by player</h4>
 <div class="worked">${map(rows, (c) => `<section><h5>${esc(c.name)}</h5>${paid(c)}${(c.science_detail || c.science)?.counts ? scienceTable(c, "Science") : ""}</section>`)}</div></details>`;
}
const cityRows = (s) =>
  s.cities.map((c, seat) => ({ ...c, seat, breakdown: c.score_breakdown, ...(s.teams ? { team: seat >> 1 } : {}) }));
// Every city by points, with the categories this game uses.
function scoreRows(s) {
  const rows = ranked(cityRows(s));
  const keys = Object.keys(rows[0].breakdown).filter(
    (k) =>
      !optional.includes(k) ||
      s.expansions.includes({ edifices: "edifice", fleet: "armada", naval: "armada", islands: "armada" }[k] || k) ||
      rows.some((c) => c.breakdown[k]),
  );
  return [rows, keys];
}
function scorePanel(s) {
  const [rows, keys] = scoreRows(s);
  modal(
    `<div class="score-panel"><h2>Points so far</h2><p>What everyone would score if the game ended now.</p>${scoreTable(rows, keys)}${scoreGuide(rows, keys)}</div>`,
  );
}
function standings(s) {
  const [rows, keys] = scoreRows(s);
  // Each side is one player, or two partners.
  const sides = (s.teams ? teamsIn(rows) : rows.map((c) => [c])).map((pair) => ({
    name: pair.map((c) => esc(c.name)).join(s.teams ? " and " : ""),
    ...sideTotal(rows, pair[0]),
  }));
  const best = sides[0],
    top = sides.filter((side) => side.coins === best.coins && side.points === best.points);
  return `<section class="final"><div class="bar"><div><h2>${top.map((side) => side.name).join(" & ")} ${top.length > 1 ? "tie" : s.teams ? "win" : "wins"}</h2>${top.length > 1 ? "Shared victory · equal points and coins" : sides[1].points === best.points ? "Won on coins · " + best.coins + " to " + sides[1].coins : ""}</div><div class="actions">${btn("Watch replay", "replayLog")}${btn("Save log", "saveLog")}${s.watching ? "" : s.me === 0 ? btn("Rematch", "rematch", "primary") : s.players[0].away ? "The host left. Create a new game to play again." : "Waiting for the host to start a rematch"}</div></div>${scoreTable(rows, keys)}${scoreGuide(rows, keys)}</section>`;
}
function savedScores(r) {
  if (!r.scores.every((p) => p.breakdown)) return "";
  const keys = Object.keys(r.scores[0].breakdown).filter(
    (k) =>
      !optional.includes(k) ||
      r.scores.some((p) => p.breakdown[k]),
  );
  return `<details><summary>Score by category</summary>${scoreTable(r.scores, keys)}${scoreGuide(r.scores, keys)}</details>`;
}
// Only for powers the rules make optional.
function skipButton(s) {
  const a = s.actions.find((a) => a.kind === "skip");
  const label = s.decision === "discard_build" ? "Build nothing" : "Don’t recruit · Keep your Leaders";
  return a ? btn(label, "pick:" + a.index, "skip", s.pick === a.index) : "";
}
const isSpecialDecision = (s) =>
  s.actions.length > 0 && !["draft", "recruit", "play", "last_card"].includes(s.decision);
// Which card or Wonder stage asks for this decision.
const causeText = (s) =>
  s.causes
    .map(({ seat, card, stage, fleet }) => {
      const what = fleet ? `${fleet} fleet` : stage ? `Wonder stage ${["", "I", "II", "III", "IV"][stage]}` : cardChip(s, card);
      return `${seat === s.me ? "Your" : esc(s.players[seat].name) + "’s"} ${what}`;
    })
    .join(" and ");
// Why you are asked, and whether you must choose.
function decisionNote(s) {
  const cause = causeText(s) || "An effect";
  const project = s.projects?.find((p) => p.age === s.age);
  const tooDear = s.reserve.filter((n) => !s.hand.includes(n));
  return {
    discard_build: `${cause} lets you build one discarded card for free.`,
    leader_build: `${cause} lets you recruit one more Leader now. You pay its cost.${tooDear.length ? ` You cannot afford ${tooDear.map(esc).join(", ")}.` : ""}`,
    entomb_leader: `${cause} makes you bury one of your Leaders. You lose its effect and score twice its cost.`,
    loss: `${cause} ${s.causes.length > 1 ? "make" : "makes"} you lose coins.`,
    victory: `${cause} makes you return one victory token.`,
    penalty: `${esc(project?.name || "The project")} failed and you have no pawn on it, so you must lose ${s.actions[0].tokens ? "two victory tokens" : "one of these cards"}.`,
    tile: "Keep one tile and pass the rest to the right. Later you can discard a card to lay a tile, which changes the rules for everyone.",
    fleet: "One of your fleets moves 1 space for free. Choose which one.",
    island: "You explored. Keep one of these islands. The rest go back.",
    naval: "One of your islands lets you stay out of this naval conflict.",
    copy_leader: `${cause} lets you copy a Leader of one of your neighbors.`,
    give: `${cause} makes you give up one of these Leaders. You then draw a new one.`,
    take: `${cause} lets you play one of these Leaders for free.`,
    stage: `${cause} lets you build a Wonder stage.`,
    war: `${cause} lets you decide how often everyone fights at the end of this Age.`,
  }[s.question || s.decision];
}
const answerButtons = (s) =>
  `<section class="settle"><h3>Choose one</h3>${map(s.actions, (a) => btn(s.pick === a.index ? `<em>✓ Chosen</em>${esc(a.label)}` : esc(a.label), "pick:" + a.index, "action", s.pick === a.index))}</section>`;
let lossPlan = {};
function lossChoice(s) {
  if (s.actions[0].tokens)
    return `<section class="settle"><h3>Which two tokens do you lose?</h3>${map(s.actions, (a) => btn(`Lose ${map(a.tokens, (v) => piece(v, v + " points"))}`, "pick:" + a.index, "action", s.pick === a.index))}</section>`;
  const button = (a, content, look) =>
    btn(s.pick === a.index ? `<em>✓ Chosen</em>${content}` : content, "pick:" + a.index, look, s.pick === a.index);
  if (s.decision === "victory")
    return `<section class="settle"><h3>Which token do you return?</h3>${map(s.actions, (a) => button(a, `Return ${piece(a.value)} +${a.value} VP`, "action"))}</section>`;
  // Coins first. The Cities rules also let you keep them and take debt instead.
  const ways = [...s.actions].sort((a, b) => a.debt - b.debt);
  const lost = ways[0].value + ways[0].debt;
  const wanted = lossPlan.step === s.step ? lossPlan.debt : s.actions.find((a) => a.index === s.pick)?.debt;
  const now = ways.find((a) => a.debt === wanted) || ways[0];
  const price = [now.value && `Pay ${coinCount(now.value)}`, now.debt && `${now.value ? "take" : "Take"} ${now.debt} debt`]
    .filter(Boolean)
    .join(" and ");
  // Every token is one coin you lose. A press changes it between a coin and a debt.
  const tokens = Array.from({ length: lost }, (_, k) => {
    const debt = k >= now.value,
      next = now.debt + (debt ? -1 : 1);
    return `<button type="button" class="${debt ? "owed" : "paid-coin"}" data-cmd="lossPlan:${next}" ${ways.some((a) => a.debt === next) ? "" : "disabled"} aria-label="${debt ? "1 debt. Pay 1 coin instead" : "1 coin. Take 1 debt instead"}">${debt ? "−1" : piece("coin", "")}</button>`;
  });
  return `<section class="settle loss">${ways.length > 1 ? `<div class="loss-tokens">${tokens.join("")}</div><p>Press a coin to take 1 debt instead.</p>` : ""}${button(now, `<b>${price}${now.debt ? ` (−${now.debt} VP)` : ""}</b>`, "action")}</section>`;
}
// -- The last turn and the log ------------------------------------------------
// A move reads the same in both: who, what, and what it cost.
const mySeat = (s) =>
  s.watching ? -1 : s.me ??
  s.players.findIndex((p) => typeof hub !== "undefined" && p.name === hub?.name);
const isYou = (s, i) => i === mySeat(s);
const logName = (s, i, you = "You") =>
  i === mySeat(s) ? you : esc(s.players[i].name);
const cardColor = (s, n) => (s.cards?.[n] || catalogData.cards[n] || catalogData.islands[n])?.color;
const cardChip = (s, n) =>
  `<span class="chip ${cardColor(s, n) || ""}">${esc(n)}</span>`;
const moveVerb = (e, m) =>
  m.said ||
  ({
    discard: "discarded a card",
    tower: "discarded a card to lay a tile",
    skip: e.decision === "discard_build" ? "built no discarded card" : "recruited no extra Leader",
    wonder: "built Wonder stage",
    loss: "paid",
    victory: "returned",
    penalty: "lost",
    copy_leader: "copied",
    entomb_leader: "buried",
  })[m.kind] ||
  (["recruit", "leader_build", "choice"].includes(e.decision) ? "recruited" : "built");
function moveObject(s, m) {
  if (m.kind === "wonder")
    return `<span class="chip stage">${["", "I", "II", "III", "IV"][m.stage]}</span>`;
  if (m.kind === "loss") return coinCount(m.value);
  if (m.kind === "victory") return piece(m.value, m.value + " points");
  if (m.tokens) return map(m.tokens, (v) => warPoints(v));
  return m.name ? cardChip(s, m.name) : "";
}
// A power that had nothing to choose from is skipped, so say why.
const unusedPower = (s, [i, power]) =>
  `${logName(s, i)} had ${{ discard_build: "no discarded card to build", leader_build: "no extra Leader to recruit", entomb_leader: "no Leader to bury", copy_leader: "no Leader to copy", give: "nobody to take a Leader from" }[power]}`;
// What everyone did last turn, in one line above your city.
function lastTurn(s) {
  const events = (s.journal || []).filter((e) => !["draft", "tile"].includes(e.decision));
  const last = events.at(-1);
  // An empty line keeps its place, so nothing moves once there is one.
  if (!last) return s.phase === "playing" ? '<div class="ledger none"></div>' : "";
  const same = events.filter((e) => e.age === last.age && e.turn === last.turn);
  const n = s.players.length;
  const row = (i) => {
    const moves = same.flatMap((e) =>
      e.moves.filter((m) => m.seat === i).map((m) => [e, m]),
    );
    return moves.length
      ? `<span class="did ${i === s.me ? "mine" : ""}">${avatar(s.players[i].avatar ?? i)}${map(moves, ([e, m]) => ({ discard: "<span>discarded</span>", tower: "tile", skip: e.decision === "discard_build" ? "built nothing" : "no extra Leader" }[m.kind] || moveObject(s, m)) + (m.join ? pawn(last.age, true) : "") + (m.sail ? ship(m.sail) : ""))}</span>`
      : "";
  };
  const trades = same
    .flatMap((e) => e.trades)
    .filter(([from, to]) => [from, to].includes(s.me))
    .map(
      ([from, to, k]) =>
        `<span class="receipt">${s.watching ? `${esc(s.players[from].name)} paid ${esc(s.players[to].name)}` : from === s.me ? `You paid ${esc(s.players[to].name)}` : `${esc(s.players[from].name)} paid you`} ${coinCount(k)}</span>`,
    );
  const wars = map(
    same.flatMap((e) => e.conflicts),
    (b) =>
      `<span class="battle-report"><b>Age ${names[b.age]} military conflict</b>${map(b.tokens, (list, i) => `<span>${logName(s, i)} ${list.length ? map(list, (v) => warPoints(v)) : b.active.includes(i) ? "tied" : "no conflict"}</span>`)}</span>`,
  );
  const projects = map(
    same.flatMap((e) => e.edifices || []),
    (e) => `<span class="receipt">${esc(e.name)} ${e.kind === "built" ? "is built" : "failed"}</span>`,
  );
  const tower = map(
    same.flatMap((e) => e.tower || []),
    ([i, n]) => `<span class="receipt">${logName(s, i)} laid ${tileLine(n)}</span>`,
  );
  const sea = map(
    same.flatMap((e) => e.naval || []),
    (b) => `<span class="battle-report"><b>Age ${names[b.age]} naval conflict</b>${map(b.tokens, (list, i) => (list.length ? `<span>${logName(s, i)} ${map(list, (v) => warPoints(v))}</span>` : ""))}</span>`,
  );
  const unused = map(
    same.flatMap((e) => e.unused || []).filter(([i]) => i === s.me),
    (u) => `<span class="receipt">${unusedPower(s, u)}</span>`,
  );
  return `<div class="ledger" role="status"><button type="button" class="last-turn" data-cmd="history" aria-label="Last turn. Open the log"><b>Last turn</b>${map(Array.from({ length: n }), (_, k) => row((s.me + k) % n))}</button><div class="receipts">${trades.join("")}${wars}${sea}${projects}${tower}${unused}</div></div>`;
}
// One line of the log: the choice first, then what it cost and what it gave.
function logMove(s, e, m) {
  const change = e.changes.find((c) => c.seat === m.seat) || {};
  const paid = e.trades.filter(([from, , k]) => from === m.seat && k);
  const costs = [
    ...paid.map(([, to, k]) => `${coinCount(k)} to ${logName(s, to, "you")}`),
    ...(m.bank ? [`${coinCount(m.bank)} to the bank`] : []),
    ...(m.join ? [`${coinCount(m.join.cost)} to join ${esc(m.join.name)}`] : []),
  ];
  const free = m.chain
    ? `free because of ${esc(m.chain)}`
    : e.decision === "discard_build"
      ? "free from the discard pile"
      : m.kind === "free" || m.ability
        ? "free with an ability"
        : m.kind === "build"
          ? "free"
          : "";
  const how = costs.length
    ? "Paid " + costs.join(" and ")
    : free && free[0].toUpperCase() + free.slice(1);
  const gains = m.effects?.length
    ? map(m.effects, (l) =>
        isResource(l) ? l.split(" / ").map(stageSymbols).join("/") : effectLine(l, m.kind === "wonder" ? undefined : m.name),
      )
    : "";
  const extra = m.sail ? `and moved a fleet` : m.kind === "discard" ? `for ${coinCount(3)}` : "";
  const covered = e.covered?.includes(m.seat) ? " <em>bot played</em>" : "";
  const late = e.timeout.includes(m.seat) ? " <em>ran out of time</em>" : "";
  return `<div class="move ${m.seat === mySeat(s) ? "mine" : ""}">${avatar(s.players[m.seat].avatar ?? m.seat)}<div>
 <p><b>${logName(s, m.seat)}</b> ${moveVerb(e, m)} ${moveObject(s, m)} ${extra}${m.freeze ? "and froze the hands, so nobody passed" : ""}${m.join ? ` ${pawn(e.age, true)}` : ""}${covered}${late}</p>
 ${gains || how ? `<p class="gains">${gains}${how ? `<span class="paid">${how}</span>` : ""}</p>` : ""}</div>
 ${change.balance == null ? "" : `<span class="after" title="Coins after this turn">${coinCount(change.balance)}</span>`}</div>`;
}
// Effects on someone's purse or tokens beyond their own move.
function logChange(s, e, d) {
  const sold = e.trades.filter(([, to, k]) => to === d.seat && k);
  const moved = e.moves.find((m) => m.seat === d.seat);
  // The 3 coins for a sold card are already on its line.
  const income = (d.income || 0) - (moved?.kind === "discard" && !moved.sail ? 3 : 0);
  const bits = [
    ...sold.map(([from, , k]) => `${coinCount(k)} from ${logName(s, from, "you")}`),
    ...(income > 0 ? [`${coinCount(income)} from effects`] : []),
    ...(d.gained ? [map(d.gained, (v) => `${warPoints(v)} war VP`)] : []),
    ...(d.diplomacy > 0 ? [emblem("c37") + " diplomacy"] : []),
  ];
  const lost = [
    ...(income < 0 ? [coinCount(-income)] : []),
    ...(d.returned ? [map(d.returned, (v) => warPoints(v))] : []),
    ...(d.debt ? [`${d.debt} debt`] : []),
  ];
  if (!bits.length && !lost.length) return "";
  return `<div class="log-change ${d.seat === mySeat(s) ? "mine" : ""}"><b>${logName(s, d.seat)}</b> ${[bits.length && "received " + bits.join(", "), lost.length && (d.debt && !d.returned && income >= 0 ? "took " : "lost ") + lost.join(", ")].filter(Boolean).join(" and ")}</div>`;
}
function logConflict(s, b, only) {
  const seats = b.active;
  const pairs = seats.length < 2 ? [] : seats.length === 2 ? [seats[0]] : seats;
  const prize = 2 * b.age - 1;
  const rows = (b.fronts || pairs.map((i, k) => [i, seats[(k + 1) % seats.length]]))
    .concat(b.boardings || [])
    .filter((pair) => !only || pair.some((i) => only.includes(i)))
    .map(([i, j, tokens = 1]) => {
      const won = tokens * prize;
      if (b.shields[j] > b.shields[i]) [i, j] = [j, i];
      const side = (k, you) =>
        `<span>${logName(s, k, you)} <b>${b.shields[k]}</b> ${piece("shield")}</span>`;
      return b.shields[i] === b.shields[j]
        ? `<div>${side(i)}<i>drew with</i>${side(j, "you")}</div>`
        : `<div>${side(i)}${warPoints(won, `Wins ${won} VP`)}<i>beat</i>${side(j, "you")}${warPoints(-tokens, `Loses ${tokens} VP`)}</div>`;
    });
  const peace = s.players.flatMap((_, i) => (seats.includes(i) ? [] : [logName(s, i)]));
  return `<div class="log-war"><h4>Military conflict at the end of Age ${names[b.age]}</h4>${rows.join("") || "<div>Nobody had anyone to fight.</div>"}${peace.length ? `<div>${peace.join(", ")} ${b.fronts ? "used" : "stayed out with"} diplomacy.</div>` : ""}</div>`;
}
function logEvent(s, e, only) {
  const show = (i) => !only || only.includes(i);
  const moves =
    e.decision === "draft"
      ? `<p>Everyone kept one Leader in secret${e.turn < 4 ? ` and passed the rest to the ${s.draft_direction}` : ""}.</p>`
      : e.decision === "tile"
        ? `<p>Everyone kept one Babel tile in secret and passed the rest to the right.${e.turn === 2 ? " The last tile is theirs too." : ""}</p>`
        : map(
          e.moves.filter((m) => show(m.seat)),
          (m) => logMove(s, e, m),
        );
  const changes = map(
    e.changes.filter((d) => show(d.seat)),
    (d) => logChange(s, e, d),
  );
  const added =
    e.pile_delta -
    e.moves.filter(
      (m) =>
        (["discard", "tower"].includes(m.kind) &&
          !["recruit", "leader_build"].includes(e.decision)) ||
        (m.kind === "penalty" && m.name),
    ).length -
    (e.edifices || [])
      .flatMap((p) => p.penalties || [])
      .filter((p) => p.card).length;
  return `<section class="turn"><h4>${eventTitle(e)}</h4>${moves}${changes}
 ${map(e.edifices || [], (p) => projectEvent(s, p))}
 ${e.tower ? towerEvent(s, e.tower) : ""}
 ${seaEvents(s, e, show)}
 ${map((e.unused || []).filter(([i]) => show(i)), (u) => `<p class="paid">${unusedPower(s, u)}.</p>`)}
 ${added > 0 ? `<p class="paid">${count(added, "unplayed card")} went to the discard pile.</p>` : ""}
 ${map(e.conflicts, (b) => logConflict(s, b, only))}</section>`;
}
let archivedLog;
function historyPanel(s) {
  const log = $("#game-log");
  log.hidden = !log.hidden;
  if (log.hidden) return;
  $("#chat").hidden = true;
  renderLog(s, "all");
  log.querySelector('[data-cmd="logClose"]').focus({ preventScroll: true });
}
const logViews = { all: "Everyone", near: "Neighbors", me: "Only you" };
function renderLog(s, filter, who) {
  const log = $("#game-log"),
    age = filter ?? log.dataset.age ?? "all",
    view = who ?? log.dataset.who ?? "all",
    me = mySeat(s),
    n = s.players.length;
  const list = log.querySelector(".log-entries");
  const bottom =
    !list ||
    filter ||
    who ||
    list.scrollHeight - list.scrollTop - list.clientHeight < 32;
  const top = list?.scrollTop || 0;
  log.dataset.age = age;
  log.dataset.who = view;
  const only =
    me < 0 || view === "all"
      ? null
      : view === "me"
        ? [me]
        : [me, (me + 1) % n, (me + n - 1) % n];
  const show = (k) => age === "all" || Number(age) === k;
  const entries = s.journal.filter((e) => show(e.age));
  const person = (i, text) =>
    `<div class="move ${i === me ? "mine" : ""}">${avatar(s.players[i].avatar ?? i)}<div><p><b>${logName(s, i)}</b> ${text}</p></div>`;
  const setup =
    age === "all"
      ? `<section class="turn"><h4>Setup</h4>${map(s.cities, (c, i) => (only && !only.includes(i) ? "" : person(i, `${esc(cityName(c.wonder))} · ${day(c.wonder_side)}`) + `<span class="after">${coinCount(s.opening[i])}</span></div>`))}</section>`
      : "";
  const rows = cityRows(s);
  const finish =
    s.phase === "finished" && show(3)
      ? `<section class="turn"><h4>Final scores</h4>${map(ranked(rows), (c) => person(c.seat, `${c.score_breakdown.total} points${s.teams ? ` · ${sideTotal(rows, c).points} as a team` : ""}`) + `<span class="after">${coinCount(c.coins)}</span></div>${c.stages ? `<details><summary>Final city</summary>${cityScores(c)}<p>Stages · ${c.stages.join(", ") || "None"}</p>${c.cards.map((name) => cardChip(s, name)).join(" ")}</details>` : ""}`)}</section>`
      : "";
  const html = setup + map(entries, (e) => logEvent(s, e, only)) + finish;
  log.innerHTML = `<div class="bar"><h3>Game log</h3>${btn("Replay", "replayLog")}${btn("Save", "saveLog")}<button data-cmd="logClose" aria-label="Close log">×</button></div>
 <div class="log-tabs">${map(["all", "1", "2", "3"], (k) => btn(k === "all" ? "All" : "Age " + names[k], "logAge:" + k, k === age ? "primary" : ""))}</div>
 ${me < 0 ? "" : `<div class="log-tabs who">${map(Object.entries(logViews), ([k, label]) => btn(label, "logWho:" + k, k === view ? "primary" : ""))}</div>`}
 <div class="log-entries" tabindex="0" role="log">${html || "<p>This Age hasn’t started yet.</p>"}</div>
 ${s.phase === "finished" ? "" : `<div class="log-status">${waitingLine(s)}</div>`}`;
  const next = log.querySelector(".log-entries");
  next.scrollTop = bottom ? next.scrollHeight : top;
}
// Who still has to choose, so nobody wonders why nothing moves.
function waitingLine(s) {
  const open = s.acting.filter(
    (i) => !s.locked.includes(i) && !automatic(s.players[i]),
  );
  return open.length
    ? "Waiting for " + open.map((i) => (i === s.me ? "you" : esc(s.players[i].name))).join(", ")
    : "Everyone has chosen";
}
function effects(s, prev) {
  if (
    !prev ||
    s.code !== prev.code ||
    s.round !== prev.round ||
    !(s.step > prev.step)
  )
    return;
  const events = s.events?.filter((e) => e.step > prev.step) || [];
  const battle = events.some((e) => e.conflicts.length),
    trade = events.some((e) => e.trades.length);
  playEffect(battle ? "shield" : trade ? "trade" : "place");
  const recruit = s.cities[s.me].cards.find((n) => leaderLines[n] && !prev.cities?.[s.me].cards.includes(n));
  if (recruit && sound.on && sound.voices && !s.watching) speak(recruit);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const pop = (el, dy) =>
    el?.animate(
      [
        { opacity: 0.3, transform: `translateY(${dy}px) scale(.82)` },
        { opacity: 1, transform: "none" },
      ],
      { duration: 450, easing: "ease-out" },
    );
  if (trade)
    main.querySelectorAll(".receipt .piece").forEach((el) => pop(el, -15));
  if (battle)
    main
      .querySelectorAll(".battle-report .war-points,.battle-token")
      .forEach((el) => pop(el, -18));
  s.cities.forEach((c, i) => {
    const before = prev.cities?.[i];
    if (
      before?.stages_built < c.stages_built ||
      before?.cards.length < c.cards.length
    )
      pop(main.querySelector(`[data-cmd="city:${i}"] .mini-piles`), 6);
    if (i === s.me && before?.stages_built < c.stages_built)
      main
        .querySelectorAll(".stage-slot.complete .buried")
        .forEach((el) => pop(el, -20));
  });
}

// Reserve space for the actual hand after wrapping, ledger, and player rows.
// On very small screens preserve legibility and allow page scrolling.
// Matches the screens phone.css lays out: upright phones and phones on their side.
const phoneScreen =
  "(max-width: 660px), (max-height: 500px) and (pointer: coarse)";
// The width of a card for each window size, so that the board stays the same all game.
const boardSizes = {};
function fitBoard() {
  const board = main.querySelector(":scope > .tableau"),
    hand = main.querySelector(":scope > .hand");
  if (!board || !hand) return;
  board.style.removeProperty("--card-width");
  main.classList.remove("pinned", "docked");
  const asked = main.querySelector(":scope > .why");
  if (matchMedia(phoneScreen).matches && page === "playing" && !asked) {
    // The whole hand stays at the bottom of the screen while the table scrolls.
    main.classList.add("docked");
    main.style.setProperty("--hand", hand.offsetHeight + "px");
    return;
  }
  if (innerWidth < 801) return;
  const cols = Number(board.style.getPropertyValue("--cols")),
    key = [innerWidth, innerHeight, state?.code, cols].join();
  if (!asked) {
    const height = board.offsetHeight,
      others = [...main.children].filter((e) => e !== board && e.offsetHeight),
      margins = (e) => parseFloat(getComputedStyle(e).marginTop) + parseFloat(getComputedStyle(e).marginBottom),
      room = innerHeight - 24 - others.reduce((sum, e) => sum + e.offsetHeight + margins(e), 0),
      width = Math.floor(((board.offsetWidth / cols) * room) / height);
    boardSizes[key] = Math.max(54, Math.min(width, boardSizes[key] ?? 146));
  }
  if (boardSizes[key]) board.style.setProperty("--card-width", boardSizes[key] + "px");
  if (asked) return;
  // A crowded table can still be too tall, so keep the hand and its prices in view.
  main.classList.toggle("pinned", hand.getBoundingClientRect().bottom + scrollY > innerHeight);
  // Measured last, because a pinned hand has other margins.
  main.style.setProperty("--hand", hand.offsetHeight + "px");
}
window.addEventListener("resize", fitBoard);
window.addEventListener("load", fitBoard);
