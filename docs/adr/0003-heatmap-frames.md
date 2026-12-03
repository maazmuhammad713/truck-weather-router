# 0003 — Heatmap: precomputed frames on a canvas source

**Status:** accepted (replaces the planned deck.gl layer)

## Context

The timeline shows weather risk around the trip for each of the next 48 hours. Dragging the
slider or playing it has to feel instant, and it mustn't re-render the map or the React tree.

## Decision

**The server sends everything once.** `POST /weather/corridor/` returns a grid of cells and,
for each hour, one value per cell:
- risk level
- wind
- rain
- snow

The values sit in frame-major arrays (`levels[hour][cell]`). Cells sit on a fixed global
lattice, so nearby requests reuse cached forecasts. Gzip shrinks the response by about 90%.

**The client draws frames, not layers.**
- The grid is converted once into typed arrays, with a 256-entry colour table per metric.
- Each frame is painted with `putImageData` into a small canvas, one pixel per cell. A MapLibre
  canvas source stretches it over the map, and the GPU's linear filtering turns it into a
  smooth field. Between whole hours the two neighbouring frames are blended.
- The timeline lives in a zustand store that the heatmap and the truck marker subscribe to
  directly. Moving the slider only re-renders the small timeline panel.
- The canvas source updates only briefly after each draw, so texture uploads stop when the
  heatmap is still.

**Why not deck.gl** (the original plan): it would add about 400 kB to the bundle and a second
rendering pipeline. A grid this size (at most 250 cells) doesn't need it.

## Consequences

- Scrubbing the timeline triggers no network requests.
- A frame is drawn without allocating memory.
- Resolution is limited to the grid; long trips get a coarser grid (up to 1°).
- Transparent cells pick up a neighbour's colour at zero opacity, so edges fade out instead of
  showing dark seams from the filtering.
