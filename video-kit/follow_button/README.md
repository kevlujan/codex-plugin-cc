# Follow button end card

An animated "Follow → Following" button for the end of @pbkev_ Reels. It's modeled on Instagram's own follow-button flip from Kevin's screen recording (2026-12-11), redrawn from scratch, so no real profile, avatars or names appear in it.

**Timeline (2.6 s by default):**

| Time | What happens |
|---|---|
| 0–0.4 s | The button pops in with a small overshoot; the handle fades in above it |
| 0.4–0.95 s | A shine sweeps across the blue "Follow" button |
| 0.75–1.05 s | A fingertip comes in and presses the button, which squishes slightly |
| 1.05 s | It flips to the dark "Following ⌄" state, with a sparkle burst (gold, white and blue) and a ripple ring |
| After the flip | A gentle bob; the sparkles are gone by about 1.9 s, and everything fades out over the last 0.25 s |

**Colors:**
- Blue `#3C51FD` and gray `#252830`, sampled from Instagram's button
- Gold `#E8C27A`, the house caption accent

## Make it

```bash
python3 -I make_follow_button.py follow_button_pbkev.mov            # @pbkev_, 2.6 s
python3 -I make_follow_button.py out.mov --handle "" --dur 3.0      # no handle, longer hold
```

The output is a transparent ProRes 4444 `.mov`, 1080×620. Rendering takes about 20 s.

## Put it in a Reel (1080×1920)

Place the button inside the safe zone (y 285–1330), not near the bottom, where Instagram's caption bar covers it. With the usual layout (video strip at y 680), `overlay=0:180` puts the handle at about y 420 and the button at about y 540, above the video:

```bash
ffmpeg -i reel.mp4 -itsoffset <start_seconds> -i follow_button_pbkev.mov \
  -filter_complex "[0:v][1:v]overlay=0:180:eof_action=pass,format=yuv420p[v]" \
  -map "[v]" -map 0:a -c:v libx264 -crf 18 -c:a copy out.mp4
```

Start it about 3 s before the end, so the flip lands with roughly 2 s still to go. If the top already holds end text, move that text or show the button after it.
