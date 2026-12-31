import type { ForecastBrief, Point } from "../data";
import { chartPoints } from "../data";

interface Props {
  points: Point[];
  forecasts: ForecastBrief[];
  start: number;
  end: number;
  /** Heure du dernier chiffre : à sa droite, c'est la prévision. */
  fold: number | null;
  yMax: number;
  /** Ce que la courbe montre, en une phrase, pour les lecteurs d'écran. */
  caption: string;
}

/**
 * Courbe de l'accueil, en SVG : 24 heures de chiffres publiés, puis la suite prévue. Le tracé s'étire avec la case ;
 * les points restent ronds parce qu'ils sont posés à part, en pourcentage.
 */
export function MiniCourbe({ points, forecasts, start, end, fold, yMax, caption }: Props) {
  const x = (t: number) => ((t - start) / (end - start)) * 100;
  const y = (v: number) => 100 - (v / yMax) * 100;
  const rows = chartPoints(points).filter(([t]) => t >= start && t <= end);
  // Une valeur absente ou un trou lève le crayon : la ligne ne relie jamais deux chiffres séparés par du vide.
  let pen = false;
  const path = rows
    .map(([t, v]) => {
      if (v === null) {
        pen = false;
        return "";
      }
      const step = `${pen ? "L" : "M"}${x(t).toFixed(2)} ${y(v).toFixed(2)}`;
      pen = true;
      return step;
    })
    .join("");
  const last = rows.filter(([, v]) => v !== null).at(-1);
  return (
    <div className="mini" role="img" aria-label={caption}>
      {fold !== null ? <span className="mini-suite" style={{ left: `${x(fold)}%` }} /> : null}
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
        <path d={path} vectorEffect="non-scaling-stroke" />
      </svg>
      {last ? <i className="mini-dernier" style={{ left: `${x(last[0])}%`, top: `${y(last[1] as number)}%` }} /> : null}
      {forecasts.map((f) =>
        f.point === null ? null : (
          <i key={f.id} className="mini-prevu" style={{ left: `${x(Date.parse(f.target_at))}%`, top: `${y(f.point)}%` }} />
        ),
      )}
    </div>
  );
}
