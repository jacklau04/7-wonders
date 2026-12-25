// Wonder boards side by side, with an explanation of each stage.
// The same board view is shared by the private deal, side setup and card guide.
function resourceMark(name) {
  return name === "No resource" ? "" : stageSymbols(name);
}
function compactEffect(line) {
  const phrases = {
    "First building of each color is free": "First of each color",
    "draw 4 leaders from the box": "Draw 4 Leaders",
    "draw a leader from the box": "Draw 1 Leader",
    "recruit an extra leader now": "+1 Leader",
    "2 VP per stone on your brown cards": "2 VP / stone",
    "1 coin now and 1 VP per stone on your brown cards": "1 coin + VP / stone",
    "at the end: 1 VP per neighbour card of the buried card's colour":
      "1 VP / match",
  };
  const drawn = phrases[line] || boardEffect(line);
  // Words are set small. Only symbols fill the space.
  return drawn.includes("<") ? drawn : `<span class="effect-word">${drawn}</span>`;
}
function stageText(st) {
  const effects = stageForms(st)
    .map((f) => f.effects.map((line) => plain(line)).join(" · "))
    .join(" or ");
  return [st.cost === "free" ? "Free" : stageCost(st), effects];
}
function stageButton(st, i) {
  const number = ["I", "II", "III", "IV"][i];
  const [cost, reward] = stageText(st);
  return `<button type="button" class="stage-key" aria-pressed="false"
    aria-label="Stage ${number}. Cost ${txt(cost)}. Reward ${txt(reward)}"
    data-number="${number}" data-cost="${txt(cost)}" data-reward="${txt(reward)}">
    <span class="stage-cost" aria-hidden="true"><i>${number}</i>${/^(free|Same cost)$/.test(st.cost) ? `<span class="effect-word">${st.cost === "free" ? "Free" : st.cost}</span>` : hasOnePrice(st) ? stageSymbols(st.cost) : ""}</span>
    <span class="stage-reward" aria-hidden="true">${stageRewardSymbols(st, compactEffect)}</span>
  </button>`;
}
function compareBoards(s, w, select = false) {
  const picked = select && s.players[s.me].side;
  return `<div class="side-comparison">${map(["A", "B"], (side) => {
    const b = s.wonders[w][side],
      active = picked === side;
    const label = esc(w + " · " + day(side));
    return `<section class="side-board ${active ? "picked" : ""}" aria-label="${label}" data-side="${side}">
      <div class="vista" style='--view:${boardScenery(w, side)}'>
        <div class="vista-art"></div>
        <h3>${icon(side === "A" ? "sun" : "moon")} ${day(side)}</h3>
        <span class="starting-mark" title="${esc(b.produces)}">${resourceMark(b.produces)}</span>
        <div class="stage-explain" hidden></div>
      </div>
      ${b.powers.length ? `<div class="side-power">${b.powers.map((line) => esc(plain(line))).join(" · ")}</div>` : ""}
      <div class="stage-keys" style="--n:${b.stages.length}">${map(b.stages, stageButton)}</div>
      <details class="stage-list"><summary>Stage details</summary>
        <ol>${map(b.stages, (st) => map(stageForms(st), (f, k) => `<li class="${k ? "also" : ""}"><span class="toll-line">${f.cost === "free" ? "Free" : stageSymbols(f.cost)}</span><span>${map(f.effects, (line) => `<span>${esc(plain(line))}</span>`)}</span></li>`))}</ol>
      </details>
      ${select ? btn((active ? "✓ " : "Choose ") + day(side), "side:" + side, "primary wide ts-button", active) : ""}
    </section>`;
  })}</div>`;
}
function explainStage(panel, key) {
  const tip = panel.querySelector(".stage-explain");
  key ||= panel.querySelector('.stage-key[aria-pressed="true"]');
  tip.hidden = !key;
  if (!key) return;
  const { number, cost, reward } = key.dataset;
  tip.innerHTML = `<b>${day(panel.dataset.side)} · ${number} · ${esc(cost)}</b><span>${esc(reward)}</span>`;
}
function pinStage(key) {
  const panel = key.closest(".side-board");
  const pinned = panel.querySelector('.stage-key[aria-pressed="true"]');
  pinned?.setAttribute("aria-pressed", "false");
  if (pinned !== key) key.setAttribute("aria-pressed", "true");
  explainStage(panel);
}
for (const event of ["pointerover", "pointerout", "focusin", "focusout"]) {
  document.addEventListener(event, (e) => {
    const key = e.target.closest?.(".stage-key");
    if (
      !key ||
      e.pointerType === "touch" ||
      (e.relatedTarget instanceof Node && key.contains(e.relatedTarget))
    )
      return;
    const panel = key.closest(".side-board");
    const entering = event === "pointerover" || event === "focusin";
    if (
      event.startsWith("pointer") &&
      panel.querySelector('[aria-pressed="true"]')
    )
      return;
    explainStage(panel, entering ? key : null);
  });
}
document.addEventListener("click", (e) => {
  const key = e.target.closest(".stage-key");
  if (key) pinStage(key);
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const pinned = (dialog.open ? dialog : main).querySelectorAll(
    '.stage-key[aria-pressed="true"]',
  );
  if (pinned.length) {
    e.preventDefault();
    pinned.forEach(pinStage);
  }
});
function previewWonder(idx) {
  const w = Object.keys(state.wonders)[idx];
  if (w)
    modal(
      `<div class="wonder-preview"><h2 title="${esc(w)}">${esc(cityName(w))}</h2>${compareBoards(state, w)}</div>`,
    );
}
document.addEventListener("contextmenu", (e) => {
  const key = e.target.closest(".stage-key");
  if (key) {
    e.preventDefault();
    return pinStage(key);
  }
  const tile = e.target.closest("[data-preview]");
  if (tile && state?.wonders) {
    e.preventDefault();
    previewWonder(tile.dataset.preview);
  }
  const currentBoard = e.target.closest("main .city-core .wonder");
  if (currentBoard && state?.cities) {
    e.preventDefault();
    return inspectBoard(
      currentBoard.querySelector(".board-detail").dataset.cmd.split(":")[1],
    );
  }
  const card = e.target.closest('main :is(.hand [data-cmd^="card:"], .built-card, .band)');
  if (card && state?.cities) {
    e.preventDefault();
    const [cmd, index] = card.dataset.cmd.split(":");
    const [seat, position] = index.split(",").map(Number);
    const name =
      cmd === "card" ? state.hand[seat] : state.cities[seat].cards[position];
    if (name) inspectCard(name);
  }
});
