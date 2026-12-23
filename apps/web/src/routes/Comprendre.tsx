import { useMemo, useState } from "react";
import { CircleCheck, CircleDashed, CircleSlash } from "lucide-react";
import {
  historyFor,
  metrics,
  recentRange,
  request,
  siteLabel,
  METRICS,
  type Context,
  type Metric,
  type Point,
  type Source,
} from "../data";
import { EChart } from "../charts/EChart";
import { profileOption } from "../charts/profile";
import { axisMax, HOUR } from "../charts/time";
import { useChartTokens } from "../design/theme";
import { dayLabel, localDateKey, shortDate } from "../lib/format";
import { amount, busiest, daysText } from "../lib/clair";
import { replaceQuery } from "../lib/router";
import { earlierDays, hourlyProfile, type DayKind } from "../lib/stats";
import { PageHead, ReadError, Segmented, SiteMark, Skeleton } from "../components/ui";
import { useResource } from "../useResource";
import type { ViewProps } from "./common";

const CONTEXT_LABELS: Record<string, string> = {
  eccc_swob_sample: "Météo horaire (ECCC, SWOB)",
  eccc_climate_sample: "Climat horaire (ECCC)",
  hydro_meteo: "Hydrométéo",
  saaq: "Collisions routières (SAAQ)",
  mtmd: "Entraves routières (MTMD)",
  saguenay_road: "Entraves routières (Ville de Saguenay)",
};

const WEEKS = 52;

const STATUS_TEXT: Record<string, string> = {
  qualified: "Acceptée",
  rights_verified: "Étudiée, pas utilisée",
  rejected: "Écartée",
};

