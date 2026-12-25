// The Card guide.
function openGuide() {
  const filters = {
    all: "All cards",
    base: "Base game",
    leaders: "Leaders",
    cities: "Cities",
    boards: "Wonders",
    promos: "Promos",
    edifices: "Edifices",
    tiles: "Babel tiles",
    armada: "Armada",
    islands: "Islands",
    symbols: "Symbols",
  };
  modal(
    `<div id="guide"><h2>Card guide</h2><div class="guide-tools"><select aria-label="Show">${map(Object.entries(filters), ([k, v]) => `<option value="${k}">${v}</option>`)}</select><input type="search" aria-label="Find a card or Wonder" placeholder="Search by name, cost or effect"></div><p id="guide-count"></p><div id="guide-results"></div></div>`,
  );
  const field = $("#guide input"),
    select = $("#guide select"),
    results = $("#guide-results");
  function refresh() {
    const q = field.value.trim().toLowerCase(),
      group = select.value;
    const contains = (s) => s.toLowerCase().includes(q);
    let rows = [],
      unit = "cards";
    if (group === "boards") {
      unit = "Wonders";
      rows = Object.entries(catalogData.wonders)
        .filter(([w, b]) => contains(w + JSON.stringify(b)))
        .map(
          ([w, b]) =>
            `<div class="guide-board"><h3>${esc(w)}</h3>${compareBoards(catalogData, w)}</div>`,
        );
    } else if (group === "edifices") {
      unit = "Edifices";
      rows = catalogData.edifices
        .filter((p) => contains([p.name, ...p.reward, ...p.reward.map((l) => plain(l)), penaltyText(p.penalty)].join(" ")))
        .map(
          (p) =>
            `<div class="guide-card guide-project">${projectArt(p)}<div><small>Age ${names[p.age]} · Edifice</small><h3>${esc(p.name)}</h3>${projectFacts(p)}</div></div>`,
        );
    } else if (group === "islands") {
      unit = "islands";
      rows = Object.keys(catalogData.islands)
        .filter((n) => contains([n, ...catalogData.islands[n].text].join(" ")))
        .map((n) => `<div class="guide-card">${card(n, "info", true, islandView)}${details(n, islandView)}</div>`);
    } else if (group === "tiles") {
      unit = "tiles";
      rows = Object.keys(catalogData.tiles)
        .filter((n) => contains(tileText(n)))
        .map((n) => `<p class="guide-tile">${tileLine(n)}</p>`);
    } else if (group === "symbols") {
      unit = "symbols";
      const labels = {
        wood: "Wood",
        stone: "Stone",
        bricks: "Clay",
        ore: "Ore",
        glass: "Glass",
        linen: "Loom / cloth",
        paper: "Papyrus",
        coin: "Coin · Three remaining coins score one point.",
        vp: "Victory points",
        shield: "Shield · Compare strength with active neighbors.",
        tablet: "Tablet",
        gear: "Gear",
        compass: "Compass",
        "-1": "Defeat · Lose one point.",
        1: "Age I victory",
        3: "Age II victory",
        5: "Age III victory",
      };
      rows = Object.entries(labels)
        .filter(([k, v]) => contains(v))
        .map(([k, v]) => `<p>${piece(k)} ${esc(v)}</p>`);
      const powers = [
        "Any science",
        "Any raw material",
        "Any manufactured good",
        "Play the last card of each Age",
        "Build a discarded card for free",
        "Diplomacy",
        "Free first building each Age",
        "Free last building each Age",
        "copy a neighbour's green science symbol",
      ];
      rows.push(
        ...powers
          .filter(contains)
          .map((line) => `<p>${boardEffect(line)} ${esc(line)}</p>`),
      );
    } else {
      rows = Object.entries(catalogData.cards)
        .filter(
          ([n, c]) =>
            (group === "all" || group === c.expansion) &&
            contains(
              [
                n,
                types[c.color],
                c.group,
                ...c.text,
                ...cardLines(n, catalogData),
              ].join(" "),
            ),
        )
        .map(([n, c]) => {
          const deals = c.deals
            .map(
              (d) =>
                "Age " +
                names[d.age] +
                (d.players.length
                  ? " · " + d.players.map((k) => k + "+").join(" / ")
                  : " · Random pool"),
            )
            .join(" · ");
          return `<div class="guide-card">${card(n, "info", true, catalogData)}${details(n, catalogData, "", c.group || deals)}</div>`;
        });
    }
    $("#guide-count").textContent =
      rows.length +
      " " +
      unit +
      (unit === "cards"
        ? " · Each player threshold adds a copy."
        : unit === "symbols"
          ? " · Square each science count and add 7 per complete set."
          : "");
    results.className = "show-" + group;
    results.innerHTML = rows.join("") || "<p>No matches</p>";
  }
  field.oninput = refresh;
  select.onchange = () => {
    field.value = "";
    refresh();
  };
  refresh();
}
