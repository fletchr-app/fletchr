/**
 * The largest side of `count` equal squares, each with a label of `label` px below it, that fit a box next to and below each
 * other with `gap` px between them.
 */
export function largestTiles(count: number, width: number, height: number, label = 0, gap = 0): number {
  let best = 0;
  for (let columns = 1; columns <= count; columns++) {
    const rows = Math.ceil(count / columns);
    const side = Math.min((width - gap * (columns - 1)) / columns, (height - gap * (rows - 1)) / rows - label);
    best = Math.max(best, side);
  }
  return Math.floor(best);
}
