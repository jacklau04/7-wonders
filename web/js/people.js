// People: portraits, profiles, the leaderboard and credits.
// Table feedback uses only the public city and the current seat's choices.
// A number is a painted Leader. Anything else is the address of a player's own photo.
const portraitStyle = (index) =>
  typeof index === "string"
    ? `background-image:url(${esc(/^data:/.test(index) ? index : "/photo/" + index)});background-size:cover`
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
// The people who built this game, with the picture from their account here.
const makers = [
  { name: "Jack Lau", links: { linkedin: "jacktlau", x: "itsjacklau", instagram: "jacklau2916" } },
  { name: "Elaine Lau", links: { linkedin: "yunglau", github: "yunglau" } },
  { name: "Smart Choi", links: { instagram: "awong13375" } },
];
let makerAccounts = [];
async function creditsPictures() {
  if (!makerAccounts.length) return;
  const { portraits = {} } = await post({ op: "portraits", names: makerAccounts }).catch(() => ({}));
  makerAccounts.forEach((account, i) => {
    const place = main.querySelectorAll(".credits li > i")[i];
    if (place && account in portraits) place.outerHTML = avatar(portraits[account]);
  });
}
function creditsPage() {
  const initials = (name) => name.split(" ").map((word) => word[0]).join("");
  return `<section class="credits"><ul>${map(makers, (m) => `<li><i aria-hidden="true">${initials(m.name)}</i><h2>${m.name}</h2>${socialLinks(m.links, m.name, true)}</li>`)}</ul>
 <p class="credits-note">7 Wonders was designed by Antoine Bauza and is published by Repos Production. This is a fan project, and they have no part in it.</p></section>`;
}
const ordinal = (n) =>
  n + (n % 100 > 10 && n % 100 < 14 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
// Which games a leaderboard counts: every one, or the ranked ones of one mode.
let counting = "every";
const agentBadge = '<b class="kind-badge agent">Agent</b>';
// Players in order of rating, with their latest change and places.
const medal = (place) => (place < 4 ? `<b class="place-medal place-medal-${place}">${place}</b>` : place);
// Both leaderboards explain their rating in the same three steps.
const ratingGuide = (steps) => `<section class="train"><h2>How the rating works</h2>
 <ol class="train-tiles">${map(steps, ([title, text], i) => `<li><b class="step-number">${i + 1}</b><h3>${title}</h3><p>${text}</p></li>`)}</ol></section>`;
// Where someone stands and what comes next: a few facts in one bar, the same on both leaderboards.
const standing = (facts) => `<dl class="standing">${map(facts, ([label, value, note]) => `<div><dt>${label}</dt><dd><b>${value}</b>${note ? `<small>${note}</small>` : ""}</dd></div>`)}</dl>`;
function myStanding(rows) {
  const i = rows.findIndex((r) => r.name === hub.name);
  if (i < 0) return standing([["Your place", "No rating yet", counting !== "every" ? `Finish one ranked game with ${rankedModes[counting].toLowerCase()} to get a rating` : "Finish one game with other people or bots in a room"]]);
  const me = rows[i], above = rows[i - 1], below = rows[1];
  return standing([
    ["Your place", ordinal(i + 1), `of ${rows.length}`],
    ["Your rating", me.rating, me.change ? `${signed(me.change)} in the last game` : ""],
    above ? ["Next to pass", esc(above.name), above.rating > me.rating ? `${count(above.rating - me.rating, "point")} ahead of you` : "Level with you"]
      : below ? ["Your lead", count(me.rating - below.rating, "point"), `over ${esc(below.name)}`] : ["Your lead", "–", "No one else has a rating yet"],
  ]);
}
const humanGuide = () => ratingGuide([
   counting !== "every"
     ? ["Ranked games only", `These ratings count ranked games with ${rankedModes[counting].toLowerCase()}. They all have the same rules: ${rankedText}.`]
     : ["Every game counts", "Normal and ranked games, with any expansions and house rules. Practice does not count, and neither does a siege, where everyone wins or loses together."],
   ["Place and points", "This is an Elo rating, as in chess, and everyone starts at 1500. A third is who finished ahead, a third is by how many points, and a third is how your score compares with what players of your rating score in such a game. Beating a stronger player earns more."],
   ["Bots are the scale", "The ratings of bots never change: Expert 2000, Hard 1640, Medium 1450 and Easy 980. Their scores are the reference for yours. See Scores."],
 ]);
// People have places here. An agent's account stays in the list to compare with, and has its place under Agents.
function leaderboard(all) {
  return `${myStanding(all.filter((r) => hub.agent || !r.agent))}${ranksTable(all, "Human", (r) => !r.agent)}
 ${humanGuide()}`;
}
function ranksTable(all, title, placed) {
  let last = 0;
  const place = ([p, of, vp]) =>
    `<li class="place-${p}" title="${ordinal(p)} of ${of} · ${vp} points">${ordinal(p)}<small>of ${of}</small></li>`;
  const row = (r) => `<tr class="${r.name === hub.name ? "me" : placed(r) ? "" : "built-in"}">
 <td>${placed(r) ? medal(++last) : icon("train")}</td><th scope="row"><div>${avatar(r.avatar)}<span>${esc(r.name)}${r.agent && title !== "Agent" ? " " + agentBadge : ""}<small>${count(r.games, "game")}</small></span>${socialLinks(r.links, r.name)}</div></th>
 <td class="rating">${r.rating}${r.change ? `<small class="${r.change > 0 ? "up" : "down"}" title="Change in the last game">${signed(r.change)}</small>` : ""}</td>
 <td><ol>${map(r.recent, place)}</ol></td><td>${r.wins}</td><td>${r.average}</td><td>${r.best}</td></tr>`;
  return `<div class="scroll"><table class="ranks"><thead><tr><th>#</th><th>${title}</th><th>Rating</th><th>Recent results</th><th>Wins</th><th>Average VP</th><th>Best score</th></tr></thead><tbody>${map(all, row)}</tbody></table></div>`;
}
function profileCard() {
  const mine = hub.records.flatMap((r) => r.scores.filter((p) => p.name === hub.name));
  const wins = mine.filter((p) => p.won).length;
  const number = (value, label) => `<span><b>${value}</b>${label}</span>`;
  return `<section class="profile-card">${avatar(hub.avatar)}
 <div><h3>${esc(hub.name)}${hub.agent ? " " + agentBadge : ""}</h3><div class="profile-numbers">${number(hub.leaders.find((r) => r.name === hub.name)?.rating ?? "–", "Rating")}${number(mine.length, "Games")}${number(wins, "Wins")}${number(mine.length ? Math.round((100 * wins) / mine.length) + "%" : "–", "Win rate")}${number(mine.length ? Math.max(...mine.map((p) => p.vp)) : "–", "Best score")}</div>${socialLinks(hub.links, hub.name, true)}</div>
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
 <fieldset class="who"><legend>Who plays with this account?</legend><div>${accountKinds(!!hub.agent)}</div></fieldset>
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
    api("profile", { name: form.elements.name.value, links, agent: form.elements.agent.value === "yes", ...(photo ? { photo } : { avatar: choice }) });
  };
}
function changePassword() {
  const field = (name, label, complete) =>
    `<label>${label}<input name="${name}" type="password" autocomplete="${complete}" required maxlength="128"></label>`;
  modal(
    `<h2>Change password</h2><form id="new-password"><input hidden name="username" autocomplete="username" value="${esc(hub.name)}">${field("current", "Current password", "current-password")}${field("password", "New password, at least 8 characters", "new-password")}<div class="error" role="alert"></div><button class="primary">Change password</button></form>`,
  );
  $("#new-password").onsubmit = (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    api("password", {
      current: fd.get("current"),
      password: fd.get("password"),
    });
  };
}
