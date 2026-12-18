---
name: reelfx-gallery
description: reelfx "Gallery" look - the user's own pictures, screenshots or clips stand up in 3D behind the speaker, in their real room, on a curved wall that turns one card at a time on the words; on wide clips the camera first pulls back to make room, and a second row turns the other way above. Uses the cutout. Use when the user wants "cards behind me", "images behind me in 3D", "show my pictures / screenshots / work behind me", "picture wall", or names reelfx gallery.
---

# reelfx Gallery

```bash
reelfx gallery clip.mp4 --images ~/Pictures/art                    # a folder: every picture and clip in it, in name order
reelfx gallery clip.mp4 --images a.png --images b.mp4 --images c.jpg
reelfx gallery clip.mp4 --images art --words "EVERYONE,CREATOR"    # the wall comes up on these words
reelfx gallery clip.mp4 --images art --no-render                   # build + snapshots, then edit build/plan_gallery.json
```

## Pictures

- 6 to 12 look best; the most is 24. Four or more give a second row on vertical video. With none, moments from the video are used.
- Cards are 4:5 and crop to fill: keep the subject near the middle. Mix light and dark pictures so neighbours stand apart.
- Only use pictures the user owns or may use. Free ones: CC0 or CC BY (CC BY needs the artist's name in the post's caption).

## The plan (`build/plan_gallery.json`, times in output seconds)

- `walls`: `[{t0, t1, steps, first}]`. 4 to 5 seconds each, with at least 2.5 seconds of the speaker alone in between.
- `steps`: when the wall turns by one card. Put them on word starts, about one a second.
- `first`: which picture stands in the middle first (0 = the first one).
- `pull`: how far the camera goes back on wide clips (default 0.6; 1 = not at all). Vertical clips never pull back.

## Check the frames

The face is never covered (the cards are behind the cutout). Look at the hair edge over bright cards, and that the important
pictures are not the ones hidden behind the head: change `first` if they are.
