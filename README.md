# World's Worst Guard Dog: The Snack Heist

[![make.fun · u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)
[![rank](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/verrydimah-cpu/guard-dog-snack-dec20/rank.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)
[![reward](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/verrydimah-cpu/guard-dog-snack-dec20/reward.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/leaderboard?utm_source=github&utm_medium=reward)

A wordless comedy picture for the make.fun bounty of the same name: a big,
dopey guard dog in a tilted guard cap proudly shoves the cookie jar across
the kitchen counter toward a tiny raccoon, who sits in the lamplight hugging
a stack of cookies with its cheeks stuffed. Hearts, a wagging tail, a paw on
the hip — the worst guard dog on duty, and clearly delighted about it.

`main.py` draws the whole scene deterministically with nothing but the Python
standard library: a tiny software rasteriser (scanline polygon fills,
Catmull-Rom spline blobs, capsule limbs) renders at 2x and box-downsamples to
a 1024x1024 PNG at `/output/entry.png`. No words, labels, or speech bubbles
anywhere in the picture; the faces and poses carry the joke.

Run it with:

```sh
python3 main.py
```
