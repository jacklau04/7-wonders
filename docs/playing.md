# Playing

How the rooms, the table and the scores work. For the rules of the game itself, open **Rulebooks** or **How to play** on the site. To start a server, see [Hosting](hosting.md).

## Dealing the Wonders

- **Limited choice** gives each seat an exclusive selection of two or three Wonders. Day and Night are sides of the same board. The whole selection is reserved, even after the player picks. Change your pick until play begins. Choices stay private until the host starts. Leaving frees the seat for a replacement. Each rematch shuffles the boards again.
- The setup screen lists available boards and limits seats to fit the deal. The base game has 7 boards, enough for 3 players with 2 choices each. Cities adds Petra and Byzantium, Leaders adds Rome and Abu Simbel. Wonder Pack adds Great Wall, Stonehenge and Manneken Pis. Edifice adds Carthage and Ur. Promos adds Catan when Leaders is on. Armada adds Siracusa. All expansions together give 18 boards, enough for 7 seats with 2 choices each or 6 seats with 3 each. Bots also get an exclusive selection.
- **Random** deals boards when play starts. **Free pick** lets everyone select a board. Side A is Day and Side B is Night.
- **Draft** starts when at least three seats are filled, every guest is ready and the host starts it. Everyone is dealt their own three Wonders and keeps one, all at the same time. Offers and picks stay private, and you can change yours until the last person has chosen. With fewer Wonders than that, offers shrink to two. If there are not even two per person, such as four people with the base game only, players choose in turn. Bots receive remaining boards. If someone leaves during the draft, it starts over.
- Choose **Free choice** to let each player pick Day or Night privately after everyone has a Wonder. Right-click a Wonder in the lobby to preview both sides. During setup, inspect stage costs and effects, then choose a side. You can change it until the last player confirms. The first hand and timer wait for everyone. Choosing **Side A** or **Side B** in room settings fixes the side for all players.

## In the waiting room

