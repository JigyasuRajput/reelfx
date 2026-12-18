---
name: reelfx-room
description: reelfx "Room" look - on the key lines the camera pulls out of the video into a soft dark 3D room made from the footage itself; the clip hangs there as a card, the line types itself in glowing letters above it, and 3D tiles (icons, numbers or the user's pictures) light up as they are said, then the camera swings across the tiles and dives back in. Fast - no cutout. Use for lists, tips, steps, explainers and stories with numbers, or when the user says "3D room", "3D cards / tiles", "typing text in 3D", or names reelfx room.
---

# reelfx Room

```bash
reelfx room clip.mp4                                       # scenes and tiles picked for you
reelfx room clip.mp4 --words "FRIENDS,EVENTS"              # words that get a tile
reelfx room clip.mp4 --cards '[{"word":"friends","icon":"people","label":"friends"},{"word":"15","text":"15+","label":"years"}]'
reelfx room clip.mp4 --images shots/                       # your pictures on the tiles instead of icons
reelfx room clip.mp4 --palette ice                         # white | ice | lime | amber
```

## Cards (what makes it good)

With `--cards` you decide the scenes: cards said within about 4.5 seconds share one, at most 3 in each.

- `word` is copied from the transcript: the tile lights up when it is said. Keep the cards in spoken order.
- `icon`: people person money chart clock video camera plane phone laptop code spark bulb heart star fire globe calendar check
  lock chat book music tool. Or `text` instead: a number, at most 6 characters (`3`, `15+`, `₹0`).
- `label`: at most 12 characters.
- Pick concrete things (people, money, places, numbers), never filler. Leave at least 6 seconds between groups: the speaker's
  face full screen is the rest between the rooms.

## The plan (`build/plan_room.json`, times in output seconds)

`scenes`: `[{t0, t1, side, tiles: [{t, icon or text, label}]}]`. 4 to 5.5 seconds each; `side` (-1 or 1) is the way the camera leans.
Edit, then run the same command without `--replan`, `--words` or `--cards` (those write a new plan).
