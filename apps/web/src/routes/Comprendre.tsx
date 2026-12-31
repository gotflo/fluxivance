import { useMemo, useState } from "react";
import { historyFor, recentRange, request, siteLabel, type Context, type Point } from "../data";
import { EChart } from "../charts/EChart";
import { profileOption } from "../charts/profile";
import { axisMax, HOUR } from "../charts/time";
import { useChartTokens } from "../design/theme";
import { dayLabel, localDateKey, shortDate } from "../lib/format";
import { aroundHour, daysText, extremes, figure } from "../lib/clair";
import { href, replaceQuery } from "../lib/router";
import { earlierDays, hourlyProfile, type DayKind } from "../lib/stats";
import { ChoixMesure, PageHead, ReadError, Segmented, SiteMark, Skeleton } from "../components/ui";
import { useResource } from "../useResource";
import { carried, metricOf, type ViewProps } from "./common";

/** Le calendrier se calcule : on peut le parcourir un an de part et d'autre. */
const WEEKS = 52;
const KINDS: { value: DayKind; label: string }[] = [
  { value: "all", label: "Tous les jours" },
  { value: "weekday", label: "Semaine" },
  { value: "weekend", label: "Fin de semaine" },
];

export function Comprendre({ route, territory, sites, zone }: ViewProps) {
  const t = useChartTokens();
  const metric = metricOf(route);
  const kind = KINDS.find((k) => k.value === route.query.get("j"))?.value ?? "all";
  const ids = sites.map((s) => s.id).join(",");
  const histories = useResource(ids ? `prof|${ids}|${metric}` : null, async (signal) => {
    const range = recentRange(30, Date.now());
    const lists = await Promise.all(sites.map((s) => historyFor(s, metric, range, signal)));
    return Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, Point[]>;
  });
  const profiles = useMemo(
    () => sites.map((s) => ({ site: s, profile: hourlyProfile(earlierDays(histories.data?.[s.id] ?? [], zone), zone, kind) })),
    [histories.data, sites, zone, kind],
  );
  const yMax = axisMax(
    profiles.flatMap((p) => p.profile.map((h) => h.p75)),
    metric === "occupancy_pct",
  );

  return (
    <div className="page comprendre">
      <PageHead title="Quand y a-t-il du monde ?">
        <p>Une journée ordinaire, d'après les 30 derniers jours au plus. Ce n'est pas une prévision.</p>
      </PageHead>

      <section className="bloc" aria-label="Heure par heure">
        <div className="controls">
          <ChoixMesure route={route} metric={metric} />
          <Segmented
            label="Jours"
            value={kind}
            options={KINDS}
            onChange={(k) => replaceQuery(route, { j: k === "all" ? null : k })}
          />
        </div>
        <ReadError message={histories.error} kept={!!histories.data} />
        {histories.loading ? (
          <Skeleton height={360} />
        ) : !histories.data ? null : (
          <>
            <ol className="profils">
              {profiles.map(({ site, profile }, index) => {
                const ends = extremes(profile);
                return (
                  <li key={site.id}>
                    <h2 className="h3">
                      <SiteMark index={index} />{" "}
                      <a href={href("/observer/" + site.id, { m: carried(metric) })}>{siteLabel(site)}</a>
                    </h2>
                    {ends ? (
                      <p className="profil-faits">
                        <span>
                          Le plus chargé <strong>{aroundHour(ends.most.hour)}</strong> ({figure(ends.most.median, metric)})
                        </span>
                        <span>
                          Le plus calme <strong>{aroundHour(ends.least.hour)}</strong> ({figure(ends.least.median, metric)})
                        </span>
                      </p>
                    ) : (
                      <p className="profil-faits muted">Pas encore assez de jours pour comparer les heures.</p>
                    )}
                    <figure>
                      <EChart option={profileOption(profile, metric, t, yMax, siteLabel(site))} height={150} />
                      <figcaption className="muted">{daysText(profile)}</figcaption>
                    </figure>
                  </li>
                );
              })}
            </ol>
            <p className="note">La ligne est le cas habituel. La zone pâle contient un jour sur deux.</p>
          </>
        )}
      </section>

      <Calendrier route={route} territory={territory} zone={zone} />
    </div>
  );
}

/** Semaines et jours fériés, repliés : ils expliquent une journée différente des autres. */
function Calendrier({ route, territory, zone }: Pick<ViewProps, "route" | "territory" | "zone">) {
  const asked = Math.trunc(Number(route.query.get("s") ?? 0)) || 0;
  const week = Math.max(-WEEKS, Math.min(WEEKS, asked));
  const [open, setOpen] = useState(week !== 0);
  const context = useResource(`ctx|${territory.id}|${week}`, (signal) => {
    const local = new Date(localDateKey(Date.now(), zone) + "T12:00:00Z");
    const monday = new Date(local.getTime() - ((local.getUTCDay() + 6) % 7) * 24 * HOUR + week * 7 * 24 * HOUR);
    // Midi UTC tombe le même jour civil local (UTC-4 ou UTC-5) : lundi au dimanche inclus.
    return request<Context>(
      "/context",
      { territory: territory.id, from: monday.toISOString(), to: new Date(monday.getTime() + 6 * 24 * HOUR).toISOString() },
      { signal },
    );
  });
  const today = localDateKey(Date.now(), zone);
  const days = context.data?.days ?? [];
  const holiday = days.find((d) => d.holiday);
  const go = (to: number) => replaceQuery(route, { s: to || null });
  return (
    <details className="repli" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>
        {holiday ? `Calendrier : ${dayLabel(holiday.start_utc, zone)}, jour férié (${holiday.holiday})` : "Calendrier et jours fériés"}
      </summary>
      <div className="controls">
        <button type="button" className="bouton" disabled={week <= -WEEKS} onClick={() => go(week - 1)}>
          Semaine précédente
        </button>
        {week !== 0 ? (
          <button type="button" className="bouton" onClick={() => go(0)}>
            Cette semaine
          </button>
        ) : null}
        <button type="button" className="bouton" disabled={week >= WEEKS} onClick={() => go(week + 1)}>
          Semaine suivante
        </button>
      </div>
      <ReadError message={context.error} kept={!!context.data} />
      {context.loading ? (
        <Skeleton height={88} />
      ) : days.length ? (
        <>
          <p>
            Du {shortDate(days[0].start_utc, zone)} au {shortDate(days[days.length - 1].start_utc, zone)}
          </p>
          <ol className="semaine">
            {days.map((d) => (
              <li key={d.date} data-today={d.date === today ? "" : undefined}>
                <strong>{dayLabel(d.start_utc, zone)}</strong>
                {d.holiday ? <span>Férié : {d.holiday}</span> : null}
                {d.is_weekend ? <span className="muted">Fin de semaine</span> : null}
                {d.hours_in_day !== 24 ? <span>Changement d'heure ({d.hours_in_day} h)</span> : null}
                {d.date === today ? <span className="muted">Aujourd'hui</span> : null}
              </li>
            ))}
          </ol>
        </>
      ) : null}
      {context.data ? (
        <p className="note">
          Jours fériés :{" "}
          {/^https:\/\//.test(context.data.calendar_source) ? (
            <a href={context.data.calendar_source} target="_blank" rel="noreferrer">
              liste de la CNESST
            </a>
          ) : (
            context.data.calendar_source
          )}
          . Le modèle à l'essai en tient compte. La météo et les routes, étudiées, ne servent pas :{" "}
          <a href={href("/verifier/sources")}>voir les sources</a>.
        </p>
      ) : null}
    </details>
  );
}
