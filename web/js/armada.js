// The Armada expansion: every city has a shipyard with four fleets, and islands to explore.
const fleetGives = {
  red: "Naval strength",
  yellow: "Coins, taxes and commercial levels",
  blue: "Points",
  green: "Islands",
};
const fleetTitles = { red: "Naval strength", yellow: "Coins", blue: "Points", green: "Islands" };
const ship = (track) =>
  `<svg class="ship ${track}" viewBox="0 0 24 24" role="img" aria-label="${track} fleet"><path d="M11 2h2v2l7 8h-7v2h9l-3 7H5l-3-7h9v-2H5l6-7Z"/></svg>`;
const anchor =
  '<svg class="anchor" viewBox="0 0 24 24" role="img" aria-label="naval strength"><path d="M12 1a3.5 3.5 0 0 1 1.5 6.7V10H17v3h-3.5v6.3c2.5-.6 4.3-2.3 5-4.3l-2-.3 3.7-4.7 2.800 5.300-1.700-.3C20 19.500 16.500 23 12 23S4 19.500 2.700 15l-1.700.3L3.800 10l3.700 4.700-2 .3c.7 2 2.500 3.700 5 4.300V13H7v-3h3.500V7.700A3.500 3.500 0 0 1 12 1Zm0 2.200a1.300 1.300 0 1 0 0 2.600 1.300 1.300 0 0 0 0-2.600Z"/></svg>';
const isle = (level) =>
  `<span class="isle" role="img" aria-label="level ${level} island"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M13 8c3-3 6-3 8-1-3 0-5 1-6 3 2 1 3 3 2 6-1-3-3-4-4-5l-1 6c4 0 7 2 9 5H3c2-3 4-5 7-5l1-6c-2 0-4 1-5 4-1-3 0-5 3-6-2-1-4-1-6 0 2-3 6-3 8-1-1-2 0-4 3-5-1 2-1 3 0 5Z"/></svg><b>${names[level]}</b></span>`;
const level = (n) => `<span class="trade-level" role="img" aria-label="commercial level ${n}">${"◆".repeat(n) || "◇"}</span>`;
// The symbol for an Armada effect, given its sentence.
function seaMark(line) {
  let m;
  if ((m = line.match(/^(\d) naval strength$/))) return anchor.repeat(m[1]);
  if ((m = line.match(/^Move your (\w+) fleet/))) return ship(m[1]);
  if ((m = line.match(/^Move (?:a|(\d)) /))) return ship("any").repeat(m[1] || 1);
  if ((m = line.match(/^Also fight .* your (left|right)/)))
    return `<span class="compact">${m[1] === "left" ? "«" : ""}${piece("shield")}${m[1] === "right" ? "»" : ""}</span>`;
  if (/^Everyone else loses coins equal/.test(line)) return `<span class="struck">${piece("coin")}</span>`;
  if ((m = line.match(/^Take a random level (\d)/))) return isle(m[1]);
  if ((m = line.match(/buy 1 resource .* your (left|right)$/)))
    return `<span class="compact">${m[1] === "left" ? "«" : ""}${medallion(1, "gold")}${m[1] === "right" ? "»" : ""}</span>`;
  if (/^One more of the science symbol/.test(line)) return `<span class="compact">+1 ${piece("gear")}</span>`;
  if ((m = line.match(/^(\d) points for each (commercial|island)/)))
    return `<span class="compact">${medallion(m[1])}/${m[2] === "island" ? isle(1) : level(1)}</span>`;
  if (/^1 point for each card of the color/.test(line)) return `<span class="compact">${medallion(1)}/${swatch("blue")}</span>`;
  if (/^(Taxes and pirates|You can stay|Every fleet move|Gain 1 coin whenever|Each Wonder stage moves)/.test(line)) return ship("any");
  return "";
}
const fleetTracks = ["red", "yellow", "blue", "green"];
const shipCost = (cost) => (Number.isInteger(cost) ? coinCount(cost) : map(cost, (k) => piece(k, resourceName(k))));
// What a fleet gives on a space of its track.
function spaceGives(track, k) {
  const f = catalogData.fleets;
  if (track === "red") return f.naval[k] ? `${f.naval[k]} ${anchor}` : "";
  if (track === "blue") return f.points[k] ? medallion(f.points[k]) : "";
  if (track === "green") return f.islands[k] ? isle(f.islands[k]) : "";
  return [
    f.coins[k] && medallion(f.coins[k], "gold"),
    f.tax[k] && `<span class="tax" title="Everyone else pays ${count(f.tax[k], "coin")}">Tax ${f.tax[k]}</span>`,
    f.level[k] && f.level[k] !== f.level[k - 1] && level(f.level[k]),
  ].filter(Boolean).join(" ");
}
const spaceText = (track, k) => {
  const f = catalogData.fleets;
  const text = {
    red: () => `${f.naval[k]} naval strength`,
    blue: () => count(f.points[k], "point"),
    green: () => (f.islands[k] ? `Explore a level ${f.islands[k]} island` : "Nothing yet"),
    yellow: () =>
      [
        f.coins[k] && `Take ${count(f.coins[k], "coin")}`,
        f.tax[k] && `everyone else pays up to ${count(f.tax[k], "coin")}`,
        f.level[k] !== f.level[k - 1] && `commercial level ${f.level[k]}`,
      ].filter(Boolean).join(", ") || "Nothing yet",
  }[track]();
  return text[0].toUpperCase() + text.slice(1);
};
// Boardings add a fight with a player two seats away at the end of this Age.
const boardedWith = (s, i) =>
  s.cities.flatMap((c, j) => (j !== i && (c.shipyard?.boarded.includes(i) || s.cities[i].shipyard.boarded.includes(j)) ? [j] : []));
