# Design

World: A VALORANT coach's desk the night before a match. The minimap is the instrument everyone reads: Haven in its fixed orientation, three sites, with the callouts the game itself uses (valorant-api.com lists 21 for Haven: A Long, A Sewer, A Garden, A Tower, B Site, B Back, Mid Window, Mid Courtyard, Mid Doors, C Long, C Garage, C Window, C Cubby, C Link and so on). The round clock counting down from 1:40. The ability bar at the bottom of the HUD, four key caps (C, Q, E, X). The Spike going down at a site. The VOD paused and scrubbed back ten seconds. A whiteboard or planner tool with circles for players and lines for runs, the X and O habit borrowed from football, and the broadcast telestrator drawn over a frozen frame. The one-page plan printed on A4 and taped beside the monitor. Riot's own line for Haven: "Beneath a forgotten monastery, a clamour emerges from rival Agents clashing to control three sites."

## Direction
The whole screen is Haven seen as the minimap shows it, in the game's own orientation: sky blue fills the screen as the solid walls, the walkable floor is cut into it in flat ink, and real attacker runs draw themselves along the floor as thin white lines that end in a filled square (Spike planted) or a flat bar (no plant). The headline is painted in heavy condensed lettering on the biggest blue wall mass beside the live lane, the round clock sits at the top edge, and a row of big ability key caps sits at the bottom edge where the HUD puts them. Yellow appears only on rounds the defence stopped, so when a key is held the lane changes colour and nothing else on screen competes with it.

## Signature
Hold the key. The page opens on the push with the most rounds behind a verdict today: C late, Dark Cover, 78 rounds with the smoke against 199 without (all figures read from pooled.json at build, never typed in).

Beat 1, already alive: the no-response rounds run up C Long in white, each line drawing over about 1.2 s, 40 ms apart, in arrival order while the round clock at the top ticks through the same seconds. Each line ends in its mark, and a tick drops from the end of the line into one of three painted bins at the site: planted, defence held, attackers wiped the defence. The ticks land with a small bounce and stack. Then it loops.

Beat 2, first touch: press and hold the key cap marked E, Omen smoke (Dark Cover), with a thumb, or hold E on a real keyboard. The cap sinks 4 px. The white lines pull back down the lane to spawn in 400 ms, the bins empty, and the 78 real rounds where a defender threw that smoke in the seconds before arrival pour in fast (600 ms each, 15 ms apart). Every round the defence held turns yellow and gets its bar. The bins refill and the painted attacker win figure rolls to the new value. Let go and the unanswered rounds come back. The thumb is the comparison: down is with, up is without, inside the same fair rounds.

Beat 3, payoff: after one full hold the verdict is painted across the floor in the build's own words, with the gap, the 95% range and both round counts, and a short line that the newest rounds have not been read yet. The other keys for this push slide up beside the first, each with its verdict. Hold one marked no clear effect and the lines swap but nothing turns yellow. Hold the one that went worse and the planted bin grows. Then "Pick the opponent" draws that team's own rounds thick over the faint pool and gives the build's line on how they differ, or "too few rounds to tell", and "Print the plan" gives the existing A4 page. The screenshot is the lane full of yellow bars with the verdict and counts on the floor.

The smoke is never drawn at a spot on the map, because the data does not prove where it landed. Tap also toggles for people who cannot hold. With reduced motion the two states swap with no drawing. Sound is off by default with a visible switch by the clock: a soft Web Audio noise puff on press and one click per tick landing, made in code, no game audio. Canvas 2D, a few hundred pre-sampled lines, smooth on a phone. If the GRID terms check says single paths cannot be public, draw the same number of lines along one centre line per outcome and label them "drawn from counts".

## Mascot
The Spike, drawn as our own plain ink wedge at the site, not Riot's art. It stands upright and ticks once a second while the planted bin holds most of the rounds. As a held key fills the lane with yellow it tips and lies flat on its side. On the response that went worse it stands taller and ticks faster. It says nothing. It is the stake of every round, so its posture is the result at a glance for someone who has never played.

## Hook
411 answers tried on Haven. Four held up.

Under it: Hold a key and watch the real rounds change. 396 pro games, fair rounds only. The four are not yet checked on the newest rounds.

(411 is 4 held up, 13 only cut plants, 1 went worse, 14 no clear effect, 379 too few rounds, from the last core run. Print all of these from pooled.json and facts.sh so the line moves if the count moves.)

Also offered: Hold the smoke. 78 real rounds answer. | 378 of our stops were attacker wins. Removed.

## Tokens
- Paper #2EA9E6 sky blue, flat, fills the screen as the walls of the map. Floor is the ink colour. Unanswered runs and lettering on ink are #F6F8F9. Noise and too-few-rounds are flat grey #7E8B96.
- Ink #0C1520
- Accent #FFE234. Its one job: A round the defence stopped, and nothing else: the yellow runs and their bars, the block behind the held up verdict, and the same rows on the printed plan. Buttons, links and focus rings are never yellow.
- Display type: Archivo (@fontsource-variable/archivo), weight 800 at narrow width (wdth about 70) for the painted headline, the verdict on the floor, the key cap letters, the clock and the counts. Confirm on install that the package ships the width axis (wdth.css or full.css). If it does not, use @fontsource/archivo-narrow at 700.
- Text type: Archivo, same family, normal width, weight 500 for callout names, the line under the headline, ranges and notices. Tabular figures on every number.

