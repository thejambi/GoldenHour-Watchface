# Golden Hour

A clock wound around the golden spiral. The hands stretch and shrink to follow
it, and the shaded wedge is the part of the minute already spent.

Pebble Time 2, Time, Time Steel, Time Round, Round 2, Pebble 2 and 2 Duo
(emery, basalt, chalk, gabbro, diorite, flint).

![face](preview/face.png)

## How it draws

`tools/make_dial.py` bakes a dial per screen shape to one byte per pixel: two
bits of ink and six bits saying which second's sector the pixel is in. The
wedge is then one compare per pixel. Each frame is composed as indices in a
dial-sized buffer, hands included, and turned into pixels in `blit()`, the only
code that knows whether the screen is round or one-bit.

- **Color**: ink is antialiasing coverage, so a theme is just eight colors.
- **Round**: the spiral from 12 on is fitted to the circle, not the rectangle,
  whose corners run off the edge. That makes the clock about 18% larger.
- **Black and white**: numerals come from a one-bit rasterizer, the wedge is a
  25% dither, and ink value 2 is a halo that keeps the dither off strokes. 10
  and 11 are dots only; as numerals they fuse.

The scripts need Pillow and Playfair Display (OFL) installed; only rendered
pixels ship.

## Settings

- **Second hand**: every second (default), every 5 seconds, for 30 seconds
  after a shake, or off. While hidden, the wedge follows the minute hand.
- **Colors**: Blueprint, Midnight, Oxblood, Paper, Golden. Black-and-white watches get a
  light background toggle instead.
- **Show date**: off by default; sits in the empty space left of 12.

## Build

```bash
pebble build && pebble install --emulator emery
```

Blueprint's ground is pure `0000FF`: the panel (and `pebble screenshot`'s
correction) renders that as cobalt, while `0055AA` comes out teal.

Store assets and the publish command: [store/PUBLISHING.md](store/PUBLISHING.md).