const boardingNote = (s, i) => {
  const seats = s.cities[i].shipyard?.boarded ? boardedWith(s, i) : [];
  return seats.length ? `Boarding: ${i === s.me ? "you" : esc(s.cities[i].name)} also ${i === s.me ? "fight" : "fights"} ${seats.map((j) => (j === s.me ? "you" : esc(s.cities[j].name))).join(" and ")} this Age` : "";
};
// What a fleet has given so far.
const fleetNow = (y, track) =>
  ({
    red: () => `${catalogData.fleets.naval[y.fleets.red] || 0} ${anchor}`,
    yellow: () => `level ${catalogData.fleets.level[y.fleets.yellow] || 0}`,
    blue: () => `${catalogData.fleets.points[y.fleets.blue] || 0} VP`,
    green: () => count(y.islands.length, "island"),
  })[track]();
// Four boxes, one for each fleet: how far it is, and what its next space costs and gives.
function shipyardRow(s, i) {
  const y = s.cities[i].shipyard;
  if (!y) return "";
  const own = isYou(s, i),
    note = boardingNote(s, i);
  return `<section class="shipyard" aria-label="${own ? "Your" : esc(s.cities[i].name) + "’s"} shipyard"><ul>${map(fleetTracks, (track) => {
    const at = y.fleets[track],
      cost = y.costs[track][at];
    return `<li class="${track}" data-cmd="shipyard:${i}"><button type="button" class="fleet-name" data-cmd="shipyard:${i}">${ship(track)}<b>${fleetTitles[track]}</b></button><span class="fleet-now">${fleetNow(y, track)}</span>
 <span class="berths" role="img" aria-label="Space ${at} of 6">${map(y.costs[track], (_, k) => `<i class="${k < at ? "past" : ""}"></i>`)}</span>
 ${cost == null ? '<span class="next-step">All 6 spaces done</span>' : `<span class="next-step"><small>Next costs</small>${shipCost(cost)}</span><span class="next-step"><small>gives</small>${spaceGives(track, at + 1) || "<small>nothing yet</small>"}</span>`}</li>`;
  })}</ul>${y.islands.length ? `<div class="my-islands"><small>Islands</small>${map(y.islands, (n) => `<button type="button" class="chip island" data-cmd="island:${esc(n)}">${esc(n)}</button>`)}</div>` : ""}${note ? `<p class="boarding">${note}.</p>` : ""}</section>`;
}
function shipyardChip(s) {
  const y = s.cities[s.me].shipyard;
  if (!y) return "";
  const note = boardingNote(s, s.me);
  return `<div class="expansion armada" data-cmd="shipyard:${s.me}"><button type="button" class="expansion-main" data-cmd="shipyard:${s.me}"><small>${s.watching ? "Shipyard" : "Your shipyard"}</small><strong>${y.naval} ${anchor}</strong></button>
 <span class="fleets">${map(fleetTracks, (t) => `<span title="${t} fleet, space ${y.fleets[t]} of 6. ${fleetGives[t]}">${ship(t)}<b>${y.fleets[t]}</b></span>`)}</span>${note ? `<span class="boarding" title="${note}"><span class="sr">Boarding</span>⚔</span>` : ""}</div>`;
}
// What the naval conflict would give each city if the Age ended now.
function navalNow(s) {
  const age = Math.max(s.age, 1),
    strength = s.cities.map((c) => c.shipyard.naval),
    ranks = [...new Set(strength)].sort((a, b) => b - a),
    at = (rank) => strength.flatMap((n, i) => (n === rank ? [i] : [])),
    won = strength.map(() => 0);
  if (ranks.length < 2) return won;
  for (const i of at(ranks.at(-1))) won[i] = -age;
  const first = at(ranks[0]), second = at(ranks[1]);
  for (const i of first) won[i] = first.length > 1 ? 2 * age - 1 : 2 * age + 1;
  if (first.length === 1 && ranks.length > 2 && second.length === 1) won[second[0]] = 2 * age - 1;
  return won;
}
const fleetFacts = {
  red: "Strength for the naval conflict at the end of each Age. It is not points by itself.",
  yellow: "Coins at once. A tax makes everyone else pay. Each ◆ is one commercial level, which lowers the taxes that you pay by 1.",
  blue: "Points at the end of the game. Only the space you reach counts, not the ones before it.",
  green: "Every second space finds an island: a card with points, resources or another bonus.",
};
function shipyardPanel(s, i) {
  const y = s.cities[i].shipyard;
  const now = y.naval == null ? null : navalNow(s);
  const place = (isYou(s, i) && "Your shipyard") || `${esc(s.cities[i].name)}’s shipyard`;
  modal(`<div class="yard-panel"><h2>${place}</h2>${videoButton("armada")}
 <h3>How to move a fleet</h3>
 <ul><li>Build a <b>red, yellow, blue or green card</b> and also pay for the next space of the fleet with that color.</li><li>Build a <b>Wonder stage</b> to move the ${y.linked} fleet ${ship(y.linked)}, for the same extra price.</li><li><b>Discard a card</b> to move the yellow fleet ${ship("yellow")} for free, instead of taking 3 coins.</li></ul>
 ${now ? `<h3>${anchor} Naval conflict</h3><p>At the end of each Age, everyone compares naval strength. In Age ${names[Math.max(s.age, 1)]} the strongest city wins ${warPoints(2 * Math.max(s.age, 1) + 1)}, the second ${warPoints(2 * Math.max(s.age, 1) - 1)}, and the weakest gets ${warPoints(-Math.max(s.age, 1))}.</p>
 <div class="naval-now">${map(s.cities.map((c, j) => [c, j]).sort((a, b) => b[0].shipyard.naval - a[0].shipyard.naval), ([c, j]) => `<div class="${j === i ? "here" : ""}"><span>${logName(s, j)}</span><b>${c.shipyard.naval} ${anchor}</b><span>${now[j] ? warPoints(now[j]) : "–"}</span></div>`)}</div><p class="muted">The last column shows the points if the Age ended now.</p>` : ""}
 <h3>The four fleets</h3>
 <p>Each box is one space. The top half is what you <b>get</b>. The bottom half is what the space <b>costs</b>: you do not receive those resources, you use them as you would for a card.</p>
 ${map(fleetTracks, (track) => `<section class="track ${track}"><h4>${ship(track)} ${fleetTitles[track]}<span>Now ${fleetNow(y, track)}</span></h4><p>${fleetFacts[track]}</p><ol>${map(y.costs[track], (cost, k) => `<li class="${k < y.fleets[track] ? "past" : k === y.fleets[track] ? "next" : ""}" title="${esc(spaceText(track, k + 1))}"><small>${k < y.fleets[track] ? "✓ Done" : k === y.fleets[track] ? "Next space" : `Space ${k + 1}`}</small><span class="step-gives">${spaceGives(track, k + 1) || "<small>Nothing yet</small>"}</span><span class="step-cost"><small>Costs</small>${shipCost(cost)}</span>${k + 1 === y.fleets[track] ? ship(track) : ""}</li>`)}</ol></section>`)}
 <p>The last yellow space also gives 2 naval strength, and the last blue space 1.</p>
 <h3>All fleets</h3><div class="scroll"><table class="score-sheet"><thead><tr><th>Player</th>${y.naval == null ? "" : `<th>${anchor}</th>`}${map(fleetTracks, (t) => `<th>${ship(t)}</th>`)}<th>Tokens</th><th>Islands</th></tr></thead><tbody>${map(s.cities, (c, j) => `<tr><th scope="row">${j === s.me ? "You" : esc(c.name)}</th>${y.naval == null ? "" : `<td>${c.shipyard.naval}</td>`}${map(fleetTracks, (t) => `<td>${c.shipyard.fleets[t]}</td>`)}<td>${map(c.shipyard.tokens, (v) => warPoints(v)) || "–"}</td><td>${map(c.shipyard.islands, (n) => `<button type="button" class="chip island" data-cmd="island:${esc(n)}">${esc(n)}</button>`) || "–"}</td></tr>`)}</tbody></table></div></div>`);
}
const islandView = { cards: catalogData.islands };
const islandPanel = (n) => modal(`<div class="play">${card(n, "info", true, islandView)}<div class="play-info">${details(n, islandView)}</div></div>`);
// Move a fleet for free, or keep one of the islands found.
const fleetChoices = (s) =>
  `<section class="settle fleet-choices">${map(s.actions, (a) => {
    return btn(`${s.pick === a.index ? "<em>✓ Chosen</em>" : ""}${ship(a.name)}<span>${esc(a.label)}<small>${nextSpace(s, a.name)}</small></span>`, "pick:" + a.index, "action", s.pick === a.index);
  })}</section>`;
