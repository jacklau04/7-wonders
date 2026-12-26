# Design playbook

How every screen looks, and why. Change the look in one place, `web/css/theme.css`, and use its names everywhere else.

## The rules

1. **Light and quiet.** The page is light gray and panels are white with a thin border. Color belongs to the cards, the pieces and the one thing to do next.
2. **One main button.** A screen has at most one filled button. Every other button is white with a border.
3. **One height.** Buttons, menus and text fields are `--control` (36px) tall. Under a finger they are 40px or more.
4. **Three weights.** `--regular` for text, `--medium` for names and controls, `--strong` for titles and totals. Nothing is bolder.
5. **Same kind, same size.** Buttons, tiles and cards in a row are equally wide and tall, and their icons are equally large. The longest name sets the width. A window keeps its size when you go from one of its tabs to the next, and what they have in common, such as the board, stays in the same place (see `modal` in `core.js`). Buttons for players come from `seatPicker` in `table.js`.
6. **Few words.** Show a symbol the player knows, and put its name in the tooltip and in the text for screen readers. Leave a box out when it has nothing to say.
7. **The Wonder is in the middle.** Resources, yellow, red, green and blue cards stand above it. Black cards and Leaders are on its left and guilds on its right, with the same space on both sides.
8. **A price looks like a price.** Put *Costs* before what someone pays and keep it apart from what they get. A symbol alone does not say which of the two it is.
9. **What lights up works everywhere.** When a box changes under the pointer, a click on any part of it does the same thing.

## Text sizes

| Name | Size | For |
| --- | --- | --- |
| `--text-xs` | 12px | Labels |
| `--text-sm` | 13px | Secondary text |
| `--text-md` | 14px | Text and controls |
| `--text-lg`, `--text-xl` | 15, 16px | Important text, section titles |
| `--text-2xl`, `--text-3xl` | 18, 22px | Window titles |
| `--text-4xl` | 26px | Page titles |

Sizes are in `rem`. They stay the same on every laptop and grow only on larger screens.

## Colors

| Name | For |
| --- | --- |
| `--page`, `--surface`, `--surface-3` | The page, panels, and quiet fills |
| `--text`, `--text-2`, `--label` | Text, secondary text, labels |
| `--accent`, `--accent-soft` | The main button, and what is selected |
| `--good`, `--good-soft` | A gain |
| `--bad`, `--bad-soft` | A loss, a price you cannot pay, or a button that deletes |
| `--go`, `--bad-deep` | Filled green and red, with `--on-deep` words |

Text needs a contrast of at least 4.5 to 1. Cards, boards and tokens keep the colors they are printed in.

## Space and corners

Leave 8px between controls, 12px between cards and 20px between sections. Corners are `--r-m` on controls, `--r-l` on panels and `--r-xl` on windows. Use `--lift-1` for panels and `--lift-3` for windows.

## On a phone

The pages are in a tab bar at the bottom, with five tabs of the same width. Another page goes under **More**. A game has no tab bar, so its **Menu** button has everything. Windows open from the bottom edge. Keep both the notch and the home bar free with `--safe-top` and `--safe-bottom`. All of it is in `web/css/phone.css`.

## Before you add something

- Does the player need it to decide something now? If not, put it in How to play or leave it out.
- Is there already a class for it? Start with `.actions`, `.tile`, `.roomline`, `.filters`, `.chip` and `.settings`.
- Look at it at 1280×720, 1440×900, 1920×1080 and on a phone 390px wide.
