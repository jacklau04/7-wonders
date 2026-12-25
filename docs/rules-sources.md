# Rules and sources

Where each rule, card and picture comes from, which values are our own, and how the game was compared with the reference site.

## What to try first

Create a **Free choice** room with two bots. Start the match, compare your assigned Wonder’s two sides, and choose Day or Night. Open **Log** beside **Guide**. Leave it open while playing, switch between Ages, then return to **All**. When the game ends, open **My games → Review game log** to check the final cities, even after starting a rematch.

The log shows the public result of each resolved decision. This includes the initial boards and coins, draft passes, construction and its free-build source, bank costs, transfers between players, stage numbers, discards, extra turns, effects, income, balances, debt, diplomacy, military comparisons, token changes, timed-out players and final scores. The status line shows who is still choosing.

The log keeps unconfirmed moves, Leader picks, hidden discards and cards under Wonders private. A card recovered from the discard pile becomes public when built. Trade receipts identify the players and amount paid but do not itemize each resource. The log does not save clicks, chat, rejected attempts or a trace of every internal rule check. The Guide covers costs, chains, player thresholds, effects, board sides and symbols. Old score-only records cannot reconstruct a full review.

## Games observed

I played two complete three-seat games on the [reference site](https://play.7wonders-online.com/) with two Medium bots, second edition and no timer. I checked the results in the site's game log. The online sample covers two settings. The larger automated sweep ran locally.

| Setup | Observations |
| --- | --- |
| Random boards, Free choice, Ephesos B | Won 66–54–53. Across 18 plays I saw purchases from both neighbors, free chains, selling, conflicts and simultaneous production. Vineyard paid 8 including a neighbor’s new Brickyard. Four tablets, three gears and three compasses gave 16 + 9 + 9 + 21 = 55 science. Military −3, treasury 3, Wonder 5 and guilds 6 brought the total to 66. |
| All pick, fixed B, Babylon, Wonder promos, Leaders, Expert and Cities | Placed second with 59 in a 62–59–58 game. Four private Leader picks passed right. I recruited Archimedes, Arsinoe and Sappho. Eight-card hands gave seven regular turns per Age. I observed Babylon’s last-card choice, a flexible science symbol, 38 science points, Raider Fort debt and Great Wall stages built out of order. |
| Local browser, All pick, Ephesus B, two Medium bots | Finished 54–43–41. Checked the science calculation and the Arena entry showing free construction via Dispensary. Also opened a saved Cities and Leaders match, filtered its 34 decisions and checked the Guide and optional Leader sets. |

The reference table uses a fanned hand, discard/build/stage icons, left and right trade choices, stacked city cards, opponent banners, a status and log area, and a final score chart with selectable cities. The local table keeps visible stacks, clickable cities, a separate log panel, payment details and a score breakdown. Its layout and artwork differ. No website artwork was copied in this update.

## Rules checked and changes made

| Area | Local behavior in new matches |
| --- | --- |
| Wonder sides | Free choice waits for each player to see their own board and confirm a side before the clock or hand starts. A fixed side applies to everyone. Exclusive deals reserve every Wonder offered to a player. |
| Chains | Library unlocks Senate and Dispensary unlocks Arena. Removed the incorrect links from Courthouse and Stables. Verified examples including Scriptorium to Library, Workshop to Laboratory and Dispensary to Lodge. |
| Building from the discards | Optional, since the [base rules](https://officialgamerules.org/wp-content/uploads/2025/03/7-Wonders-Rulebook-EN.pdf) say the player “can” do it. |
| Leaders | Draft passes right. Unused Leaders leave after Age III recruitment except for Rome B. Its extra Leader is optional, since the [first edition rules](https://play.7wonders-online.com/assets/rules/leaders.pdf) say the player “can immediately put in play an extra Leader”. Selling or burying a Leader is only for the recruitment phase. Leaders enables Abu Simbel. Hosts can toggle 15 Expert Leaders and, with Cities, six additional Leaders. |
| Timing | A purchase discounted to zero still counts for Hatshepsut. Berenice applies once to qualifying income. Gains precede Telesilla’s token returns. Simultaneous discard builds account for Solomon’s priority. |
| Room controls | Easy chooses randomly, Medium favors immediate gain and Hard adapts to the position and Expert is a trained network. The host can shuffle the other seats outside Draft. |
| Saves | Older rounds keep their recorded rules. Start a new match or rematch for the revisions. Saved reviews are available to participants. |

I used the supplied base rules, chain sheet, effects, Leaders effects and Cities effects. I checked expansion rules against [Leaders](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-leaders/en/7le-en02-rules-159889321597WYA.pdf), [Cities](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-cities/en/7ci-en02-rules-1598902741Hvn9n.pdf) and the [Wonder Pack](https://desktopgames.com.ua/games/647/7_wonders_wonder_pack_rules_en.pdf). For timing conflicts with older sheets, I followed the [publisher FAQ](https://www.rprod.com/en/7-wonders/faq), including the discard priority involving Solomon.

## Remaining differences and limits

- The site offered 13 boards with all observed options on. The local full set has 18 including Stonehenge, Carthage, Ur, Catan and Siracusa. Where the reference paired Babylon’s final decisions, the local game keeps a separate last-card turn following the printed sequence.
- This version supports 3–7 individual players, teams of two with [Armada](#armada), and the revised base rules. It lacks first-edition play and the site's hosted ranking, social and avatar unlock systems. Local bots use their own strategies.
- The site showed Armada and Edifice as “Soon” during the comparison. The local rules for [Tower of Babel](#tower-of-babel) and [Armada](#armada) are below.
- Before Armada, the Guide had 186 card entries with 183 distinct names because three names occur in two Ages. The tests covered every local name, both sides of 17 boards and the 15 Edifices. This does not establish all possible interactions, printing variations, promotional content or online settings.

## Edifice

The rules, pawn counts, debt values and both Day boards follow the publisher's [rulebook](https://cdn.svc.asmodee.net/production-asmodeeca/uploads/2023/01/7ED_EN02_Rules.pdf), [effects sheet](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-edifice/7ed-en02-effects-description-1674056739jgWJn.pdf) and [FAQ](https://www.rprod.com/en/7-wonders/faq). Costs, rewards and penalties of the single cards also come from card photos and lists in the [Wargamer review](https://www.wargamer.com/7-wonders/edifice-review), [A Wargamers Needful Things](https://www.awargamersneedfulthings.co.uk/2023/08/7-wonders-edifice.html) and the [fan wiki](https://7-wonders.fandom.com/wiki/Edifice_Cards).

No public source I could read gives the following values, so they are our own. Correct them in [edifice.json](../vendor/wonders/cards/data/edifice.json) if you have the box.

| Card or board | Our value |
| --- | --- |
| Artisan District, Agora | Penalty: a yellow card |
| Factory | Penalty: a green card |
| Money Changer | Penalty: 2 coins |
| Concentric Castle | Reward: 3 shields |
| Carthage, Night, stage I | 2 wood and 1 clay for 3 points and either 6 coins or 1 shield |
| Carthage, Night, stage II | 3 ore and 1 papyrus for 2 shields and 4 points, or 3 wood and 1 loom for any science symbol and 4 points |
| Ur, Night | Clay and glass for an Age I pawn and 2 points. 2 ore and 1 loom for an Age II pawn and 3 points. 3 stone and 1 papyrus for an Age III pawn and 4 points |

## Promos

The Architects, Gamers, Mourners, Shadow and Engineers guilds, Cédrick & Thomas and Catan follow the publisher's one-page sheets, which also supply their pictures. Costs that the sheets do not show come from the fan wiki. Louis, the Forgers Guild and the Diplomats Guild borrow a picture from another card.

Catan needs Leaders here for both sides. The printed Day side works without it.

The cards below came later. Games saved before them are still dealt without them. Each borrows a picture from another card.

| Card | Cost | Source |
| --- | --- | --- |
| Courtesans Guild | Wood, clay, glass, loom | Effect and card picture in the [first-edition Leaders rulebook](https://play.7wonders-online.com/assets/rules/leaders.pdf), page 9. Two card lists agree on the cost: [one](https://forum.dominionstrategy.com/index.php?topic=6977.0), [two](https://forum.dominionstrategy.com/index.php?topic=6697.0) |
| Societas Pictorium | 2 stone, 2 clay, wood | [Photo of the card](https://pub-8d43c93fba3940d5865160edc0390db3.r2.dev/7_wonders_societas_pictorium_guild_promo_card_a641292003.jpg) and its [BoardGameGeek page](https://boardgamegeek.com/boardgame/381494) |
| Stevie | 1 coin per resource of the stage | [Translated promo sheets with card pictures](https://tarsasjatekom.hu/tarsasjatek-szabalyok/7Wonders%20-%20Promok.pdf) and [BoardGameGeek](https://boardgamegeek.com/boardgameversion/108535/spielbox-english-edition) |
| Esteban | 5 coins | The same promo sheets. The effect matches the [Japanese sheet](https://omt.sub.jp/filez/game/7Wonders_Leaders_promo_jpn.pdf) |
| Wil | 3 coins | The same promo sheets and [BoardGameGeek](https://boardgamegeek.com/boardgameexpansion/156119/7-wonders-leaders-wil) |
| Nimrod | 3 coins | The same promo sheets and the Japanese sheet |

The sheets leave these cases open, so the choices are our own:

- The Societas Pictorium does not count white cards, like the Archives in Edifice.
- Stevie also charges the coins that a stage costs on top of its resources. A player who copies him with the Courtesans Guild pays the same price and may decline.
- Esteban cannot freeze the last turn of an Age, when no hand is passed.
- Leaders discarded for Wil go under the pile, so nobody draws them back. In teams, a partner is not an opponent and gives up nothing.
- Nimrod pays for the tiles his owner lays, not for everyone's.

## Tower of Babel

All 24 tiles follow the publisher's rulebook. The page draws them with the game's own symbols. The second half of the Babel box, the Great Projects, is not included because Edifice covers the same idea.

The rulebook leaves two cases open. A tile laid on the last turn of an Age already counts for the war that follows. A tax also applies to a card built for free with an ability, because the ability only replaces the cost.

## Armada

The [second-edition rulebook](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-armada/en/7ar-en02-rules-1598904236sa0W2.pdf) and [effects sheet](https://play.7wonders-online.com/assets/rules/2nd/armada-effects.pdf) describe the four fleets, and pages 10 to 12 of the rulebook the team variant for 4 and 6 players. Rooms can turn it on when they use Armada. With Cities, Diplomacy follows the team rules on pages 6 and 7 of the [Cities rulebook](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-cities/en/7ci-en02-rules-1598902741Hvn9n.pdf).

Partners may show each other their hand and Leaders, so the game always shows them. The rulebook does not mention Babel tiles or offered Islands, so those stay hidden. Partners also share a private chat for the length of a game, because the rulebook lets them talk freely.

- The seven Shipyards are the printed ones of the second edition. The publisher shows which boards it holds in [this picture](https://undecent.fr/wp-content/uploads/2020/12/armada-eclate-1594909880SW21t.png). We read their costs from the rulebook and from photos in reviews: [1](https://www.jedisjeux.net/article/seven-wonders-armada), [2](https://undecent.fr/2020/12/05/test-comparatif-7-wonders-nouvelle-edition-et-ses-3-extensions-cities-leaders-armada-vs-version-2010/), [3](http://boarddelights.blogspot.com/2019/03/7-wonders-armada.html), [4](https://www.lelabodesjeux.com/2019/01/10/test-7-wonders-armada/), [5](https://www.paperblog.fr/8815031/7-wonders-armada-embarquez-pour-cette-nouvelle-extension-chez-repos-production/), [6](https://boardgame-replay.com/archives/review-7wonders_armada-191031.html). On one board the publisher's picture shows ore as the first green step where every photo shows clay, and we use clay.
- Games saved before the printed Shipyards were known keep the boards they were dealt.
- As printed, Pier boards the player to the right of your right neighbor. Boarding adds a land battle, even with Diplomacy.
- The game automatically chooses the highest score when the most common science symbols tie and when picking Rainbow Island’s card color.
- With Edifice, one Wonder stage can either join the project or pay for naval construction. You cannot do both on the same stage.

The pictures of the 24 Armada cards, the 27 Islands and both sides of Siracusa are paintings generated with Azure OpenAI from each name and effect. They are not the printed illustrations.

## Where the engine, cards and pictures come from

- The rules engine adapts [Patrick Godau's wonders](https://github.com/godaup/wonders/tree/b0722fade626855d4fe26493b034a43f35a53547) at revision `b0722fa`. Its MIT notice is in [vendor/LICENSE](../vendor/LICENSE). We removed its training code, plug-ins and translations, and added the second edition, four expansions, teams and the C version. The server, website, saves and tests are our own.
- Base deck and chains follow the supplied list. The seven base boards, costs, player thresholds, chains, guilds and effects include second-edition updates. Additional cost and board checks used [Armanvr/wonders](https://github.com/Armanvr/wonders/tree/main/packages/game-data/src). The reference sheets, rulebook examples and game pieces came from the supplied PDFs. [Figtree](../public/OFL.txt) is bundled locally alongside [Bricolage Grotesque](../public/type/LICENSE-bricolage.txt).
- Cities, Leaders, Wonder Pack, [Edifice](#edifice), [Promos](#promos), [Tower of Babel](#tower-of-babel) and [Armada](#armada) are optional. Some Edifice values are our own. Armada rooms with 4 or 6 seats can also play in teams of two. Leaders enables Abu Simbel and an optional set of 15 Expert Leaders. With both Leaders and Cities, you can also toggle six Cities Leaders.
- Card fronts use full or partial rulebook examples where available. Cropped examples extend the scene below the printed band. Other cards use locally bundled generated paintings, including 55 Leader portraits, 42 Cities scenes, 24 Armada cards and 27 Islands. Sound effects are bundled WAV files. The Leaders' voices are made with ElevenLabs by a script, and no real voice is copied. [voices.js](../public/voices.js) gives the source of every line. Leaders named after modern people have none. The music of the open-source copy is original and synthesized by [compose_music.mjs](../scripts/compose_music.mjs). The seven base Day boards use full illustrations from the rulebook. The Night boards, the Day boards of Petra, Byzantium, the Great Wall, Stonehenge, Manneken Pis, Carthage, Ur and Siracusa, the Edifice and Armada pictures and all Leader portraits except Amytis are paintings generated with Azure OpenAI. Abu Simbel uses its printed art on both sides. Expansion behavior has not been audited against every printing. For Telesilla, opponents choose which victory value to give up when more than one is available. Cities players pay a coin loss with coins, or select **Keep coins and take debt instead**, as the [Cities rules](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-cities/en/7ci-en02-rules-1598902741Hvn9n.pdf) allow. Mandatory debt and losses with no coins left resolve automatically. Bots and expired timers spend available coins first and return the lowest victory value. Science substitutions are optimized automatically.
