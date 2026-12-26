// The box that explains the card or stage under the mouse.
// Share a single non-interactive popover. It cannot intercept a card pick.
// Where the mouse is, because a new turn replaces the card under it without an event.
let mouse;
document.addEventListener("pointermove", (e) => (mouse = e.pointerType === "mouse" ? e : null), { passive: true });
document.documentElement.addEventListener("pointerleave", () => (mouse = null));
function keepPeek(wasOpen) {
  const target = wasOpen && mouse && document.elementFromPoint(mouse.clientX, mouse.clientY)?.closest(hintTarget);
  if (!target) return;
  peekTarget = target;
  showPeek(target);
}
const peek = document.createElement("div");
peek.className = "table-hint";
peek.hidden = true;
peek.setAttribute("aria-hidden", "true");
document.body.append(peek);
let peekDelay,
  peekTarget = null;
const hintTarget =
  'main .hand [data-cmd^="card:"], :is(main, #replay) :is(.built-card, .band), :is(main, #replay) .city-core .stage-slot';
function hidePeek() {
  clearTimeout(peekDelay);
  peekTarget = null;
  peek.hidden = true;
}
function showPeek(target) {
  const s = target.closest("#replay") ? replayTable() : state;
  if (!target.isConnected || !s?.cities || dialog.open) return;
  const [cmd, at = ""] = (target.dataset.cmd || "").split(":"),
    [first, second] = at.split(",").map(Number);
  if (target.matches(".stage-slot")) {
    const seat = target.closest(".wonder").querySelector(".board-detail").dataset.cmd.split(":")[1];
    const i = [...target.parentNode.children].indexOf(target);
    peek.innerHTML = stageDetails(s.cities[seat].board.stages[i], i);
  } else {
    const name = cmd === "card" ? s.hand[first] : s.cities[first].cards[second];
    peek.innerHTML = cmd === "card"
      ? details(name, s, hintNote(name), "", gainRow(s, name))
      : details(name, s, s === state ? countsNow(s, s.cities[first], name) : "");
  }
  peek.hidden = false;
  const rect = target.getBoundingClientRect();
  const x = (rect.left + rect.right - peek.offsetWidth) / 2;
  let y = rect.top - peek.offsetHeight - 10;
  if (y < 8) y = rect.bottom + 10;
  peek.style.left =
    Math.max(8, Math.min(x, innerWidth - peek.offsetWidth - 8)) + "px";
  peek.style.top =
    Math.max(8, Math.min(y, innerHeight - peek.offsetHeight - 8)) + "px";
}
for (const event of ["pointerover", "focusin"]) {
  document.addEventListener(event, (e) => {
    const target = e.target.closest?.(hintTarget);
    if (
      !target ||
      e.pointerType === "touch" ||
      target === peekTarget ||
      dialog.open ||
      // Closing a dialog puts focus back on its card. Only explain real tabbing.
      (event === "focusin" &&
        !(target.matches(":focus-visible") && matchMedia("(hover: hover)").matches))
    )
      return;
    hidePeek();
    peekTarget = target;
    peekDelay = setTimeout(
      () => showPeek(target),
      event === "focusin" ? 0 : 240,
    );
  });
}
for (const event of ["pointerout", "focusout"]) {
  document.addEventListener(event, (e) => {
    if (
      peekTarget?.contains(e.target) &&
      !(e.relatedTarget instanceof Node && peekTarget.contains(e.relatedTarget))
    )
      hidePeek();
  });
}
for (const event of ["scroll", "resize", "blur"])
  window.addEventListener(event, hidePeek);
document.addEventListener("pointerdown", hidePeek, true);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hidePeek();
});
function inspectCard(name) {
  speak(name);
  modal(
    `<div class="play">${card(name, "info")}<div class="play-info">${details(name)}</div></div>`,
  );
}
