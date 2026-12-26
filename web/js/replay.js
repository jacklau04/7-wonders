// A replay rebuilds every city from the public log, one step at a time.
// It works on finished games and on the game at the table.
const eventTitle = (e) => {
  if (e.decision === "tile") return `Tile draft · Pick ${e.turn}`;
  if (e.decision === "draft") return `Leader draft · Pick ${e.turn}`;
  const special = {
    last_card: "Bonus turn",
    penalty: "Edifice penalty",
    loss: "Coin loss",
    victory: "Returned victory token",
    discard_build: "Card from the discard pile",
    leader_build: "Extra Leader",
    entomb_leader: "Buried Leader",
    copy_leader: "Copied Leader",
    choice: "Special choice",
  }[e.decision];
  return `Age ${names[e.age]} · ${e.decision === "recruit" ? "Leaders" : "Turn " + e.turn}${special ? " · " + special : ""}`;
};
function replayFrames(g) {
  const cities = g.cities.map((c, i) => ({
    name: g.players[i].name,
    wonder: c.wonder,
    wonder_side: c.wonder_side,
    board: catalogData.wonders[c.wonder][c.wonder_side],
    coins: g.opening[i],
    debt: 0,
    edifice_debt: 0,
    diplomacy: 0,
    tokens: [],
    cards: [],
    ...(c.shipyard ? { shipyard: newShipyard(c.shipyard) } : {}),
  }));
  const frames = [{ age: 0, title: "Setup", cities: cities.map((c) => ({ ...c })) }];
  const lose = (list, item) => {
    const at = list.indexOf(item);
    return at < 0 ? list : list.toSpliced(at, 1);
  };
  for (const e of g.journal) {
    if (["draft", "tile"].includes(e.decision)) continue;
    for (const m of e.moves) {
      const c = cities[m.seat];
      if (m.kind === "build" || m.kind === "free") c.cards = [...c.cards, m.name];
      if (m.kind === "wonder")
        c.board = {
          ...c.board,
          stages: c.board.stages.map((st, i) =>
            i === m.stage - 1
              ? { ...st, built: true, back: ["recruit", "leader_build"].includes(e.decision) ? "leader" : e.age }
              : st,
          ),
        };
      if (m.name && ["penalty", "entomb_leader"].includes(m.kind)) c.cards = lose(c.cards, m.name);
    }
    for (const p of (e.edifices || []).flatMap((project) => project.penalties || []))
      if (p.card) cities[p.seat].cards = lose(cities[p.seat].cards, p.card);
    for (const b of e.conflicts)
      cities.forEach((c, i) => {
        c.tokens = [...c.tokens, ...b.tokens[i]];
        if (!b.active.includes(i)) c.diplomacy--;
      });
    replaySea(cities, e);
    for (const d of e.changes) {
      const c = cities[d.seat];
      c.coins = d.balance ?? c.coins;
      c.debt += d.debt || 0;
      c.edifice_debt += d.edifice_debt || 0;
      c.diplomacy += d.diplomacy || 0;
      c.tokens = (d.returned || []).reduce(lose, [...c.tokens, ...(d.gained || [])]);
    }
    frames.push({
      age: e.age,
      title: eventTitle(e),
      event: e,
      points: e.points,
      cities: cities.map((c) => ({ ...c })),
    });
  }
  if (g.phase === "finished")
    frames.at(-1).points = g.cities.map((c) => c.score_breakdown.total);
  // Before the first card only coins score.
  if (frames[1]?.points) frames[0].points = g.opening.map((coins) => Math.floor(coins / 3));
  return frames;
}
// One color for each seat, in an order that color-blind players can tell apart.
const seatColors = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"];
function standingsAt({ points, cities }, g = replay.g) {
  const rows = ranked(
    points.map((vp, i) => ({ i, vp, coins: cities[i].coins, breakdown: { total: vp }, ...(g.teams ? { team: i >> 1 } : {}) })),
  );
  const places = rowPlaces(rows);
  return rows.map((p, k) => ({ ...p, place: places[k] }));
}
const seatKey = (i) => `<i class="seat-key" style="--seat:${seatColors[i]}"></i>`;
// Who leads at this step, above the points of the whole game.
function standingsChart() {
  const { g, seat, frames, at } = replay;
  if (!frames[0].points) return "";
  const gain = (i) => at && frames[at].points[i] - frames[at - 1].points[i];
  return `<section class="race"><h4>Standings</h4>
 <ol>${map(standingsAt(frames[at]), ({ i, vp, place }) => `<li><button type="button" data-cmd="replaySeat:${i}" aria-pressed="${i === seat}"><span>${place}</span>${seatKey(i)}<b>${logName(g, i)}</b><small>${gain(i) ? signed(gain(i)) : ""}</small><strong>${vp} VP</strong></button></li>`)}</ol>
 <div class="race-chart" title="Select a step to go there">${raceLines(frames, at, seat)}
 <i class="race-now" style="left:${(100 * at) / (frames.length - 1)}%"></i>
 <div class="race-tip" hidden></div></div></section>`;
}
// Everyone's points at each step. What comes after `at` is pale.
function raceLines(frames, at, seat) {
  const last = frames.length - 1,
    all = frames.flatMap((f) => f.points),
    step = Math.max(...all) > 50 ? 20 : 10,
    top = Math.ceil(Math.max(...all, 1) / step) * step,
    low = Math.floor(Math.min(...all, 0) / step) * step;
  const x = (k) => (100 * k) / last,
    y = (vp) => (100 * (top - vp)) / (top - low);
  const line = (i, from, to) =>
    `<polyline points="${frames.slice(from, to + 1).map((f, k) => `${x(from + k)},${y(f.points[i])}`).join(" ")}"/>`;
  // The selected player is drawn last, over the others.
  const seats = frames[0].points.map((_, i) => i).sort((a, b) => (a === seat) - (b === seat));
  const ticks = Array.from({ length: (top - low) / step + 1 }, (_, k) => low + k * step);
  return `${map(ticks, (vp) => `<span class="race-tick" style="top:${y(vp)}%">${vp}</span>`)}${map([1, 2, 3], (age) => {
   const from = frames.findIndex((f) => f.age === age);
   return from < 0 ? "" : `<span class="race-age" style="left:${x(from)}%">${names[age]}</span>`;
 })}
 <svg role="img" aria-label="Points of every player at each step" viewBox="0 0 100 100" preserveAspectRatio="none">${map(seats, (i) => `<g style="--seat:${seatColors[i]}"${i === seat ? ' class="selected"' : ""}><g class="ahead">${line(i, at, last)}</g>${line(i, 0, at)}</g>`)}</svg>
 ${map(seats, (i) => `<i class="race-dot" style="--seat:${seatColors[i]};left:${x(at)}%;top:${y(frames[at].points[i])}%"></i>`)}`;
}
// The step under the pointer on the chart.
function chartStep(e) {
  const chart = e.target.closest?.(".race-chart");
  if (!chart) return null;
  const box = chart.getBoundingClientRect(),
    [g, frames] = "result" in chart.dataset ? [state, raceSteps.frames] : [replay.g, replay.frames],
    end = frames.length - 1;
  return { chart, g, frames, at: Math.max(0, Math.min(end, Math.round(((e.clientX - box.left) / box.width) * end))) };
}
document.addEventListener("pointermove", (e) => {
  const step = chartStep(e);
  if (!step) return;
  const frame = step.frames[step.at],
    tip = step.chart.querySelector(".race-tip"),
    left = (100 * step.at) / (step.frames.length - 1);
  tip.hidden = false;
  tip.style.left = left + "%";
  tip.style.transform = `translateX(${-left}%)`;
  tip.innerHTML = `<b>${frame.title}</b>${map(standingsAt(frame, step.g), ({ i, vp }) => `<span>${seatKey(i)}<strong>${vp}</strong> ${logName(step.g, i)}</span>`)}`;
});
document.addEventListener("pointerout", (e) => {
  const chart = e.target.closest?.(".race-chart");
  if (chart && !chart.contains(e.relatedTarget)) chart.querySelector(".race-tip").hidden = true;
});
document.addEventListener("click", (e) => {
  const step = chartStep(e);
  if (!step) return;
  if (!replay) openReplay(step.g, step.g);
  pauseReplay();
  showFrame(step.at);
});
let replay;
function openReplay(g, about) {
  const me = mySeat(g);
  replay = { g, about, frames: replayFrames(g), at: 0, seat: Math.max(0, me) };
  $("#game-log").hidden = true;
  if (dialog.open) dialog.close();
  const box = $("#replay");
  box.innerHTML = `<header><div><h2>Replay</h2><small>${esc(about.title)} · Game ${about.round}</small></div>${btn("Save log", "replaySave")}<button type="button" class="replay-close" data-cmd="replayClose" aria-label="Close replay" title="Close replay (Esc)"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M5 5l14 14M19 5L5 19"/></svg>Close</button></header>
 <div class="replay-stage"></div>
 <footer><div class="replay-keys">${map(
   [
     ["first", "First step", "M4 3h3v18H4ZM21 3v18L8 12Z"],
     ["back", "One step back", "M18 3v18L5 12Z"],
     ["play", "Play", ""],
     ["next", "One step forward", "M6 3v18l13-9Z"],
     ["last", "Last step", "M17 3h3v18h-3ZM3 3v18l13-9Z"],
   ],
   ([key, label, path]) =>
     `<button type="button" data-cmd="replayGo:${key}" title="${label}" aria-label="${label}"><svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor"><path d="${path}"/></svg></button>`,
 )}</div>
 <div class="replay-line"><div class="replay-ages">${map([0, 1, 2, 3], (age) => {
   const steps = replay.frames.filter((f) => f.age === age).length;
   return steps ? `<button type="button" style="flex-grow:${steps}" data-cmd="replayAge:${age}">${age ? "Age " + names[age] : "<span class='sr'>Setup</span>"}</button>` : "";
 })}</div><input type="range" min="0" max="${replay.frames.length - 1}" step="1" aria-label="Step of the game"></div></footer>`;
  box.hidden = false;
  root.dataset.replay = "";
  box.querySelector("input").oninput = (e) => {
    pauseReplay();
    showFrame(+e.target.value);
  };
  showFrame(0);
  box.querySelector('[data-cmd="replayGo:next"]').focus({ preventScroll: true });
}
function closeReplay() {
  pauseReplay();
  replay = null;
  delete root.dataset.replay;
  $("#replay").hidden = true;
  $("#replay").innerHTML = "";
}
// What the card windows and the pop-up read instead of the live table.
const replayTable = (frame = replay.frames[replay.at]) => ({
  cards: { ...catalogData.cards, ...catalogData.islands },
  players: replay.g.players,
  cities: frame.cities,
  me: mySeat(replay.g),
  code: replay.about.code,
  round: replay.about.round,
  actions: [],
});
function showFrame(at) {
  replay.at = Math.max(0, Math.min(at, replay.frames.length - 1));
  const { g, seat, frames } = replay,
    frame = frames[replay.at],
    s = replayTable();
  const log = { ...g, cities: frame.cities };
  const did = (i) => {
    if (!frame.event) return esc(cityName(frame.cities[i].wonder));
    const m = frame.event.moves.find((m) => m.seat === i);
    if (!m) return "–";
    return { discard: "Discarded a card", tower: "Laid a tile", skip: frame.event.decision === "discard_build" ? "Built nothing" : "No extra Leader" }[m.kind] || (m.kind === "wonder" ? "Wonder " : "") + moveObject(s, m);
  };
  const before = replay.at && replayTable(frames[replay.at - 1]);
  $("#replay .replay-stage").innerHTML = `<div class="replay-seats">${map(
    frame.cities,
    (c, i) =>
      `<button type="button" data-cmd="replaySeat:${i}" class="${i === seat ? "selected" : ""}" aria-pressed="${i === seat}">${avatar(g.players[i].avatar ?? i)}<span><b>${logName(g, i)}</b>${g.teams ? ` <small>Team ${(i >> 1) + 1}</small>` : ""}<span class="did-now">${did(i)}</span></span>${frame.points ? `<strong>${frame.points[i]} VP</strong>` : ""}</button>`,
  )}</div>
 <div class="replay-city" data-seat="${seat}">${cityView(s, frame.cities[seat], before)}${shipyardRow(s, seat)}</div>
 <aside class="replay-side">${standingsChart()}<div class="log-entries" aria-live="polite">${
   frame.event
     ? logEvent({ ...log, journal: [frame.event] }, frame.event)
     : `<section class="turn"><h4>Setup</h4>${map(frame.cities, (c, i) => `<div class="move">${avatar(g.players[i].avatar ?? i)}<div><p><b>${logName(g, i)}</b> ${esc(cityName(c.wonder))} · ${day(c.wonder_side)}</p></div><span class="after">${coinCount(c.coins)}</span></div>`)}</section>`
 }</div></aside>`;
  const slider = $("#replay input");
  slider.value = replay.at;
  slider.setAttribute("aria-valuetext", frame.title);
  for (const b of $("#replay .replay-ages").children)
    b.classList.toggle("now", b.dataset.cmd === "replayAge:" + frame.age);
  const end = replay.at === frames.length - 1;
  if (end) pauseReplay();
  for (const [key, off] of [["first", !replay.at], ["back", !replay.at], ["next", end], ["last", end]])
    $(`#replay [data-cmd="replayGo:${key}"]`).disabled = off;
  drawPlayKey();
}
function drawPlayKey() {
  const key = $('#replay [data-cmd="replayGo:play"]'),
    label = replay.timer ? "Pause" : "Play";
  key.title = label;
  key.setAttribute("aria-label", label);
  key.querySelector("path").setAttribute("d", replay.timer ? "M5 3h5v18H5ZM14 3h5v18h-5Z" : "M5 2v20l16-10Z");
}
function pauseReplay() {
  if (!replay?.timer) return;
  clearInterval(replay.timer);
  replay.timer = null;
  drawPlayKey();
}
function replayGo(key) {
  const end = replay.frames.length - 1;
  if (key === "play") {
    if (replay.timer) return pauseReplay();
    if (replay.at === end) showFrame(0);
    replay.timer = setInterval(() => showFrame(replay.at + 1), 2200);
    return drawPlayKey();
  }
  pauseReplay();
  showFrame({ first: 0, back: replay.at - 1, next: replay.at + 1, last: end }[key]);
}
document.addEventListener("keydown", (e) => {
  if (!replay || dialog.open || e.metaKey || e.ctrlKey || e.altKey) return;
  const slider = e.target.matches("input");
  if (e.key === "Escape") closeReplay();
  else if (e.key === "ArrowLeft" && !slider) replayGo("back");
  else if (e.key === "ArrowRight" && !slider) replayGo("next");
  else if (e.key === " " && !e.target.closest("button")) replayGo("play");
  else return;
  e.preventDefault();
});
// The log as text to keep. Icons become their names.
function plainText(html) {
  const page = new DOMParser().parseFromString(html.replace(/\s+/g, " "), "text/html").body;
  for (const el of page.querySelectorAll(".portrait, svg")) el.remove();
  for (const el of page.querySelectorAll(".effect + .effect")) el.before("; ");
  for (const el of page.querySelectorAll(".balance"))
    if (el.isConnected) el.replaceWith(` ${el.getAttribute("aria-label")} `);
  for (const el of page.querySelectorAll(".medal"))
    el.replaceWith(` ${el.textContent.trim()} ${el.classList.contains("gold") ? "coins" : "points"} `);
  for (const el of page.querySelectorAll('[role="img"][aria-label]'))
    if (el.isConnected) el.replaceWith(` ${el.getAttribute("aria-label")} `);
  for (const el of page.querySelectorAll("img")) el.replaceWith(` ${el.alt} `);
  for (const el of page.querySelectorAll(".gains > .paid")) if (el.previousSibling) el.prepend(". ");
  for (const el of page.querySelectorAll(".gains")) el.replaceWith(": " + el.textContent.trim());
  for (const el of page.querySelectorAll(".after")) el.replaceWith(` (now has ${el.textContent.trim()})`);
  for (const el of page.querySelectorAll("i")) el.replaceWith(` ${el.textContent} `);
  for (const el of page.querySelectorAll("h4")) el.replaceWith(`\n\n${el.textContent}\n`);
  for (const el of page.querySelectorAll(".log-change, .log-note:not(:has(p)), .log-note p, .log-war > div, .move, .turn > p")) el.append("\n");
  return page.textContent
    .split("\n")
    .map((line) => line.replace(/\s+/g, " ").replace(/ ([.,:;])/g, "$1").trim())
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .replace(/(\n\n.+)\n\n/g, "$1\n")
    .trim();
}
function logText(g, about) {
  const s = { ...g, me: -1 };
  const seats = g.cities.map((c, i) => `${g.players[i].name}${g.teams ? ` (team ${(i >> 1) + 1})` : ""}: ${cityName(c.wonder)}, ${day(c.wonder_side)}, ${count(g.opening[i], "coin")}`);
  const parts = [`7 Wonders · ${about.title} · Game ${about.round}`, ["Setup", ...seats].join("\n"), plainText(map(g.journal, (e) => logEvent(s, e)))];
  if (g.phase === "finished") {
    const order = ranked(cityRows(g));
    const teams = g.teams ? teamsIn(order).map((pair) => `${pair.map((c) => c.name).join(" and ")}: ${sideTotal(order, pair[0]).points} points and ${count(sideTotal(order, pair[0]).coins, "coin")} as a team`) : [];
    parts.push(
      "Final scores\n" +
        order
          .map((c) => `${c.name}: ${c.score_breakdown.total} points and ${count(c.coins, "coin")} (${Object.entries(c.score_breakdown).filter(([k, v]) => k !== "total" && v).map(([k, v]) => `${categories[k]} ${v}`).join(", ")})`)
          .concat(teams)
          .join("\n"),
    );
  }
  return parts.join("\n\n") + "\n";
}
function download(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
function saveLog({ g, about }) {
  download(new Blob([logText(g, about)], { type: "text/plain" }), `7-wonders-${about.code}-game-${about.round}.txt`);
}
