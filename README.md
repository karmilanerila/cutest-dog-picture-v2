[![Bounty](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d.svg)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)
[![Rank](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/karmilanerila/cutest-dog-picture-v2/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)
[![Reward](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/karmilanerila/cutest-dog-picture-v2/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)

# Cutest Dog Picture Showdown — V2

A husky puppy sitting in fresh snow at dusk, wearing a red knitted scarf,
big blue eyes looking up, a little snow resting on its head, pine trees and
falling snowflakes behind it.

## How it works

`main.py` is a procedural, standard-library-only Python program. It draws
the whole picture pixel by pixel with its own small scanline rasterizer
(ellipses, polygons, gradients, alpha blending), renders at 2x and
box-downsamples to 768x768 for smooth edges, then encodes the PNG with
`zlib` + `struct` — no Pillow, no other dependencies.

The output is fully deterministic: two runs produce a byte-identical
`entry.png` (768x768, ~40 KB, well under the 1 MiB cap).

## Run it

```sh
python3 main.py
```

It writes `entry.png` to `$MAKEFUN_OUTPUT_DIR` (default `/output`).

## Entry

- Competition: [Cutest Dog Picture Showdown](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d?ref=h379tqrk)
- V2 replaces V1 (golden retriever puppy in a flower meadow) with a
  completely different angle: different breed, pose, setting, props,
  palette, and mood.

## License

MIT — see [LICENSE](LICENSE).