export function Comprendre({ route, territory, sites, zone }: ViewProps) {
  const t = useChartTokens();
  const metric = (METRICS as string[]).includes(route.query.get("m") ?? "") ? (route.query.get("m") as Metric) : "patients_waiting";
  const kind = (["all", "weekday", "weekend"].includes(route.query.get("j") ?? "") ? route.query.get("j") : "all") as DayKind;
  const asked = Math.trunc(Number(route.query.get("s") ?? 0)) || 0;
  const week = Math.max(-WEEKS, Math.min(WEEKS, asked));

  const context = useResource(`ctx|${territory.id}|${week}`, (signal) => {
    const now = Date.now();
    const local = new Date(localDateKey(now, zone) + "T12:00:00Z");
    const monday = new Date(local.getTime() - ((local.getUTCDay() + 6) % 7) * 24 * HOUR + week * 7 * 24 * HOUR);
    // Midi UTC tombe le même jour civil local (UTC-4 ou UTC-5) : lundi au dimanche inclus.
    return request<Context>(
      "/context",
      {
        territory: territory.id,
        from: monday.toISOString(),
        to: new Date(monday.getTime() + 6 * 24 * HOUR).toISOString(),
      },
      { signal },
    );
  });
  const sources = useResource("sources", (signal) => request<{ items: Source[] }>("/sources", {}, { signal }));
  const ids = sites.map((s) => s.id).join(",");
  const histories = useResource(
    ids ? `prof|${ids}|${metric}` : null,
    async (signal) => {
      const range = recentRange(30, Date.now());
      const lists = await Promise.all(sites.map((s) => historyFor(s, metric, range, signal)));
      return Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, Point[]>;
    },
  );
  const profiles = useMemo(
    () => sites.map((s) => ({ site: s, profile: hourlyProfile(earlierDays(histories.data?.[s.id] ?? [], zone), zone, kind) })),
    [histories.data, sites, zone, kind],
  );
  const yMax = axisMax(
    profiles.flatMap((p) => p.profile.map((h) => h.p75)),
    metric === "occupancy_pct",
  );
  const todayKey = localDateKey(Date.now(), zone);
  const days = context.data?.days ?? [];
  const holiday = days.find((d) => d.holiday);
  const [calendar, setCalendar] = useState(week !== 0);
  const contextSources = (sources.data?.items ?? []).filter((s) => s.id in CONTEXT_LABELS);

  return (
    <div className="page comprendre">
      <PageHead title="À quelles heures y a-t-il le plus de monde ?">
        <p>
          Ce qu'on observe d'habitude, d'après les chiffres gardés depuis un mois au plus. Ce n'est ni une prévision, ni une norme.
        </p>
      </PageHead>

      <section className="bloc">
        <h2 className="h3">Une journée ordinaire, heure par heure</h2>
        <div className="controls">
          <Segmented
            label="Montrer"
            value={metric}
            options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
            onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
          />
          <Segmented
            label="Jours"
            value={kind}
            options={[
              { value: "all", label: "Tous" },
              { value: "weekday", label: "Semaine" },
              { value: "weekend", label: "Fin de semaine" },
            ]}
            onChange={(k) => replaceQuery(route, { j: k === "all" ? null : k })}
          />
        </div>
        <ReadError message={histories.error} at={histories.failedAt} zone={zone} />
        <ol className="profils">
          {profiles.map(({ site, profile }, index) => {
            const top = busiest(profile);
            return (
              <li key={site.id}>
                <h3>
                  <SiteMark index={index} /> {siteLabel(site)}
                </h3>
                {histories.loading ? (
                  <Skeleton height={120} />
                ) : (
                  <figure>
                    <EChart option={profileOption(profile, metric, t, yMax, siteLabel(site), true)} height={120} />
                    <figcaption className="muted">
                      {top ? (
                        <strong>
                          Le plus de monde vers {top.hour === 0 ? "minuit" : `${top.hour} h`} : {amount(top.median, metric)} environ.{" "}
                        </strong>
                      ) : null}
                      {daysText(profile)}
                    </figcaption>
                  </figure>
                )}
              </li>
            );
          })}
        </ol>
        <p className="muted">
          La ligne montre la valeur du milieu : la moitié des jours est au-dessus, l'autre au-dessous. La zone pâle contient
          un jour sur deux.
        </p>
      </section>
      <section className="bloc">
        <details className="options options--bloc" open={calendar} onToggle={(e) => setCalendar(e.currentTarget.open)}>
        <summary>
          {holiday ? `Calendrier : ${dayLabel(holiday.start_utc, zone)}, jour férié (${holiday.holiday})` : "Calendrier et jours fériés"}
        </summary>
        <div className="bloc-tete">
          <h2 className="h3">
            {days.length ? `Semaine du ${shortDate(days[0].start_utc, zone)} au ${shortDate(days[days.length - 1].start_utc, zone)}` : "Calendrier"}
          </h2>
          <div className="boutons">
            {/* Le calendrier se calcule : on peut le parcourir un an de part et d'autre. */}
            <button
              type="button"
              className="bouton"
              disabled={week <= -WEEKS}
              onClick={() => replaceQuery(route, { s: week - 1 || null })}
            >
              Semaine précédente
            </button>
            {week !== 0 ? (
              <button type="button" className="bouton" onClick={() => replaceQuery(route, { s: null })}>
                Cette semaine
              </button>
            ) : null}
            <button
              type="button"
              className="bouton"
              disabled={week >= WEEKS}
              onClick={() => replaceQuery(route, { s: week + 1 || null })}
            >
              Semaine suivante
            </button>
          </div>
        </div>
        <ReadError message={context.error} at={context.failedAt} zone={zone} />
        {context.loading ? (
          <Skeleton height={88} label="Lecture du calendrier..." />
        ) : (
          <ol className="semaine">
            {days.map((d) => (
              <li
                key={d.date}
                data-today={d.date === todayKey ? "" : undefined}
                data-weekend={d.is_weekend ? "" : undefined}
              >
                <span className="semaine-jour">{dayLabel(d.start_utc, zone)}</span>
                {d.holiday ? <span className="semaine-ferie">Férié : {d.holiday}</span> : null}
                {d.is_weekend ? <span className="muted">Fin de semaine</span> : null}
                {d.hours_in_day !== 24 ? (
                  <span className="semaine-heure">Changement d'heure ({d.hours_in_day} h)</span>
                ) : null}
                {d.date === todayKey ? <span className="semaine-auj">Aujourd'hui</span> : null}
              </li>
            ))}
          </ol>
        )}
        {context.data ? (
          <p className="muted">
            Jours fériés selon{" "}
            {/^https:\/\//.test(context.data.calendar_source) ? (
              <a href={context.data.calendar_source} target="_blank" rel="noreferrer">
                la liste de la CNESST
              </a>
            ) : (
              context.data.calendar_source
            )}
            . Le modèle à l'essai en tient compte.
          </p>
        ) : null}
        </details>
      </section>

      <section className="bloc">
        <details className="options options--bloc">
          <summary>Météo, routes : ce qui a été étudié</summary>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Information</th>
                  <th scope="col">État</th>
                  <th scope="col">Sert aux prévisions</th>
                  <th scope="col">Activée</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">Jours de la semaine et fériés</th>
                  <td>
                    <span className="etat etat--ok">
                      <CircleCheck aria-hidden size={14} /> Calculé par le site
                    </span>
                  </td>
                  <td>Oui, pour le modèle à l'essai</td>
                  <td>Oui</td>
                </tr>
                {contextSources.map((s) => (
                  <tr key={s.id}>
                    <th scope="row">{CONTEXT_LABELS[s.id]}</th>
                    <td>
                      <span className={"etat" + (s.qualification_status === "rejected" ? " etat--ecart" : "")}>
                        {s.qualification_status === "rejected" ? (
                          <CircleSlash aria-hidden size={14} />
                        ) : (
                          <CircleDashed aria-hidden size={14} />
                        )}{" "}
                        {STATUS_TEXT[s.qualification_status] ?? s.qualification_status}
                      </span>
                    </td>
                    <td>Non</td>
                    <td>{s.enabled ? "Oui" : "Non"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>
    </div>
  );
}