- Set each bot to **Easy** for random choices, **Medium** for immediate gains, **Hard** for an adaptive strategy, or **Expert** for the trained [neural network](../native/README.md), which plays with every expansion. A server can [keep Expert to its owner](hosting.md#choose-who-can-use-the-expert-bot), as the online site does. Seats are drawn at random when a game starts, also after a rematch. Under **Seat order** the host can choose **As they joined** instead and use **Shuffle seats** in the room.
- While everyone waits, the room lists its **Game options** and the host can select **Change** to edit all of them, including the name, seats and password. After a rule change the guests get ready again. A new Wonder assignment, or new expansions or seats with **Limited choice**, clears the Wonders already picked.
- A waiting room closes after 10 minutes with nobody in it. A game that has started is kept, but only its players and admins see it in the lobby while it is empty.
- The host can offer a rematch after scoring. Return to the lobby, select Wonders and ready up again.

## Your turn

- Select a card for its cost, when each effect applies, and the payment options, Wonder stages or discard action. **If you build it now** shows what the card is worth with the table as it stands, such as the cards your neighbors have, your next science score or the coming conflict. A faded stage shows what you still need after available trades. Once you can pay, select the stage to bury that card and build it.
- The bottom of each card shows the cheapest legal build. **Trade** pays neighbors, **Pay** includes a bank cost, **Chain** uses a previously built card and **Ability** uses a special power. A dimmed card with a red × shows **Already built**, the missing materials or the additional coins needed. Where several resource combinations are possible, the hint shows one minimal shortage. Hover over a card or stage for a quick explanation. Right-click a card to inspect it without making a move. In the action window, use the arrow buttons or the Left and Right keys to browse your hand. Your choice stays the same until you select an action.
- When you can buy from either neighbor, the card window lists every split with the resources and coins for each one, cheapest first. Prices use production available at the start of the turn.
- Everyone chooses privately. Other players show **Choosing…** or **Done**. Point at **2 of 4 done**, or tap it, to see who is still choosing. **Ping** in that list calls a player with a message, a bell and a blinking tab title. It also works in the waiting room, in the draft and while choosing Day or Night. Until the last person has chosen you can open another card and take it instead, or select **Undo choice**. With only bots, the next turn starts immediately.
- **Turn timer** is off by default. The other settings show a countdown. When a player runs out of time the server takes the first legal action for them on the next room update. If everyone goes offline the server waits for someone to reconnect before checking deadlines.
- On a phone your whole hand stays at the bottom of the screen while you scroll the table above it. Tap a card to open it, and tap a neighbor for their whole city. It works upright and on its side. To open the game like an app, choose **Add to Home Screen** in the browser's share menu or main menu.

## Reading the table

- On a wide screen both neighbors stay open beside your city, with their buildings, how the coming conflict stands and what you can buy from them at your price. A gold outline marks what they just built. Smaller screens show a summary. Select any player for the whole city and use the tabs or arrow keys to move around the table. **Shields** is strength for the next military conflict. **Military VP** and **Science VP** are points already scored, and **Conflict** shows how the coming one stands. The number on each colored stack counts buildings. Your own numbers are in the bar above your board, including production only you can use. A check mark on a tucked card shows a completed stage.
- Each player panel shows coins, military strength, science points, individual victory and defeat tokens, and production. Select a city for its structures and score breakdown. **Rulebooks** opens the supplied PDFs.
- Built cards stack behind the Wonder. Raw and manufactured resources share the left pile. Commercial, military, science and civilian cards each have their own pile. Select a card for cost and chain details. The piles update after all players have chosen.
- Select the Wonder artwork to zoom in and read its stage costs and rewards. Coins and conflict tokens sit on the board. Completed stages have a card back below them. The buried card name stays private.
- City details, standings and saved scorecards use the card colors alongside category names. A brown pyramid marks Wonder points. Gold and burgundy circles mark treasury and debt.
- **Last turn** above your city shows what everyone just played, with your trades and the end-of-Age military results. **Scores** shows what everyone would score if the game ended now. **Sound** in the menu turns on music, effects and their volume. The music follows the game, with one piece for the lobby and each Age, or stays on one of four other pieces. It keeps playing while you are in another tab and goes on where it stopped. Sound is off until you turn it on, and the setting stays in this browser. Animations respect reduced motion.

## Scores, logs and replays

- Open **How the points add up** below the scoreboard for science counts, sets and treasury calculations. Science counts reflect the best assignment of flexible symbols. Points and then coins determine ranks.
- Open **Log** during play to read every choice with its price, who was paid and what it gives. Filter it by Age, or to yourself and your neighbors. It updates as turns resolve. **Save** downloads the log as a text file.
- Select **Watch replay** on the final standings or in **My games**, or **Replay** in the log, to step through a game. The arrow keys move one step and the space bar plays or pauses. It shows each city as it stood after that step. **Standings** ranks the players at that step, above a chart of everyone's points. Point at the chart to read a step and select it to go there. Older games get the chart too, except when Stonehenge scored for a buried card. **My games → Game log** reopens the log of a completed match, including its final cities, after a rematch. Older scorecards may have no log, and games finished before version 1.9.0 show points only at the end. Secret picks, discarded card names and buried card names stay hidden.
- Use **Card guide** (**Guide** at the table) to look up a card by name, cost or effect, compare both sides of a Wonder or check a symbol. See [comparison and test notes](rules-sources.md) for rules decisions and remaining differences.

## Leaving and coming back

- **Leave** hands your seat to a bot at once. If you go offline for three minutes while the table waits for you, a bot also plays for you. Open the game again from the lobby to take your seat back. The log marks the moves a bot made, and the result still counts as yours. If everyone leaves, the game waits. A rematch drops players who left.

## Your profile

- Select **Profile → Edit profile** to change your name, upload a photo or choose a painted portrait. You log in with the new name from then on. The browser cuts a photo to a small square before it is sent, and everyone at your tables can see it. Use **React** at the table to send a temporary reaction to seated players. **My games** stores completed scorecards for new matches. **Leaderboard** ranks accounts by an Elo rating that starts at 1500. Every game counts as a match against each opponent: half is who placed higher, half is the difference in points. Beating a stronger player earns more, and the first ten games move a rating faster. Bots have a hidden rating for each level, so repeated wins against an easy bot soon earn little. It also shows the latest places, wins, average and best points. A shared victory counts as a win for each tied winner. Admins can select **Reset leaderboard** to start counting from now. Finished games stay in the match history, and **Count all games** undoes the reset.
- Under **Profile → Edit profile → Social profiles** you can add your LinkedIn, X, Instagram and GitHub. Type your name there or paste the link. Everyone with an account sees them beside your name in the waiting room and on the leaderboard. Empty a field to remove it.
- **Profile → Change password** needs the current password and signs out your other devices.

## For admins

- Admins see **Close** beside every unfinished room in the lobby. It ends a running game without a result. Whoever runs the server can [make someone an admin](hosting.md#look-after-the-accounts).
- Open **Lobby** or **My games** and choose the red **Delete** beside a room. Only admins see red buttons, and only admins can delete or restore games. Check the name and code, then type DELETE to confirm. This applies to the whole room, including rematches. Players lose access while the room is deleted and its results no longer count in the leaderboard.
- **My games → Deleted games → Restore** brings the room back with the same code, turn, scores, chat and logs. Turn timers pause during deletion. Deleted games stay on disk until you remove them permanently.
- **Delete forever** asks for DELETE again. It erases the room save, its review files and room chat on this server. Separate backups are unaffected.
- Choose **Version history** in the lobby for the running client version, release dates in your time zone and a summary of changes. Dates refer to the release, independent of when you installed it.
