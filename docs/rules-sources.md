# Rules and sources

Where each rule, card and picture comes from, and which values are our own.

## Base game and Leaders

The rules follow the second edition: the base rules, the chain sheet, the effects, the Leaders effects and the Cities effects. The expansions were also checked against the publisher's rulebooks for [Leaders](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-leaders/en/7le-en02-rules-159889321597WYA.pdf), [Cities](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-cities/en/7ci-en02-rules-1598902741Hvn9n.pdf) and the [Wonder Pack](https://desktopgames.com.ua/games/647/7_wonders_wonder_pack_rules_en.pdf). Where an older sheet disagrees about timing, the [publisher's FAQ](https://www.rprod.com/en/7-wonders/faq) decides, for example about who builds from the discards first with Solomon.

| Case | What the game does |
| --- | --- |
| Building from the discards | Optional, because the [base rules](https://officialgamerules.org/wp-content/uploads/2025/03/7-Wonders-Rulebook-EN.pdf) say the player "can" do it |
| Rome, Night side | The extra Leader is optional, because the [first edition](https://play.7wonders-online.com/assets/rules/leaders.pdf) says the player "can immediately put in play an extra Leader" |
| Leaders in hand | They leave after the recruitment of Age III, except with the Night side of Rome. Selling or burying one is possible only while recruiting |
| Hatshepsut | A purchase that costs nothing after a discount still counts |
| Berenice | She adds 1 coin to income from the bank, once per turn |
| Telesilla | Gains come before the tokens are returned |
| Babylon | The last card of an Age has a turn of its own, after everyone's sixth card |

The game does not have the rules of the first edition. Its tests cover every card and both sides of every board, but not every combination of them. If something differs from your printed copy, please [report it](../CONTRIBUTING.md).

## Cities

Dive and Gambling Den pay the two neighbors, as on the publisher's effects sheet. The costs and points of Byzantium follow the printed board, as shown on the [fan wiki](https://7-wonders.fandom.com/wiki/Byzantium).

## Edifice

The rules, pawn counts, debt values and both Day boards follow the publisher's [rulebook](https://cdn.svc.asmodee.net/production-asmodeeca/uploads/2023/01/7ED_EN02_Rules.pdf), [effects sheet](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-edifice/7ed-en02-effects-description-1674056739jgWJn.pdf) and [FAQ](https://www.rprod.com/en/7-wonders/faq). Costs, rewards and penalties of the single cards also come from card photos and lists in the [Wargamer review](https://www.wargamer.com/7-wonders/edifice-review), [A Wargamers Needful Things](https://www.awargamersneedfulthings.co.uk/2023/08/7-wonders-edifice.html) and the [fan wiki](https://7-wonders.fandom.com/wiki/Edifice_Cards).

The penalties of Artisan District, Factory, Amphitheater and Agora, the reward of Concentric Castle and the Night sides of Carthage and Ur follow photos of the printed cards and boards in the [Spellenwijs review](https://www.spellenwijs.nl/7-wonders-edifice-review/).

No public source I could read gives the penalty of Money Changer. Ours is 2 coins. Correct it in [edifice.json](../seven_wonders/engine/cards/data/edifice.json) if you have the box.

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
- A copied Leader works like a recruited one, but does not count as a Leader in your city. One that acts when recruited, such as Nitocris, acts when copied.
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

- The rules engine, the server, the website, the C version and the training kit are part of this project. The Python rules engine includes code under its own [MIT license file](../seven_wonders/engine/LICENSE).
- Base deck and chains follow the supplied list. The seven base boards, costs, player thresholds, chains, guilds and effects include second-edition updates. Additional cost and board checks used [Armanvr/wonders](https://github.com/Armanvr/wonders/tree/main/packages/game-data/src). The reference sheets, rulebook examples and game pieces came from the supplied PDFs. [Figtree](../web/css/figtree-license.txt) is bundled locally.
- Cities, Leaders, Wonder Pack, [Edifice](#edifice), [Promos](#promos), [Tower of Babel](#tower-of-babel) and [Armada](#armada) are optional. Some Edifice values are our own. Armada rooms with 4 or 6 seats can also play in teams of two. Leaders enables Abu Simbel and an optional set of 15 Expert Leaders. With both Leaders and Cities, you can also toggle six Cities Leaders.
- Card fronts use full or partial rulebook examples where available. Cropped examples extend the scene below the printed band. Other cards use locally bundled generated paintings, including 55 Leader portraits, 42 Cities scenes, 24 Armada cards and 27 Islands. Sound effects are bundled WAV files. The Leaders' voices are made with ElevenLabs by a script, and no real voice is copied. [voices.js](../web/js/voices.js) gives the source of every line. Leaders named after modern people have none. The music of the open-source copy is original and synthesized by [compose_music.mjs](../tools/compose_music.mjs). The seven base Day boards use full illustrations from the rulebook. The Night boards, the Day boards of Petra, Byzantium, the Great Wall, Stonehenge, Manneken Pis, Carthage, Ur and Siracusa, the Edifice and Armada pictures and all Leader portraits except Amytis are paintings generated with Azure OpenAI. Abu Simbel uses its printed art on both sides. For Telesilla, opponents choose which victory value to give up when more than one is available. Cities players pay a coin loss with coins, or press a coin to take 1 debt instead, as the [Cities rules](https://cdn.svc.asmodee.net/production-rprod/storage/downloads/games/7wonders-cities/en/7ci-en02-rules-1598902741Hvn9n.pdf) allow. Mandatory debt and losses with no coins left resolve automatically. Bots and expired timers spend available coins first and return the lowest victory value. Science substitutions are optimized automatically.
