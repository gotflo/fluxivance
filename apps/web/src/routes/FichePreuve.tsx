import { useState } from "react";
import { Calculator, CircleCheck, CircleDashed, CircleX, Copy, Download, Printer, Link as LinkIcon } from "lucide-react";
import { abstentionText, ApiError, metrics, request, siteFullName, type DemoProof, type Proof } from "../data";
import { clock, duration, isoUtc, num, shortHash, signed, stamp } from "../lib/format";
import { href } from "../lib/router";
import { compareWithLedger, latestVerified, type Comparison } from "../lib/proof";
import { ChronologiePreuve } from "../components/ChronologiePreuve";
import {
  BandeauSynthetique,
  DixPastilles,
  Empty,
  ReadError,
  Sceau,
  Skeleton,
  StatusTag,
  Tampon,
  evaluationTag,
} from "../components/ui";
import { useNow, useResource } from "../useResource";
import type { ViewProps } from "./common";

const CHECK_LABELS: Record<string, string> = {
  cutoff_before_generation: "Origine ≤ cutoff ≤ émission",
  generated_before_target: "Émission avant l’échéance",
  inputs_known_at_cutoff: "Entrées connues au cutoff",
  feature_hash_matches: "Empreinte de l’instantané d’entrées recalculée",
  observation_published_after_generation: "Relevé de vérification publié après l’émission",
  error_recomputed: "Erreur recalculée à partir des valeurs",
  interval_recomputed: "Appartenance à l’intervalle recalculée",
};

interface Loaded {
  proof: Proof;
  synthetic: boolean;
  notice?: string;
  siteName?: string;
}