const islandChoices = (s) =>
  `<section class="settle island-choices">${map(s.actions, (a) => `<div>${card(a.name, "pick:" + a.index, true, s, s.pick === a.index)}<p>${map(cardLines(a.name, s).slice(1), (l) => `<span>${esc(l)}</span>`)}</p></div>`)}</section>`;
// What the next space costs you, in resources or coins.
const spaceCost = (s, track) => {
  const y = s.cities[s.me].shipyard;
  return shipCost(y.costs[track][y.fleets[track]]);
};
// What the next move of your fleet adds. Points and naval strength on the track are totals.
const nextSpace = (s, track) => {
  const at = s.cities[s.me].shipyard.fleets[track];
  const totals = { red: catalogData.fleets.naval, blue: catalogData.fleets.points }[track];
  const now = totals?.[at];
  if (track === "green" && !catalogData.fleets.islands[at + 1]) return `Halfway to a level ${catalogData.fleets.islands[at + 2]} island`;
  if (!now) return spaceText(track, at + 1);
  const more = totals[at + 1] - now;
  return `${track === "red" ? `${more} more naval strength` : `${count(more, "more point")}`}, ${totals[at + 1]} in all`;
};
// What happened at sea, for the log.
function seaEvents(s, e, show) {
  const who = (i) => logName(s, i);
  const lines = (e.fleets || []).flatMap((f) => {
    if (f.fleet)
      return show(f.seat) ? [`<p><b>${who(f.seat)}</b> · ${ship(f.fleet)} ${f.fleet} fleet to space ${f.space}: ${spaceText(f.fleet, f.space)}</p>`] : [];
    if (f.island) return show(f.seat) ? [`<p><b>${who(f.seat)}</b> took ${cardChip(s, f.island)}</p>`] : [];
    const paid = f.paid.filter(([i]) => show(i));
    return [
      `<p>${[f.tax && `<b>${f.seats.map(who).join(" and ")}</b> taxed everyone else up to ${coinCount(f.tax)}`, f.pirates.length && `<b>${[...new Set(f.pirates)].map(who).join(" and ")}</b> sent pirates`].filter(Boolean).join(". ")}.${paid.length ? ` ${paid.map(([i, k]) => `${who(i)} paid ${coinCount(k)}`).join(", ")}.` : ""}</p>`,
    ];
  });
  return (lines.length ? `<div class="log-note good">${lines.join("")}</div>` : "") + map(e.naval || [], (b) => navalReport(s, b));
}
function navalReport(s, b) {
  const order = b.active.toSorted((i, j) => b.strength[j] - b.strength[i]),
    away = s.players.flatMap((_, i) => (b.active.includes(i) ? [] : [logName(s, i)]));
  return `<div class="log-war"><h4>Naval conflict at the end of Age ${names[b.age]}</h4>${map(order, (i) => `<div><span>${logName(s, i)} <b>${b.strength[i]}</b> ${anchor}</span>${map(b.tokens[i], (v) => warPoints(v))}</div>`)}${away.length ? `<div>${away.join(", ")} stayed out.</div>` : ""}</div>`;
}
// The shipyards of a replay start empty and follow the log.
const newShipyard = (y) => ({ ...y, fleets: { red: 0, yellow: 0, blue: 0, green: 0 }, islands: [], tokens: [], boarded: [], naval: null });
function replaySea(cities, e) {
  const change = (i, now) => (cities[i].shipyard = { ...cities[i].shipyard, ...now });
  for (const f of e.fleets || []) {
    const y = cities[f.seat]?.shipyard;
    if (f.fleet) change(f.seat, { fleets: { ...y.fleets, [f.fleet]: f.space } });
    if (f.island) change(f.seat, { islands: [...y.islands, f.island] });
  }
  for (const b of e.naval || []) b.tokens.forEach((won, i) => change(i, { tokens: [...cities[i].shipyard.tokens, ...won] }));
}
