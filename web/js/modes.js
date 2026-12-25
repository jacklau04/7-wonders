// Tips for a first game, the end of an Age, the story after a game, and the ways to play that this site adds.
const remember = {
  get(key) {
    try {
      return JSON.parse(localStorage.getItem(key));
    } catch {
      return null;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {} // a private window forgets
  },
};
const houseRules = {
  quick: ["Quick game", "Ends after Age II"],
  ambitions: ["Secret ambitions", "A private goal for 6 points"],
  decrees: ["Age decrees", "One extra rule in Ages II and III"],
  siege: ["Siege", "Everyone against an empire"],
};
const ruleNames = (list) => list.map((v) => houseRules[v][0]).join(", ");
const clash = { quick: ["edifice", "babel", "armada"], siege: ["cities", "babel", "armada"] };

// -- Tips ---------------------------------------------------------------------
// Each one waits for the first turn on which it helps. One at a time, and never twice.
const tips = {
  turn: (s) =>
    s.age === 1 && s.turn === 1 &&
    "<b>How a turn works.</b> Everyone picks one card at the same time, then passes the rest on. The label under a card shows its price, or in red what you still need. Select a card to see what it does.",
  ambition: (s) => s.ambition && `<b>You have a secret ambition.</b> ${esc(s.ambition.text)} by the end for ${s.ambition.points} points. Nobody else sees it.`,
  siege: (s) =>
    s.siege && "<b>You win or lose together.</b> At the end of each Age every city needs enough shields. Half of each neighbor’s shields help you too. A city that falls costs the table a wall.",
  trade: (s) =>
    Object.values(s.hints || {}).some((h) => h.left || h.right) &&
    "<b>You can trade.</b> A card marked Trade needs something a neighbor makes. You pay them, they cannot refuse, and they keep using it.",
  stage: (s) =>
    s.actions.some((a) => a.kind === "wonder") &&
    "<b>You can build a Wonder stage.</b> Select any card and choose the stage. The card goes face down, so use one you do not need, or one your neighbor wants.",
  chain: (s) =>
    Object.values(s.hints || {}).some((h) => h.reason === "chain") &&
    "<b>A card is free.</b> The label ⛓ means that a card you built earlier pays for this one.",
  science: (s) =>
    s.hand.some((n) => s.cards[n].color === "green") && s.cities[s.me].cards.some((n) => s.cards[n].color === "green") &&
    "<b>Science grows fast.</b> Two equal symbols score 4 points and three score 9. A set of three different ones adds 7.",
  conflict: (s) => {
    if (s.siege || s.turn < handSize(s.expansions) - 2) return false;
    const mine = s.cities[s.me].shields;
    const others = ["left", "right"].map((side) => seatOn(s, side)).map((i) => `${esc(s.cities[i].name)} ${s.cities[i].shields}`);
    return `<b>A conflict is near.</b> When this Age ends you compare shields with both neighbors. You have ${mine}, ${others.join(" and ")}.`;
  },
  decree: (s) => {
    const next = s.decrees?.find((d) => d.age === s.age + 1);
    return next && s.turn > 1 && `<b>The next Age has its own rule.</b> ${esc(next.name)}: ${esc(next.text)}.`;
  },
  guild: (s) =>
    s.age === 3 && s.hand.some((n) => s.cards[n].color === "purple") &&
    "<b>Purple cards are guilds.</b> They score for what you and your neighbors built. Select one to see what it is worth now.",
};
let shownTip = null;
// The keys of the tips you have seen, or null when they are off.
function seenTips() {
  const saved = remember.get("tips");
  if (saved === false) return null;
  return saved ?? [];
}
function markSeen() {
  remember.set("tips", [...(seenTips() || []), shownTip.key]);
  shownTip = null;
}
function tipFor(s) {
  if (s.watching || s.decision !== "play" || !s.hand.length || s.pick != null) return "";
  const here = `${s.code}.${s.round}.${s.step}`;
  if (shownTip && shownTip.here !== here) markSeen();
  const seen = seenTips();
  if (!seen) return "";
  const key = shownTip?.key || Object.keys(tips).find((k) => !seen.includes(k) && tips[k](s));
  const text = key && tips[key](s);
  if (!text) return "";
  shownTip = { key, here };
  return `<div class="tip"><span>${text}</span><span class="tip-buttons">${btn("No more tips", "tipsOff", "link")}${btn("Got it", "tip")}</span></div>`;
}
function dismissTip(all) {
  if (all) {
    shownTip = null;
    remember.set("tips", false);
  } else if (shownTip) markSeen();
}
function restartTips() {
  shownTip = null;
  remember.set("tips", []);
  notify("Tips will show again in your next game.");
}

// -- Why the coach may like a move -----------------------------------------------
// The network cannot explain itself. These are facts about the table that speak for the move.
function coachReasons(s, move) {
  const me = s.cities[s.me], card = s.cards[move.name], out = [];
  const gain = s.outlook[move.name] || {};
  const next = seatOn(s, s.age === 2 ? "right" : "left");
  const wants = (i, color, n) => s.cities[i].cards.filter((c) => s.cards[c].color === color).length >= n;
  if (["build", "free"].includes(move.kind)) {
    if (gain.points > 0) out.push(`Adds ${count(gain.points, "point")} now.`);
    if (gain.coins) out.push(`Gives you ${count(gain.coins, "coin")}.`);
    if (gain.shields)
      for (const side of ["left", "right"]) {
        const i = seatOn(s, side);
        const [before, after] = [conflictWith(s, i), conflictWith(s, i, gain.shields)];
        if (before.state !== after.state && after.state !== "peace")
          out.push(`${after.state === "win" ? "Puts you ahead of" : "Draws you level with"} ${esc(s.cities[i].name)}, ${count(me.shields + gain.shields, "shield")} to ${s.cities[i].shields}.`);
      }
    if (["brown", "grey"].includes(card.color)) {
      const stage = me.board.stages.find((st) => !st.built);
      const makes = card.text.join(" ").toLowerCase();
      const needed = stage && ["wood", "stone", "clay", "ore", "glass", "loom", "papyrus"].filter((r) => stageCost(stage).toLowerCase().includes(r) && makes.includes(r));
      out.push(needed?.length ? `Makes ${needed.join(" and ")}, which your next Wonder stage needs.` : "You can use its resources every turn from now on.");
    }
    const free = card.text.find((l) => l.startsWith("Unlocks "));
    if (free && s.age < s.last_age) out.push(`Makes ${esc(free.slice(8))} free later.`);
  }
  if (move.kind === "wonder") {
    const stage = me.board.stages[move.stage - 1];
    if (stage) out.push(`Stage ${move.stage} gives ${esc(stageText(stage)[1])}.`);
  }
  if (s.turn < handSize(s.expansions) - 1 && next !== mateOf(s, s.me)) {
    if (card?.color === "green" && wants(next, "green", 2)) out.push(`Keeps it from ${esc(s.cities[next].name)}, who gets this hand next and collects science.`);
    if (card?.color === "red" && wants(next, "red", 2)) out.push(`Keeps it from ${esc(s.cities[next].name)}, who gets this hand next and is arming.`);
  }
  return out.slice(0, 3);
}

// -- The end of an Age --------------------------------------------------------------
let recapTimer;
function ageRecap(s, previous) {
  if (!previous || previous.code !== s.code || previous.round !== s.round || s.phase !== "playing" || !(s.age > previous.age) || !previous.age) return;
  const age = previous.age,
    events = s.journal.filter((e) => e.age === age),
    last = events.at(-1);
  if (!last) return;
  const before = s.journal.filter((e) => e.age < age).at(-1)?.points,
    fights = events.flatMap((e) => e.conflicts),
    siege = s.siege?.past.find((a) => a.age === age),
    decree = s.decrees?.find((d) => d.age === s.age);
  const rows = s.cities
    .map((c, i) => ({ i, points: last.points[i], gain: last.points[i] - (before?.[i] ?? 1), tokens: fights.flatMap((f) => f.tokens[i]) }))
    .sort((a, b) => b.points - a.points);
  const result = ({ i, tokens }) =>
    siege
      ? `<span class="duel ${siege.held[i] ? "win" : "lose"}">${siege.held[i] ? "Held" : "Fell"} <small>${siege.defense[i]} of ${siege.strength}</small></span>`
      : tokens.length ? map(tokens, (v) => warPoints(v)) : "<small>No tokens</small>";
  modal(`<div class="recap"><h2>Age ${names[age]} is over</h2>
 <table><thead><tr><th>Player</th><th>${siege ? "Siege" : "Conflicts"}</th><th>This Age</th><th>Points</th></tr></thead><tbody>${map(rows, (r) => `<tr class="${isYou(s, r.i) ? "mine" : ""}"><th scope="row">${avatar(s.players[r.i].avatar ?? r.i)}${logName(s, r.i)}</th><td>${result(r)}</td><td>${signed(r.gain) || "0"}</td><td><b>${r.points}</b></td></tr>`)}</tbody></table>
 ${siege ? `<p>${count(siege.walls, "wall")} left. The table loses when none stand.</p>` : ""}
 ${decree ? `<p><b>Decree for Age ${names[s.age]}: ${esc(decree.name)}.</b> ${esc(decree.text)}.</p>` : ""}
 <div class="actions">${btn(`Start Age ${names[s.age]}`, "closePanel", "primary")}</div></div>`);
  $(".recap .primary").focus();
  // It leaves by itself, unless you are reading: any movement or key keeps it open.
  clearTimeout(recapTimer);
  recapTimer = setTimeout(() => $(".recap") && dialog.close(), 8000);
  for (const event of ["pointermove", "pointerdown", "keydown"])
    $(".recap").addEventListener(event, () => clearTimeout(recapTimer), { once: true });
}

// -- The story of a finished game ---------------------------------------------------
function storyOf(s) {
  const steps = (s.journal || []).filter((e) => e.points);
  if (steps.length < 3) return null;
  const rows = ranked(cityRows(s)),
    winner = rows[0].seat;
  const leads = (e, i) => e.points.every((v, j) => j === i || v < e.points[i]);
  const when = (e) => `Age ${names[e.age]}, turn ${e.turn}`;
  const what = (e, i) => {
    const m = e.moves.find((m) => m.seat === i);
    return !m ? "" : m.kind === "wonder" ? `Wonder stage ${names[m.stage] || "IV"}` : ["build", "free"].includes(m.kind) ? m.name : "";
  };
  let turn = steps.length;
  while (turn > 0 && leads(steps[turn - 1], winner)) turn--;
  const lead = steps[turn];
  // Conflicts and final scoring end an Age, so the last step of each Age does not count as one player's move.
  let best = null;
  steps.forEach((e, k) => {
    if (!k || steps[k + 1]?.age !== e.age) return;
    e.points.forEach((v, i) => {
      const gain = v - steps[k - 1].points[i];
      if (what(e, i) && gain > (best?.gain || 0)) best = { gain, i, e };
    });
  });
  const gap = rows[0].breakdown.total - rows[1].breakdown.total;
  const facts = [
    !s.siege && !s.teams && lead && ["Turning point", `${logName(s, winner)} took the lead for good`, when(lead) + (what(lead, winner) ? ` · ${what(lead, winner)}` : "")],
    best && ["Best move", `${logName(s, best.i)} gained ${count(best.gain, "point")}`, `${when(best.e)} · ${what(best.e, best.i)}`],
    !s.siege && !s.teams && ["Margin", gap ? count(gap, "point") : "Decided by coins", gap <= 3 ? "As close as it gets" : gap <= 10 ? "A fair fight" : "A clear win"],
  ].filter(Boolean);
  return { facts, steps, rows };
}
function gameStory(s) {
  const story = storyOf(s);
  if (!story) return "";
  const goals = s.ambitions
    ? `<h3>Ambitions</h3><ul class="goals">${map(s.ambitions, (a, i) => `<li class="${a.met ? "met" : ""}">${avatar(s.players[i].avatar ?? i)}<span><b>${logName(s, i)} · ${esc(a.name)}</b>${esc(a.text)}</span><strong>${a.met ? "+" + a.points : `${a.now} of ${a.target}`}</strong></li>`)}</ul>`
    : "";
  return `<section class="story" aria-label="The story of this game"><div class="story-facts">${map(story.facts, ([label, head, note]) => `<div><small>${label}</small><b>${head}</b><span>${esc(note)}</span></div>`)}</div>${goals}
 <div class="actions">${s.reviewable ? btn("Review my choices", "costly") : ""}${btn("Share a picture", "sharePicture")}</div></section>`;
}
// Drawn from the numbers alone: everyone's points through the game and the final places.
function storyPicture(s) {
  const { facts, steps, rows } = storyOf(s);
  const canvas = Object.assign(document.createElement("canvas"), { width: 1200, height: 630 }),
    ink = canvas.getContext("2d");
  const write = (text, x, y, size, weight = 500, color = "#161b26", align = "left") => {
    ink.font = `${weight} ${size}px Figtree, sans-serif`;
    ink.fillStyle = color;
    ink.textAlign = align;
    ink.fillText(text, x, y);
  };
  ink.fillStyle = "#f5f6f8";
  ink.fillRect(0, 0, 1200, 630);
  ink.fillStyle = "#b9440f";
  ink.fillRect(0, 0, 12, 630);
  const name = (c) => (c.name.length > 14 ? c.name.slice(0, 13) + "…" : c.name);
  const title = resultText(s, rows)[0];
  write(title.length > 36 ? title.slice(0, 35) + "…" : title, 60, 92, 54, 600);
  write(`${rows.length} players · ${s.variants?.length ? ruleNames(s.variants) : "Final points"}`, 60, 132, 24, 400, "#4a5365");
  const places = rowPlaces(rows);
  rows.forEach((c, k) => {
    const y = 200 + k * 50;
    ink.fillStyle = seatColors[c.seat];
    ink.beginPath();
    ink.arc(72, y - 9, 10, 0, 7);
    ink.fill();
    write(`${places[k]}. ${name(c)}`, 98, y, 28, k ? 500 : 600);
    write(c.breakdown.total, 440, y, 30, 600, "#161b26", "right");
  });
  const all = steps.flatMap((e) => e.points), top = Math.max(...all, 1), low = Math.min(...all, 0);
  const x = (k) => 520 + (620 * k) / (steps.length - 1), y = (v) => 520 - (340 * (v - low)) / (top - low);
  ink.strokeStyle = "#cfd4dd";
  ink.lineWidth = 2;
  ink.strokeRect(520, 170, 620, 350);
  ink.lineWidth = 5;
  ink.lineJoin = "round";
  for (const { seat } of [...rows].reverse()) {
    ink.strokeStyle = seatColors[seat];
    ink.beginPath();
    steps.forEach((e, k) => ink[k ? "lineTo" : "moveTo"](x(k), y(e.points[seat])));
    ink.stroke();
  }
  // The names on the page can say "You", so the picture uses its own words.
  const best = facts.find(([label]) => label === "Best move");
  if (best) write(`Best move: ${best[2]}`, 60, 590, 24, 500, "#4a5365");
  return canvas;
}
async function sharePicture(s) {
  await document.fonts.ready;
  const blob = await new Promise((done) => storyPicture(s).toBlob(done, "image/png"));
  const file = new File([blob], `game-${s.code}.png`, { type: "image/png" });
  if (navigator.canShare?.({ files: [file] }) && matchMedia("(pointer: coarse)").matches)
    return navigator.share({ files: [file] }).catch(() => {}); // closing the share sheet is not an error
  download(blob, file.name);
  notify("Picture saved");
}

// -- The review ------------------------------------------------------------------------
function reviewPanel(r) {
  const pick = (label, m, decision) => `<div><small>${label}</small>${m.kind === "skip" ? "<b>Skip</b>" : `${card(m.name, "info", true, catalogData)}<b>${moveWord(m.kind, decision)} ${esc(m.name)}</b>`}<small>The Expert does this ${percent(m.share)} of the time</small></div>`;
  modal(`<div class="review"><h2>Your choices</h2><p>You and the Expert agreed on <b>${r.agreed} of ${r.total}</b>.${r.choices.length ? " These are the ones where it most wanted something else. It can be wrong too." : " It had no strong objection to any of the others."}</p>
 ${map(r.choices, (c) => `<section><h3>Age ${names[c.age]} · Turn ${c.turn}</h3><div class="versus-cards">${pick("You", c.chose, c.decision)}${pick("The Expert", c.better, c.decision)}</div><details><summary>The hand you had</summary><p>${c.hand.map(esc).join(", ")}</p></details>${btn("Try again from here", "branch:" + c.step)}</section>`)}
 ${r.choices.length ? "<p>Another try is a new practice game with bots. This result stays as it is.</p>" : ""}</div>`);
}

// -- House rules at the table -------------------------------------------------------------
function modeChips(s) {
  const chip = (cls, label, head, note = "", title = "") => `<div class="expansion mode ${cls}" title="${esc(title)}"><span><small>${label}</small><strong>${head}</strong></span>${note ? `<span class="mode-note">${note}</span>` : ""}</div>`;
  const out = [];
  if (s.campaign) out.push(chip("", `Chapter ${s.campaign.number} of ${s.campaign.total}`, esc(s.campaign.title), goalText(s.campaign), s.campaign.story));
  if (s.ambition) out.push(chip(s.ambition.met ? "met" : "", `Secret ambition · ${s.ambition.points} VP`, esc(s.ambition.text), `${s.ambition.met ? "✓ " : ""}${s.ambition.now} of ${s.ambition.target}`, "Only you see this. It counts at the end of the game."));
  for (const d of (s.decrees || []).filter((d) => d.age >= s.age)) out.push(chip(d.age === s.age ? "met" : "", `Decree · Age ${names[d.age]}${d.age === s.age ? " · now" : ""}`, esc(d.name), esc(d.text)));
  if (s.siege) {
    const mine = s.siege.defense[s.me];
    out.push(chip(mine >= s.siege.strength ? "met" : "short", `Siege · end of Age ${names[s.siege.age]}`, `${mine} of ${s.siege.strength} ${piece("shield", "shields")}`, `${count(s.siege.walls, "wall")} left · ${s.siege.defense.filter((d) => d >= s.siege.strength).length} of ${s.cities.length} cities safe`, "Your shields plus half of each neighbor’s"));
  }
  return out.join("");
}
const goalText = (c) => (c.goal === "siege" ? "Hold the walls" : c.goal === 1 ? "Win" : `Finish ${ordinal(c.goal)} or better`);
// Each chapter opens with its story, once.
function chapterIntro(s, previous) {
  const c = s.campaign;
  if (!c || s.phase !== "playing" || s.age !== 1 || s.turn !== 1 || (previous?.code === s.code && previous.round === s.round && previous.phase === "playing")) return;
  modal(`<div class="recap"><small>Chapter ${c.number} of ${c.total}</small><h2>${esc(c.title)}</h2><p>${esc(c.story)}</p><p><b>Goal: ${goalText(c).toLowerCase()}.</b>${s.variants?.length ? ` ${ruleNames(s.variants)}.` : ""}${c.purse ? ` You start with ${count(c.purse, "extra coin")}.` : ""}</p><div class="actions">${btn("Begin", "closePanel", "primary")}</div></div>`);
}
// What comes after the result of a campaign chapter or the daily challenge.
function afterGame(s) {
  if (s.daily) return btn("Today’s ranking", "nav:lobby", "primary");
  const c = s.campaign;
  if (!c) return "";
  if (!c.passed) return btn("Try this chapter again", "nextChapter", "primary");
  return c.last ? btn("Finish the campaign", "nextChapter", "primary") : btn(`Chapter ${c.number + 1} ›`, "nextChapter", "primary");
}
const chapterResult = (c) =>
  c ? `<p class="chapter-result"><b>Chapter ${c.number}: ${c.passed ? "done" : "not yet"}.</b> ${c.passed ? (c.last ? "You finished the campaign." : c.reward ? `You start the next chapter with ${count(c.reward, "extra coin")}.` : "On to the next chapter.") : `The goal is: ${goalText(c).toLowerCase()}.`}</p>` : "";

// -- The lobby -----------------------------------------------------------------------------
function specialGames() {
  const d = hub.daily;
  if (!d) return "";
  const mine = d.mine, me = d.done.find((p) => p.me);
  const label = mine ? { playing: "Resume", finished: "See my game" }[mine.status] : "Play";
  const run = hub.rooms.find((r) => r.mine && r.special === "campaign" && r.status !== "closed");
  const shown = d.done.slice(0, 5);
  if (me && !shown.includes(me)) shown.push(me);
  return `<section class="special"><h2>Daily challenge</h2><p>The same cards for everyone. One try, no coach. New at midnight UTC.</p>
 ${shown.length ? `<ol>${map(shown, (p) => `<li class="${p.me ? "mine" : ""}"><span>${p.place}</span>${avatar(p.avatar)}<b>${esc(p.name)}</b><strong>${p.vp}</strong></li>`)}</ol>` : "<p>Nobody has finished today’s game yet.</p>"}
 ${label ? btn(label, "daily") : "<p><b>You left today’s game.</b> Come back tomorrow.</p>"}</section>
 <section class="special"><h2>Campaign</h2><p>Five linked games against bots. Each one adds a rule, and a good place gives you coins for the next.</p>${btn(run ? "Continue" : "Start", "campaign")}</section>`;
}
// Say so when it becomes your turn in a game that runs over days.
let turnsBefore;
function turnNews(rooms) {
  const now = rooms.filter((r) => r.turn).map((r) => r.code);
  const fresh = turnsBefore && now.filter((c) => !turnsBefore.includes(c));
  turnsBefore = now;
  if (fresh?.length) tellTurn(rooms.find((r) => r.code === fresh[0]).title);
}
const canNotify = () => typeof Notification !== "undefined";
function tellTurn(title) {
  if (document.hidden && canNotify() && Notification.permission === "granted") {
    const note = new Notification("Your turn", { body: title, tag: "turn", icon: "logo.png" });
    note.onclick = () => {
      window.focus();
      note.close();
    };
  } else if (page !== "playing") notify("Your turn in " + title);
}
const notifyButton = () =>
  canNotify() && Notification.permission === "default" ? btn(icon("bell") + " Tell me when it is my turn", "allowNotices") : "";
