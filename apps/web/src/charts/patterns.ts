// Motifs de hachures pour ECharts : remplissage { image, repeat }. Les tuiles sont mises en cache.
const tiles = new Map<string, HTMLCanvasElement>();

export interface Pattern {
  image: HTMLCanvasElement;
  repeat: "repeat";
}

export function hatch(color: string, gap = 6, width = 1, background?: string): Pattern {
  const key = [color, gap, width, background ?? ""].join("|");
  let canvas = tiles.get(key);
  if (!canvas) {
    canvas = document.createElement("canvas");
    canvas.width = canvas.height = gap;
    const g = canvas.getContext("2d");
    if (g) {
      if (background) {
        g.fillStyle = background;
        g.fillRect(0, 0, gap, gap);
      }
      g.strokeStyle = color;
      g.lineWidth = width;
      g.beginPath();
      g.moveTo(0, gap);
      g.lineTo(gap, 0);
      g.moveTo(-1, 1);
      g.lineTo(1, -1);
      g.moveTo(gap - 1, gap + 1);
      g.lineTo(gap + 1, gap - 1);
      g.stroke();
    }
    tiles.set(key, canvas);
  }
  return { image: canvas, repeat: "repeat" };
}
