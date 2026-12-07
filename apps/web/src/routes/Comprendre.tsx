import { useMemo } from "react";
import { CircleCheck, CircleDashed, CircleSlash } from "lucide-react";
import {
  historyFor,
  metrics,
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
import { dayLabel, localDateKey, shortDate, ZONE_NAMES, zoneAbbr } from "../lib/format";
import { replaceQuery } from "../lib/router";
import { hourlyProfile, type DayKind } from "../lib/stats";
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
  qualified: "Qualifiée",
  rights_verified: "Droits vérifiés, non intégrée",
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
    // Midi UTC tombe le même jour civil local (UTC−4 ou UTC−5) : lundi au dimanche inclus.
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
      const end = Date.now();
      const range = { from: new Date(end - 30 * 24 * HOUR).toISOString(), to: new Date(end).toISOString() };
      const lists = await Promise.all(sites.map((s) => historyFor(s, metric, range, signal)));
      return Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, Point[]>;
    },
  );
  const profiles = useMemo(
    () => sites.map((s) => ({ site: s, profile: hourlyProfile(histories.data?.[s.id] ?? [], zone, kind) })),
    [histories.data, sites, zone, kind],
  );
  const yMax = axisMax(
    profiles.flatMap((p) => p.profile.map((h) => h.p75)),
    metric === "occupancy_pct",
  );
  const todayKey = localDateKey(Date.now(), zone);
  const days = context.data?.days ?? [];
  const contextSources = (sources.data?.items ?? []).filter((s) => s.id in CONTEXT_LABELS);

  return (
    <div className="page comprendre">
      <PageHead verb="Comprendre" title="Contexte du territoire">
        <p>
          Calendrier civil, fériés et variables de contexte. Une variable non qualifiée n’est ni affichée comme donnée ni
          utilisée par un modèle.
        </p>
      </PageHead>

      <section className="bloc">
        <div className="bloc-tete">
          <h2 className="h3">
            {days.length ? `Semaine du ${shortDate(days[0].start_utc, zone)} au ${shortDate(days[days.length - 1].start_utc, zone)}` : "Semaine"}
          </h2>
          <div className="boutons">
            {/* Le calendrier civil est déterministe : on peut le parcourir un an de part et d’autre. */}
            <button
              type="button"
              className="bouton"
              disabled={week <= -WEEKS}
              onClick={() => replaceQuery(route, { s: week - 1 || null })}
            >
              ◀ Semaine précédente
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
              Semaine suivante ▶
            </button>
          </div>
        </div>
        <ReadError message={context.error} at={context.failedAt} zone={zone} />
        {context.loading ? (
          <Skeleton height={88} label="Lecture du calendrier…" />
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
                {d.is_weekend ? <span className="muted">Week-end</span> : null}
                {d.hours_in_day !== 24 ? (
                  <span className="semaine-heure">Changement d’heure ({d.hours_in_day} h)</span>
                ) : null}
                {d.date === todayKey ? <span className="semaine-auj">Aujourd’hui</span> : null}
              </li>
            ))}
          </ol>
        )}
        {context.data ? (
          <p className="muted">
            {days.some((d) => d.date === todayKey)
              ? `Saison aujourd’hui : ${days.find((d) => d.date === todayKey)?.season}`
              : `Saison : ${days[days.length - 1]?.season}`}{" "}
            ·{" "}
            <abbr title={ZONE_NAMES[zoneAbbr(Date.now(), zone)] ?? zone}>{zoneAbbr(Date.now(), zone)}</abbr> · jours
            fériés selon{" "}
            {/^https:\/\//.test(context.data.calendar_source) ? (
              <a href={context.data.calendar_source} target="_blank" rel="noreferrer">
                la liste de la CNESST
              </a>
            ) : (
              context.data.calendar_source
            )}{" "}
            (règles <span className="num">{context.data.version}</span>)
          </p>
        ) : null}
      </section>

      <section className="bloc">
        <h2 className="h3">Variables de contexte</h2>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Variable</th>
                <th scope="col">État</th>
                <th scope="col">Utilisée par les modèles</th>
                <th scope="col">Activée</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Calendrier civil et fériés</th>
                <td>
                  <span className="etat etat--ok">
                    <CircleCheck aria-hidden size={14} /> Règles locales versionnées
                  </span>
                </td>
                <td>Oui (jour, week-end, férié)</td>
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
      </section>

      <section className="bloc">
        <div className="bloc-tete">
          <h2 className="h3">Profils horaires (30 derniers jours d’archive, même échelle)</h2>
        </div>
        <div className="controls">
          <Segmented
            label="Indicateur"
            value={metric}
            options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
            onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
          />
          <Segmented
            label="Jours"
            value={kind}
            options={[
              { value: "all", label: "Tous" },
              { value: "weekday", label: "Ouvrables" },
              { value: "weekend", label: "Week-ends" },
            ]}
            onChange={(k) => replaceQuery(route, { j: k === "all" ? null : k })}
          />
        </div>
        <ReadError message={histories.error} at={histories.failedAt} zone={zone} />
        <ol className="profils">
          {profiles.map(({ site, profile }, index) => {
            const n = Math.max(0, ...profile.map((p) => p.n));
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
                      Médiane et P25–P75 par heure locale · jusqu’à {n} relevés par heure
                    </figcaption>
                  </figure>
                )}
              </li>
            );
          })}
        </ol>
        <p className="muted">Profil descriptif de l’archive : ce n’est pas une prévision, ni une norme.</p>
      </section>
    </div>
  );
}