## First screen
Phone, 390 wide: the map is zoomed to C Long and C Site in the game's orientation and fills the screen edge to edge, about half blue wall and half ink floor, with the white runs already drawing up the lane. Biggest thing first: the headline painted on the blue wall mass beside the lane, four short lines, with the one line under it. Next: the key cap E, Omen smoke (Dark Cover), about 96 px tall, bottom centre in thumb reach, with the words "hold" above the letter. It is the one button and it reaches a result. Then the three bins at the site with their ticks and the attacker win figure, the Spike, the round clock and the sound switch at the top edge, and small callout names (C Long, C Site, C Garage). Under 60 words in total. Nothing else. Team pick, the other keys and the plan appear only after the first hold.

Laptop: all of Haven in its standard orientation, edge to edge, so the three sites are visible at once. The C lane is live. The top pushes on A and B show as faint still lines with their callout names and can be clicked to move the scene there. The headline sits on the large wall mass between the lanes at about 9 percent of screen height per line. The key caps sit in a row at bottom centre like the HUD, and holding E on the keyboard works. Clock top centre. "Pick the opponent" is plain text at bottom right. No panel, no table until the plan.

How it serves the Design criterion: the first screen is the product's own first step, not a page about it. The same map carries opponent, push, response and plan in one line, with one colour meaning one thing all the way to the printed page, so a judge sees a finished tool and never a proof of concept with tabs.

## Avoid
- VALORANT red on dark navy, Riot agent or ability artwork, and any neon esports look. The art is not ours.
- Drawing a smoke or wall at a spot on the map, or letting the visitor drag utility. The data does not prove landing spots and the brief rules it out.
- The old team line (pushed through 7 of 9) or any figure typed by hand. Every number on screen is read from pooled.json or facts.sh, with the note that the newest rounds are unread.
- Opening on the table, a team picker or a row of tabs. They come after the first hold, on the same map.
- Rotating Haven to fit a phone, or adding chalk and paper texture. Coaches know the map one way up. Zoom to the lane instead and keep every surface flat.

## References (study, never copy)
- [valorant-api.com maps endpoint (Haven minimap and callouts)](https://valorant-api.com/v1/maps). Take: The real instrument. Haven's displayIcon, its transform (xMultiplier 7.5E-05, yMultiplier -7.5E-05, xScalarToAdd 1.09345, yScalarToAdd 0.642728) and the 21 callout names. Use these names as the only lettering on the map, in the game's wording, so a coach reads it without a legend. Leave: The grey icon as delivered. Redraw the walkable shape as a flat ink floor so it is ours and reads at phone size.
- [Riot, VALORANT maps page (Haven)](https://playvalorant.com/en-us/maps/). Take: Three sites is the fact that makes Haven Haven. On a laptop show all three lanes at once so the choice of push is visible as a place. Leave: The game's red on dark navy look and all Riot artwork.
- [Football Archaeology, A word on football Xs and Os](https://www.footballarchaeology.com/p/a-word-on-football-xs-and-os). Take: Coaches have drawn two sides with two plain marks since 1889, and the diagram is the argument. Two marks only: a filled square where the Spike went down, a flat bar where the run was stopped. Leave: Chalk texture, hand-drawn wobble and the green board.
- [Telestrator (Wikipedia)](https://en.wikipedia.org/wiki/Telestrator). Take: A line drawn over a frozen play is how sport explains itself to people who do not know the sport. One bright line colour over the scene, nothing else highlighted. Leave: Freehand scribble by the visitor. Our lines are real rounds, not drawings.
- [Bartosz Ciechanowski, GPS](https://ciechanow.ski/gps/). Take: One colour keeps one meaning from the first figure to the last, and the text tells you what to move and what to notice. Our yellow means stopped on the map, on the count and on the printed plan. Leave: The long essay under it. We have one scene and one flow.
- [Nicky Case and Vi Hart, Parable of the Polygons](https://ncase.me/polygons/). Take: The reader's own hand makes the result, so they believe it. The first thing on the page is a thing to press, and the finding arrives as a consequence of pressing. Leave: The cute faces and the sandbox at the end.
- [earth.nullschool.net (about page read, the globe itself is the reference)](https://earth.nullschool.net/about.html). Take: Hundreds of thin strokes on a full-screen canvas make a place feel alive with no chrome at all. Menu text sits small in a corner and the data owns the screen. Leave: The rainbow overlays and the hidden menu. Our controls are big and under the thumb.

Pictures of them: 1-valorant-api-com-maps-endpoint-a.jpg, 1-valorant-api-com-maps-endpoint-b.jpg, 2-riot-valorant-maps-page-haven--a.jpg, 2-riot-valorant-maps-page-haven--b.jpg, 3-football-archaeology-a-word-on-a.jpg, 3-football-archaeology-a-word-on-b.jpg, 4-telestrator-wikipedia--a.jpg, 4-telestrator-wikipedia--b.jpg, 5-bartosz-ciechanowski-gps-a.jpg, 5-bartosz-ciechanowski-gps-b.jpg, 6-nicky-case-and-vi-hart-parable-a.jpg, 6-nicky-case-and-vi-hart-parable-b.jpg, 7-earth-nullschool-net-about-pag-a.jpg, 7-earth-nullschool-net-about-pag-b.jpg
