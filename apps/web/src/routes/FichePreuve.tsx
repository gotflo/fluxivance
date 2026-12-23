import { useState } from "react";
import { Calculator, CircleCheck, CircleDashed, CircleX, Copy, Download, Printer, Link as LinkIcon } from "lucide-react";
import { abstentionText, ApiError, metrics, request, siteFullName, type DemoProof, type Proof } from "../data";
import { amount, gapSentence, modelName } from "../lib/clair";
import { ABSENT, clock, dayLabel, duration, isoUtc, num, shortHash, signed, stamp } from "../lib/format";
import { href } from "../lib/router";
import { compareWithLedger, latestVerified, unverified, type Comparison } from "../lib/proof";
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
  cutoff_before_generation: "Origine, cutoff puis émission",
  generated_before_target: "Émission avant l'échéance",
  inputs_known_at_cutoff: "Entrées connues au cutoff",
  feature_hash_matches: "Empreinte de l'instantané d'entrées recalculée",
  observation_published_after_generation: "Relevé de vérification publié après l'émission",
  error_recomputed: "Erreur recalculée à partir des valeurs",
  interval_recomputed: "Appartenance à l'intervalle recalculée",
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
    <nav className="fil" aria-label="Fil d'Ariane">
      <a href={href("/verifier")}>Fiabilité</a> / <a href={href("/verifier/preuves")}>Prévisions passées</a> /{" "}
      <span>{demo ? "Exemple fictif" : "Une prévision"}</span>
    </nav>
  );

  if (data.loading) {
    return (
      <div className="page">
        {crumbs}
        <Skeleton height={320} label="Lecture de la preuve..." />
      </div>
    );
  }
  if (!data.data) {
    const unknown = data.error && /404/.test(data.error);
    return (
      <div className="page">
        {crumbs}
        {unknown || (data.error === undefined) ? (
          <Empty title="Cette prévision n'existe pas.">
            <p>
              Une prévision enregistrée n'est jamais supprimée : vérifiez l'adresse, ou ouvrez{" "}
              <a href={href("/verifier/preuves/demo")}>un exemple fictif</a>.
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
  const outcome = unverified(f.evaluation_status, due, clock(f.target_at, zone));
  const tampon = verified ? (
    <Tampon kind="verifiee">Comparée</Tampon>
  ) : (
    <Tampon kind={outcome.tone}>{outcome.stamp}</Tampon>
  );
  const lead = (Date.parse(f.target_at) - Date.parse(f.generated_at)) / 60_000;
  const featureEntries = Object.entries(proof.features.values ?? {});

  return (
    <div className={"page fiche" + (synthetic ? " fiche--synthetique" : "")}>
      {synthetic ? <BandeauSynthetique detail="Calculé avec les mêmes programmes que les vraies prévisions." /> : null}
      {crumbs}
      <div className="fiche-grille">
        <article className="fiche-corps">
          <header className="fiche-tete">
            <h1>
              {siteName} : prévision pour {clock(f.target_at, zone)}
            </h1>
            {synthetic ? (
              <p>
                <StatusTag kind="synthetic" />
              </p>
            ) : null}
          </header>

          <section className="fiche-section fiche-resume">
            <p>
              Le {dayLabel(f.generated_at, zone)} à {clock(f.generated_at, zone)}, Fluxivance a enregistré cette prévision
              pour {clock(f.target_at, zone)}, soit {duration(lead)} plus tard.{" "}
              {f.point === null ? (
                <>Il n'a pas donné de chiffre : {abstentionText(f.abstention_reason) ?? "raison non précisée"}.</>
              ) : (
                <>
                  {metricLabel} : <strong>{amount(f.point, f.metric)}</strong>.
                </>
              )}
            </p>
            {verified && f.point !== null && verified.actual !== null ? (
              <p>
                Le chiffre publié ensuite : <strong>{amount(verified.actual, f.metric)}</strong>.{" "}
                {gapSentence(f.point - verified.actual, f.metric)}
              </p>
            ) : (
              <p>{outcome.observed}</p>
            )}
            <p className="muted">
              Méthode : {modelName(proof.model.version).toLocaleLowerCase("fr-CA")}. La prévision n'a pas pu être changée
              après coup : la preuve complète est plus bas.
            </p>
          </section>

          <details className="options options--bloc fiche-details" open={synthetic || undefined}>
            <summary>Preuve complète, pour vérifier soi-même</summary>

          <section className="fiche-section">
            <h2>
              <span className="num">1</span> Chronologie
            </h2>
            <ChronologiePreuve proof={proof} zone={zone} outcome={outcome} />
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">2</span> Ce qui a été prévu
            </h2>
            {f.status === "abstained" ? (
              <p>
                <StatusTag kind="abstained" detail={abstentionText(f.abstention_reason)} />
              </p>
            ) : (
              <dl className="scelle-valeurs">
                <div>
                  <dt>Bas (q10)</dt>
                  <dd className="num">{num(f.q10)}</dd>
                </div>
                <div>
                  <dt>Prévu</dt>
                  <dd className="num grand">{num(f.point)}</dd>
                </div>
                <div>
                  <dt>Haut (q90)</dt>
                  <dd className="num">{num(f.q90)}</dd>
                </div>
                <div>
                  <dt>Dernier chiffre prolongé</dt>
                  <dd className="num">{num(f.baseline)}</dd>
                </div>
              </dl>
            )}
            {f.q10 === null && f.status !== "abstained" ? (
              <p className="muted">Ce modèle donne un seul chiffre, sans fourchette.</p>
            ) : null}
            <p className="muted">
              Modèle <strong>{proof.model.version}</strong> (famille {proof.model.family}
              {f.role === "shadow" ? ", en ombre : mesuré sans être affiché" : ""}), exécution{" "}
              <span className="hash">{shortHash(f.run_id, 8, 4)}</span>, instantané d'entrées{" "}
              <span className="hash">{shortHash(proof.features.sha256)}</span>, délai d'anticipation {duration(f.lead_min)}
            </p>
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">3</span> Chiffres connus au moment du calcul
            </h2>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Relevé observé</th>
                    <th scope="col">Connu à</th>
                    <th scope="col">Révision</th>
                    <th scope="col">Fichier d'origine (SHA-256)</th>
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
              <summary>Variables calculées</summary>
              <dl className="dl dl--compact">
                {featureEntries.map(([key, value]) => (
                  <div key={key}>
                    <dt>{key}</dt>
                    <dd className="num">
                      {Array.isArray(value)
                        ? `${value.length} valeurs (de la plus récente à la plus ancienne : ${value.slice(0, 6).join(", ")}, ...)`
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
                <span className="num">{num(verified.actual)}</span> {metrics[f.metric]?.unit}, relevé observé{" "}
                {clock(verified.observed_at, zone)}, connu {clock(verified.known_at, zone)}, révision{" "}
                {verified.observation_revision}, écart à l'échéance {duration((verified.delta_seconds ?? 0) / 60)}, brut{" "}
                <span className="hash">{shortHash(verified.raw_sha256)}</span>
              </p>
            ) : (
              <p className="muted">{outcome.observed}</p>
            )}
          </section>

          <section className={"fiche-section" + (verified ? "" : " fiche-section--attente")}>
            <h2>
              <span className="num">5</span> Calcul de l'erreur (reproductible)
            </h2>
            {verified && f.point !== null && verified.actual !== null ? (
              <pre className="calcul">
                {`erreur signée  = prévu - observé = ${num(f.point)} - ${num(verified.actual)} = ${signed(f.point - verified.actual)}
erreur absolue = |${signed(f.point - verified.actual)}| = ${num(Math.abs(f.point - verified.actual))}
${
  f.q10 !== null && f.q90 !== null
    ? `intervalle 80 % : ${num(f.q10)} <= ${num(verified.actual)} <= ${num(f.q90)}, soit ${f.q10 <= verified.actual && verified.actual <= f.q90 ? "oui" : "non"}`
    : "intervalle 80 % : non émis par ce modèle"
}
${f.baseline !== null ? `baseline       : ${num(f.baseline)} - ${num(verified.actual)} = ${signed(f.baseline - verified.actual)}` : "baseline       : absente"}`}
              </pre>
            ) : (
              <p className="muted">{outcome.error}</p>
            )}
            <DixPastilles q10={f.q10} q90={f.q90} actual={verified?.actual} />
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">6</span> Intégrité
            </h2>
            <dl className="dl">
              <Hash label="Prévision (SHA-256)" value={f.sha256} onCopy={copy} />
              <Hash label="Instantané d'entrées (SHA-256)" value={proof.features.sha256} onCopy={copy} />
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
                L'empreinte résume tous les champs de la prévision : le chiffre, les heures, le modèle et les données lues.
                Changer un seul champ change l'empreinte. Le programme <code>scripts/reconstruct_forecasts.py</code>, publié
                avec le code, refait chaque prévision depuis les fichiers d'origine et compare les empreintes. Le sceau
                dessiné à côté est un repère visuel, pas une preuve cryptographique.
              </p>
            </details>
          </section>

          <section className="fiche-section">
            <h2>
              <span className="num">7</span> Comment la comparaison est faite
            </h2>
            <p>
              La prévision est comparée au relevé le plus proche de l'heure visée, à 10 minutes près. Si ce relevé est corrigé
              plus tard, une nouvelle comparaison s'ajoute, sans effacer l'ancienne.
            </p>
            {proof.evaluations.length ? (
              <ol className="revisions">
                {proof.evaluations.map((e) => (
                  <li key={e.revision}>
                    r{e.revision}, {e.matched_at ? stamp(e.matched_at, zone) : ABSENT},{" "}
                    <StatusTag kind={evaluationTag(e.status)} />, évaluateur {e.evaluator_version}
                    {e.reason ? `, ${e.reason}` : ""}
                  </li>
                ))}
              </ol>
            ) : (
              <p className="muted">Aucune comparaison pour l'instant.</p>
            )}
            <p className="muted">Attribution : {proof.attribution ?? ABSENT}</p>
          </section>
          </details>
        </article>

        <aside className="talon fiche-talon" aria-label="Talon de la preuve">
          <Sceau sha256={f.sha256} size={88} verified={!!verified} />
          {tampon}
          <dl className="talon-chiffres">
            <div>
              <dt>Prévu</dt>
              <dd className="num">{num(f.point)}</dd>
            </div>
            {f.q10 !== null && f.q90 !== null ? (
              <div>
                <dt>Fourchette</dt>
                <dd className="num">
                  {num(f.q10)} à {num(f.q90)}
                </dd>
              </div>
            ) : null}
            <div>
              <dt>Réel</dt>
              <dd className="num">{verified ? num(verified.actual) : ABSENT}</dd>
            </div>
            <div>
              <dt>Écart</dt>
              <dd className="num">{verified ? signed(verified.error) : ABSENT}</dd>
            </div>
            {!due ? (
              <div>
                <dt>À vérifier</dt>
                <dd>dans {duration((Date.parse(f.target_at) - now) / 60_000)}</dd>
              </div>
            ) : null}
          </dl>
          <details className="talon-actions" open={synthetic || undefined}>
            <summary>Vérifier ou partager</summary>
            <button type="button" className="bouton bouton--plein" onClick={recompute} disabled={!verified}>
              <Calculator aria-hidden size={16} /> Refaire le calcul
            </button>
            {comparison ? (
              <p className={comparison.identical ? "recalcul recalcul--ok" : "recalcul recalcul--ecart"} role="status">
                {comparison.identical
                  ? `Même résultat : écart de ${signed(comparison.result!.error)}.`
                  : "Résultat différent : " + comparison.differences.join(", ") + "."}
              </p>
            ) : null}
            <button type="button" className="bouton" onClick={download}>
              <Download aria-hidden size={16} /> Télécharger la preuve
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
          </details>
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
