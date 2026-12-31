import { useState } from "react";
import { Calculator, CircleCheck, CircleDashed, CircleX, Copy, Download, Printer, Link as LinkIcon } from "lucide-react";
import { abstentionText, metrics, request, siteLabel, UNREACHABLE, type DemoProof, type Proof } from "../data";
import { amount, figure, gapSentence, modelInText } from "../lib/clair";
import { ABSENT, clock, dayLabel, duration, isoUtc, num, shortHash, signed, stamp } from "../lib/format";
import { href } from "../lib/router";
import { compareWithLedger, latestVerified, unverified, type Comparison } from "../lib/proof";
import { ChronologiePreuve } from "../components/ChronologiePreuve";
import {
  BandeauSynthetique,
  DixPastilles,
  PageHead,
  ReadError,
  Sceau,
  Skeleton,
  StatusTag,
  evaluationTag,
} from "../components/ui";
import { useNow, useResource } from "../useResource";
import { carried, type ViewProps } from "./common";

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
      if (!response.ok) throw new Error(UNREACHABLE);
      const payload = (await response.json()) as DemoProof;
      if (payload.synthetic !== true) throw new Error("Fichier de démonstration non marqué synthétique : refusé.");
      return { proof: payload.proof, synthetic: true, notice: payload.notice, siteName: payload.site.name };
    }
    return { proof: await request<Proof>("/forecasts/" + encodeURIComponent(id) + "/proof", {}, { signal }), synthetic: false };
  });
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  if (data.loading) {
    return (
      <div className="page">
        <Skeleton height={320} />
      </div>
    );
  }
  if (!data.data) {
    // 422 : l'adresse a été coupée en route. 404 : elle ne mène à aucune prévision.
    const unknown = data.status === 404 || data.status === 422;
    return (
      <div className="page">
        <PageHead title={unknown ? "Cette prévision n'existe pas." : "Une prévision"}>
          {unknown ? <p>L'adresse est peut-être incomplète. Une prévision enregistrée n'est jamais supprimée.</p> : null}
        </PageHead>
        <ReadError message={unknown ? undefined : data.error} />
        <a className="bouton" href={href("/verifier/preuves")}>
          Voir les prévisions passées
        </a>
      </div>
    );
  }

  const { proof, synthetic } = data.data;
  const f = proof.forecast;
  const site = sites.find((s) => s.id === f.site_id);
  const siteName = data.data.siteName ?? (site ? siteLabel(site) : f.site_id);
  const verified = latestVerified(proof.evaluations);
  const due = Date.parse(f.target_at) <= now;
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
  const lead = (Date.parse(f.target_at) - Date.parse(f.generated_at)) / 60_000;
  const featureEntries = Object.entries(proof.features.values ?? {});

  const kept = { site: f.site_id, m: carried(f.metric) };

  return (
    <div className="page fiche">
      {synthetic ? <BandeauSynthetique detail="Pour montrer à quoi ressemble une preuve." /> : null}
      <PageHead title={`${siteName} : prévision pour ${clock(f.target_at, zone)}`}>
        <p>
          {metrics[f.metric].label}. Prévision enregistrée le {dayLabel(f.generated_at, zone)} à {clock(f.generated_at, zone)},{" "}
          {duration(lead)} avant.
        </p>
      </PageHead>

      <section className="bloc fiche-resultat" aria-label="Résultat">
        <dl className="resultat">
          <div>
            <dt>Prévu</dt>
            <dd>{f.point === null ? "Aucun chiffre" : figure(f.point, f.metric)}</dd>
          </div>
          <div>
            <dt>Arrivé</dt>
            <dd className={verified ? undefined : "resultat-attente"}>{verified ? figure(verified.actual, f.metric) : outcome.short}</dd>
          </div>
        </dl>
        <div className="fiche-phrase">
          <p className="verdict">
            {f.point === null
              ? `Pas de prévision : ${abstentionText(f.abstention_reason) ?? "raison non précisée"}.`
              : verified && verified.actual !== null
                ? gapSentence(f.point - verified.actual, f.metric)
                : outcome.observed}
          </p>
          <p className="note">
            Méthode : {modelInText(proof.model.version)}. La prévision n'a pas pu être changée après
            coup.
          </p>
        </div>
        <div className="actions">
          {site ? <a className="lien-seul" href={href("/observer/" + site.id, { m: carried(f.metric) })}>Voir {siteLabel(site)} maintenant</a> : null}
          <a href={href("/verifier/preuves", synthetic ? {} : kept)}>Toutes les prévisions passées</a>
        </div>
      </section>

      <details className="repli fiche-details">
        <summary>Preuve complète, pour vérifier soi-même</summary>
        <div className="talon">
          <Sceau sha256={f.sha256} size={72} />
          <div className="actions">
            <button type="button" className="bouton bouton--plein" onClick={recompute} disabled={!verified}>
              <Calculator aria-hidden size={16} /> Refaire le calcul
            </button>
            <button type="button" className="bouton" onClick={download}>
              <Download aria-hidden size={16} /> Télécharger
            </button>
            <button type="button" className="bouton" onClick={() => window.print()}>
              <Printer aria-hidden size={16} /> Imprimer
            </button>
            <button type="button" className="bouton" onClick={() => copy(window.location.href, "Lien copié")}>
              <LinkIcon aria-hidden size={16} /> Copier le lien
            </button>
          </div>
          <p className={comparison && !comparison.identical ? "recalcul recalcul--ecart" : "recalcul"} role="status">
            {copied ??
              (!comparison
                ? ""
                : comparison.identical
                  ? `Même résultat : écart de ${amount(Math.abs(comparison.result!.error), f.metric).replace("\u00a0%", " points")}.`
                  : "Résultat différent : " + comparison.differences.join(", ") + ".")}
          </p>
        </div>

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
                <dt>Dernier chiffre répété</dt>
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
          {f.q10 !== null && f.q90 !== null ? <DixPastilles q10={f.q10} q90={f.q90} actual={verified?.actual} /> : null}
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