export function FichePreuve({ id, sites, zone }: ViewProps & { id: string }) {
  const now = useNow(60_000);
  const demo = id === "demo";
  const data = useResource<Loaded>("proof|" + id, async (signal) => {
    if (demo) {
      const response = await fetch("/demo/preuve-synthetique.json", { signal });
      if (!response.ok) throw new Error("Démonstration indisponible (HTTP " + response.status + ").");
      const payload = (await response.json()) as DemoProof;
      if (payload.synthetic !== true) throw new Error("Fichier de démonstration non marqué synthétique : refusé.");
      return { proof: payload.proof, synthetic: true, notice: payload.notice, siteName: payload.site.name };
    }
    return { proof: await request<Proof>("/forecasts/" + encodeURIComponent(id) + "/proof", {}, { signal }), synthetic: false };
  });
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  const crumbs = (
    <nav className="fil" aria-label="Fil d’Ariane">
      <a href={href("/verifier")}>Vérifier</a> › <a href={href("/verifier/preuves")}>Registre des preuves</a> ›{" "}
      <span>Preuve {demo ? "de démonstration" : shortHash(id, 4, 4)}</span>
    </nav>
  );

  if (data.loading) {
    return (
      <div className="page">
        {crumbs}
        <Skeleton height={320} label="Lecture de la preuve…" />
      </div>
    );
  }
  if (!data.data) {
    const unknown = data.error && /404/.test(data.error);
    return (
      <div className="page">
        {crumbs}
        {unknown || (data.error === undefined) ? (
          <Empty title="Aucune prévision émise ne correspond à cet identifiant.">
            <p>
              Le registre est append-only : une prévision émise n’est jamais supprimée. Vérifiez l’adresse, ou ouvrez la{" "}
              <a href={href("/verifier/preuves/demo")}>démonstration synthétique</a>.
            </p>
          </Empty>
        ) : (
          <ReadError message={data.error} at={data.failedAt} zone={zone} />
        )}
      </div>
    );
  }

  const { proof, synthetic } = data.data;
  const f = proof.forecast;
  const site = sites.find((s) => s.id === f.site_id);
  const siteName = data.data.siteName ?? (site ? siteFullName(site) : f.site_id);
  const verified = latestVerified(proof.evaluations);
  const due = Date.parse(f.target_at) <= now;
  const metricLabel = metrics[f.metric]?.label ?? f.metric;
  const recompute = () => setComparison(compareWithLedger(proof));
  const copy = async (text: string, what: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(what);
      window.setTimeout(() => setCopied(null), 1500);
    } catch {
      setCopied("Copie refusée par le navigateur");
    }
  };
  const download = () => {
    const payload = synthetic ? { synthetic: true, notice: data.data!.notice, proof } : proof;
    const blob = new Blob([JSON.stringify(payload, null, 1)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = (synthetic ? "synthetique-" : "") + "preuve-" + f.id + ".json";
    a.click();
    URL.revokeObjectURL(url);
  };
  const tampon = verified ? (
    <Tampon kind="verifiee">Décachetée · vérifiée</Tampon>
  ) : !due ? (
    <Tampon kind="scellee">Scellée</Tampon>
  ) : f.evaluation_status === "missing" ? (
    <Tampon kind="manquante">Manquante</Tampon>
  ) : (
    <Tampon kind="scellee">En attente du relevé</Tampon>
  );
  const featureEntries = Object.entries(proof.features.values ?? {});

  return (
    <div className={"page fiche" + (synthetic ? " fiche--synthetique" : "")}>
      {synthetic ? <BandeauSynthetique detail="Générée par le pipeline de production dans une base synthétique isolée." /> : null}
      {crumbs}
      <div className="fiche-grille">
        <article className="fiche-corps">
          <header className="fiche-tete">
            <p className="eyebrow">Fiche de preuve</p>
            <h1>
              {siteName} · {metricLabel} · horizon +{f.horizon_h} h
            </h1>
            <p>
              <StatusTag kind={f.status === "qualified" ? "qualified" : f.status === "abstained" ? "abstained" : "experimental"} />{" "}
              {synthetic ? <StatusTag kind="synthetic" /> : null}{" "}
              <StatusTag kind={evaluationTag(f.evaluation_status)} />
            </p>
          </header>

          <section className="fiche-section">
            <h2>
              <span className="num">1</span> Chronologie
            </h2>
            <ChronologiePreuve proof={proof} zone={zone} />
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">2</span> Ce qui a été scellé
            </h2>
            {f.status === "abstained" ? (
              <p>
                <StatusTag kind="abstained" detail={abstentionText(f.abstention_reason)} />
              </p>
            ) : (
              <dl className="scelle-valeurs">
                <div>
                  <dt>q10</dt>
                  <dd className="num">{num(f.q10)}</dd>
                </div>
                <div>
                  <dt>Médiane</dt>
                  <dd className="num grand">{num(f.point)}</dd>
                </div>
                <div>
                  <dt>q90</dt>
                  <dd className="num">{num(f.q90)}</dd>
                </div>
                <div>
                  <dt>Baseline naïve</dt>
                  <dd className="num">{num(f.baseline)}</dd>
                </div>
              </dl>
            )}
            {f.q10 === null && f.status !== "abstained" ? (
              <p className="muted">Ce modèle n’émet pas d’intervalle (q10 et q90 absents) : aucun contrôle de couverture.</p>
            ) : null}
            <p className="muted">
              Modèle <strong>{proof.model.version}</strong> (famille {proof.model.family}
              {f.role === "shadow" ? ", en ombre : mesuré sans être affiché" : ""}) · exécution{" "}
              <span className="hash">{shortHash(f.run_id, 8, 4)}</span> · instantané d’entrées{" "}
              <span className="hash">{shortHash(proof.features.sha256)}</span> · délai d’anticipation {duration(f.lead_min)}
            </p>
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">3</span> Entrées connues au cutoff
            </h2>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Relevé observé</th>
                    <th scope="col">Connu à</th>
                    <th scope="col">Révision</th>
                    <th scope="col">Relevé brut (SHA-256)</th>
                  </tr>
                </thead>
                <tbody>
                  {proof.inputs.slice(0, 6).map((i) => (
                    <tr key={i.id}>
                      <td>
                        <time dateTime={i.observed_at}>{stamp(i.observed_at, zone)}</time>
                      </td>
                      <td>
                        <time dateTime={i.known_at} title={isoUtc(i.known_at)}>
                          {clock(i.known_at, zone)}
                        </time>
                      </td>
                      <td className="num">r{i.revision}</td>
                      <td className="hash">{shortHash(i.raw_sha256, 8, 6)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted">
              {proof.inputs.length} relevés en entrée{proof.inputs.length > 6 ? " (6 plus récents affichés ; tous dans le JSON)" : ""}.
              Version des variables : {proof.features.version}.
            </p>
            <details>
              <summary>Variables calculées au cutoff</summary>
              <dl className="dl dl--compact">
                {featureEntries.map(([key, value]) => (
                  <div key={key}>
                    <dt>{key}</dt>
                    <dd className="num">
                      {Array.isArray(value)
                        ? `${value.length} valeurs (de la plus récente à la plus ancienne : ${value.slice(0, 6).join(", ")}, …)`
                        : typeof value === "object" && value !== null
                          ? JSON.stringify(value)
                          : String(value)}
                    </dd>
                  </div>
                ))}
              </dl>
            </details>
          </section>

          <section className={"fiche-section" + (verified ? "" : " fiche-section--attente")}>
            <h2>
              <span className="num">4</span> Ce qui a été observé
            </h2>
            {verified ? (
              <p>
                <span className="num">{num(verified.actual)}</span> {metrics[f.metric]?.unit} · relevé observé{" "}
                {clock(verified.observed_at, zone)} · connu {clock(verified.known_at, zone)} · révision{" "}
                {verified.observation_revision} · écart à l’échéance {duration((verified.delta_seconds ?? 0) / 60)} · brut{" "}
                <span className="hash">{shortHash(verified.raw_sha256)}</span>
              </p>
            ) : (
              <p className="muted">Disponible après publication du relevé de {clock(f.target_at, zone)}.</p>
            )}
          </section>

          <section className={"fiche-section" + (verified ? "" : " fiche-section--attente")}>
            <h2>
              <span className="num">5</span> Calcul de l’erreur (reproductible)
            </h2>
            {verified && f.point !== null && verified.actual !== null ? (
              <pre className="calcul">
                {`erreur signée  = prévu − observé = ${num(f.point)} − ${num(verified.actual)} = ${signed(f.point - verified.actual)}
erreur absolue = |${signed(f.point - verified.actual)}| = ${num(Math.abs(f.point - verified.actual))}
${
  f.q10 !== null && f.q90 !== null
    ? `intervalle 80 % : ${num(f.q10)} ≤ ${num(verified.actual)} ≤ ${num(f.q90)}, soit ${f.q10 <= verified.actual && verified.actual <= f.q90 ? "oui" : "non"}`
    : "intervalle 80 % : non émis par ce modèle"
}
${f.baseline !== null ? `baseline       : ${num(f.baseline)} − ${num(verified.actual)} = ${signed(f.baseline - verified.actual)}` : "baseline       : absente"}`}
              </pre>
            ) : (
              <p className="muted">Le calcul apparaît une fois le relevé de vérification rapproché.</p>
            )}
            <DixPastilles q10={f.q10} q90={f.q90} actual={verified?.actual} />
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">6</span> Intégrité
            </h2>
            <dl className="dl">
              <Hash label="Prévision (SHA-256)" value={f.sha256} onCopy={copy} />
              <Hash label="Instantané d’entrées (SHA-256)" value={proof.features.sha256} onCopy={copy} />
              {verified?.raw_sha256 ? <Hash label="Relevé de vérification brut (SHA-256)" value={verified.raw_sha256} onCopy={copy} /> : null}
            </dl>
            <ul className="controles">
              {Object.entries(proof.checks).map(([key, ok]) => (
                <li key={key} data-ok={ok === null ? "na" : String(ok)}>
                  {ok === null ? <CircleDashed aria-hidden size={16} /> : ok ? <CircleCheck aria-hidden size={16} /> : <CircleX aria-hidden size={16} />}{" "}
                  {CHECK_LABELS[key] ?? key}
                  {ok === null ? " : non applicable" : ok ? "" : " : échec"}
                </li>
              ))}
            </ul>
            <details>
              <summary>Comment vérifier une empreinte ?</summary>
              <p>
                Téléchargez la preuve JSON, puis comparez les empreintes publiées avec celles du registre. Sous Windows :{" "}
                <code>Get-FileHash fichier -Algorithm SHA256</code> ; sous Linux ou macOS : <code>sha256sum fichier</code>.
                Le sceau dessiné à côté est un repère visuel, pas une preuve cryptographique.
              </p>
            </details>
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">7</span> Règle de rapprochement et révisions
            </h2>
            <p>
              En attente, puis vérifiée au premier relevé publié dans la tolérance de l’échéance ; manquante, invalide ou en
              conflit sinon. Les évaluations sont append-only : une révision s’ajoute, elle n’efface rien.
            </p>
            {proof.evaluations.length ? (
              <ol className="revisions">
                {proof.evaluations.map((e) => (
                  <li key={e.revision}>
                    r{e.revision} · {e.matched_at ? stamp(e.matched_at, zone) : "—"} ·{" "}
                    <StatusTag kind={evaluationTag(e.status)} /> · évaluateur {e.evaluator_version}
                    {e.reason ? ` · ${e.reason}` : ""}
                  </li>
                ))}
              </ol>
            ) : (
              <p className="muted">Aucune évaluation inscrite pour l’instant.</p>
            )}
            <p className="muted">Attribution : {proof.attribution ?? "—"}</p>
          </section>
        </article>

        <aside className="talon fiche-talon" aria-label="Talon de la preuve">
          <Sceau sha256={f.sha256} size={88} verified={!!verified} />
          {tampon}
          <dl className="talon-chiffres">
            <div>
              <dt>Prédit (médiane)</dt>
              <dd className="num">{num(f.point)}</dd>
            </div>
            {f.q10 !== null && f.q90 !== null ? (
              <div>
                <dt>Intervalle 80 %</dt>
                <dd className="num">
                  {num(f.q10)} – {num(f.q90)}
                </dd>
              </div>
            ) : null}
            <div>
              <dt>Observé</dt>
              <dd className="num">{verified ? num(verified.actual) : "—"}</dd>
            </div>
            <div>
              <dt>Écart (prévu − observé)</dt>
              <dd className="num">{verified ? signed(verified.error) : "—"}</dd>
            </div>
            {!due ? (
              <div>
                <dt>Échéance</dt>
                <dd>dans {duration((Date.parse(f.target_at) - now) / 60_000)}</dd>
              </div>
            ) : null}
          </dl>
          <div className="talon-actions">
            <button type="button" className="bouton bouton--plein" onClick={recompute} disabled={!verified}>
              <Calculator aria-hidden size={16} /> Recalculer ici
            </button>
            {comparison ? (
              <p className={comparison.identical ? "recalcul recalcul--ok" : "recalcul recalcul--ecart"} role="status">
                {comparison.identical
                  ? `Identique au registre : erreur ${signed(comparison.result!.error)}, absolue ${num(comparison.result!.absError)}.`
                  : "Écart avec le registre : " + comparison.differences.join(", ") + "."}
              </p>
            ) : null}
            <button type="button" className="bouton" onClick={download}>
              <Download aria-hidden size={16} /> Télécharger la preuve JSON
            </button>
            <button type="button" className="bouton" onClick={() => window.print()}>
              <Printer aria-hidden size={16} /> Imprimer ou PDF
            </button>
            <button type="button" className="bouton" onClick={() => copy(window.location.href, "Lien copié")}>
              <LinkIcon aria-hidden size={16} /> Copier le lien
            </button>
            <p className="visually-hidden" role="status">
              {copied ?? ""}
            </p>
            {copied ? <p className="muted">{copied}</p> : null}
          </div>
        </aside>
      </div>
    </div>
  );
}

function Hash({ label, value, onCopy }: { label: string; value: string; onCopy: (text: string, what: string) => void }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        <span className="hash hash--long">{value}</span>{" "}
        <button type="button" className="bouton bouton--petit" onClick={() => onCopy(value, "Empreinte copiée")}>
          <Copy aria-hidden size={14} /> Copier
        </button>
      </dd>
    </div>
  );
}

export function isNotFound(error: unknown) {
  return error instanceof ApiError && error.status === 404;
}
