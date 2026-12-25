// The game can draw with two sets of pictures. The private site shows the publisher's printed boards, cards
// and symbols. The open-source copy may not include those, so it uses only paintings and symbols of our own.
// scripts/export_public.py turns this off in the copy that it makes.
const printedArt = false;
document.documentElement.dataset.art = printedArt ? "printed" : "own";

// Our own symbols, under the names that cards.js uses for the printed ones.
const disc = (color, mark) => `<circle cx="32" cy="32" r="29" fill="${color}" stroke="#0008" stroke-width="3"/>${mark}`;
const white = (d) => `<path d="${d}" fill="#fff8e6"/>`;
const token = (color, n) => `<path d="M8 6h48v30q0 18-24 24Q8 54 8 36Z" fill="${color}" stroke="#0008" stroke-width="3"/><text x="32" y="43" text-anchor="middle" font-family="Figtree,sans-serif" font-size="32" font-weight="800" fill="#fff8e6">${n}</text>`;
const drawnSymbols = {
  e646: disc("#5f7d3a", white("M32 10 48 34H38l10 12H35v8h-6v-8H16l10-12H16Z")), // wood
  e650: disc("#7d8288", white("M14 44 20 26l14-8 14 10 3 16Z")), // stone
  e758: disc("#b5532e", white("M12 34h18v11H12Zm22 0h18v11H34ZM23 20h18v11H23Z")), // clay
  e738: disc("#4b4f5c", white("m32 12 16 12-6 22H22l-6-22Z")), // ore
  e694: disc("#3f8fa8", white("M27 11h10v13l9 22q0 7-7 7H25q-7 0-7-7l9-22Z")), // glass
  e754: disc("#8b5a96", white("M16 16h32v6H16Zm0 26h32v6H16Zm5-18h4v16h-4Zm9 0h4v16h-4Zm9 0h4v16h-4Z")), // loom
  e762: disc("#b08a3e", white("M18 14h22l7 7v29H18Zm5 12v4h18v-4Zm0 9v4h18v-4Z")), // papyrus
  r820: `<path d="M8 8h48v24q0 18-24 26Q8 50 8 32Z" fill="#a32a24" stroke="#fff3d0" stroke-width="4"/><path d="M32 14v38M14 26h36" stroke="#fff3d0" stroke-width="4"/>`, // shield
  r129: disc("#b9bec4", `<circle cx="32" cy="32" r="19" fill="none" stroke="#fff" stroke-width="4"/>`), // 1 coin
  r125: disc("#d9a520", `<circle cx="32" cy="32" r="20" fill="#e8bd45" stroke="#8a6310" stroke-width="3"/>`), // 3 coins
  r149: disc("#3f7f52", `<circle cx="32" cy="32" r="20" fill="#2c613d" stroke="#d9c06a" stroke-width="4"/>`), // victory points
  r388: token("#7a2b2b", "−1"),
  r181: token("#8b6b3f", "1"),
  r177: token("#77808a", "3"),
  r173: token("#c0912a", "5"),
  e682: `<path d="m28 3h8l2 8 6 3 8-4 5 6-5 7 2 6 8 3v7l-8 2-3 6 4 8-6 5-7-5-6 2-3 7h-7l-2-8-6-3-8 4-5-6 5-7-2-6-8-3v-7l8-2 3-6-4-8 6-5 7 5 6-2Z" fill="#2f8a57" stroke="#f4f0dc" stroke-width="3"/><circle cx="32" cy="33" r="10" fill="#e9f5df"/>`, // gear
  e686: `<path d="M10 58V20q0-14 11-14t11 14q0-14 11-14t11 14v38Z" fill="#2f8a57" stroke="#f4f0dc" stroke-width="3"/><path d="M16 28h12M16 37h12M16 46h12M36 28h12M36 37h12M36 46h12" stroke="#e9f5df" stroke-width="4"/>`, // tablet
  e690: `<path d="M29 4h6v9l17 43-6 3-9-22H27l-9 22-6-3 17-43Zm3 16-4 11h8Z" fill="#2f8a57" stroke="#f4f0dc" stroke-width="3"/>`, // compass
  e698: disc("#2f8a57", `<text x="32" y="45" text-anchor="middle" font-family="Figtree,sans-serif" font-size="38" font-weight="800" fill="#fff8e6">?</text>`), // any science symbol
  c37: disc("#e8e2cf", `<path d="M12 36q12 2 16-14 4 10 14 10l10-6-5 11q-4 12-17 12-12 0-18-13Z" fill="#53688a"/>`), // diplomacy
};
const svgAddress = (body, box = "0 0 64 64", size = 64) =>
  "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="${box}" width="${size}" height="${size}">${body}</svg>`);
// The address of a symbol, or nothing when there is no drawing of our own for it.
const symbolArt = (file) =>
  printedArt ? `/pieces/${file}.png` : drawnSymbols[file] ? svgAddress(drawnSymbols[file]) : "";
// The back of a buried card: of its Age, or of a Leader.
function cardBack(kind) {
  if (printedArt) return { leader: "/pieces/l518.png", 1: "/pieces/r231.png", 3: "/art/r-31.jpg" }[kind] || "/art/r-30.jpg";
  const color = { leader: "#c4aa85", 1: "#7b4a2a", 3: "#2a2320" }[kind] || "#2e4a63";
  return svgAddress(
    `<path d="M0 0h64v98H0Z" fill="${color}"/><path d="M5 5h54v88H5Z" fill="none" stroke="#e2bf62" stroke-width="2"/><text x="32" y="60" text-anchor="middle" font-family="Bricolage,sans-serif" font-weight="700" font-size="30" fill="#e2bf62">${{ leader: "L", 1: "I", 3: "III" }[kind] || "II"}</text>`,
    "0 0 64 98",
  );
}
// Paintings of our own for the boards whose Day side is printed.
const ownBoards = { "Abu Simbel": "ur-day", Catan: "olympia-night" };
