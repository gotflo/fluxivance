import { useEffect, useRef, useState, type FormEvent } from "react";
import { CircleCheck, CircleDashed, Lock, ScrollText, Send, ShieldCheck } from "lucide-react";
import { API, siteLabel } from "../data";
import { clock, shortHash } from "../lib/format";
import { href, replaceQuery } from "../lib/router";
import { useLive } from "../live";
import { LiveDot } from "../components/visuals";
import { PageHead, SiteMark } from "../components/ui";
import { siteIndex, type ViewProps } from "./common";

interface Act {
  step: string;
  message: string;
  at: number;
}
interface Answer {
  status: string;
  answer: string;
  evidence_ids: string[];
  tool_calls: { name: string; args: unknown; status: string }[];
  limitations: string[];
  generated_at: string;
  mode: string;
  orchestrator: string;
}

const EXAMPLES = [
  "Derniers relevés des trois sites",
  "Comment a évolué l'attente à Chicoutimi depuis 6 h ?",
  "Quelles sources sont qualifiées ?",
  "Quel jour férié arrive prochainement ?",
];

/** Lecture d'un flux text/event-stream renvoyé par POST (EventSource ne permet pas de POST). */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<{ event: string; data: unknown }> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
      }
      if (data.length) yield { event, data: JSON.parse(data.join("\n")) };
    }
    if (done) return;
  }
}

export function Interroger({ route, territory, sites, zone }: ViewProps) {
  const { engine } = useLive();
  const started = useRef(0);
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [acts, setActs] = useState<Act[]>([]);
  const [pieces, setPieces] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [result, setResult] = useState<Answer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [raw, setRaw] = useState(false);
  const controller = useRef<AbortController | null>(null);

  const ask = async (value: string) => {
    const q = value.trim();
    if (q.length < 2 || busy) return;
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setAsked(q);
    started.current = Date.now();
    setActs([]);
    setPieces([]);
    setText("");
    setResult(null);
    setError(null);
    setBusy(true);
    try {
      const response = await fetch(API + "/assistant/query", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify({ question: q, territory_id: territory.id, site_ids: [] }),
        signal: abort.signal,
      });
      if (!response.ok || !response.body) {
        setError(
          response.status === 429
            ? "Assistant occupé : réessayez dans quelques secondes."
            : response.status === 422
              ? "Question refusée par la validation (2 à 800 caractères)."
              : "Réponse HTTP " + response.status + ".",
        );
        return;
      }
      for await (const { event, data } of readEvents(response.body)) {
        const payload = data as Record<string, unknown>;
        if (event === "progress") {
          setActs((a) => [...a, { step: String(payload.step), message: String(payload.message), at: Date.now() }]);
        } else if (event === "evidence") {
          const ids = (payload.evidence_ids as string[]) ?? [];
          setPieces((p) => [...new Set([...p, ...ids])]);
        } else if (event === "token") {
          setText((t) => (t ? t + " " : "") + String(payload.text));
        } else if (event === "done") {
          setResult(payload as unknown as Answer);
        } else if (event === "error") {
          setError(String(payload.message ?? "Erreur de l’assistant."));
        }
      }
    } catch (e) {
      if (!abort.signal.aborted) setError(e instanceof Error ? e.message : "Erreur réseau.");
    } finally {
      if (controller.current === abort) setBusy(false);
    }
  };

  // Question transmise par la palette de commandes (?q=…) : posée une fois, puis retirée de l'adresse.
  const fromPalette = route.query.get("q");
  useEffect(() => {
    if (!fromPalette) return;
    setQuestion(fromPalette);
    void ask(fromPalette);
    replaceQuery(route, { q: null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fromPalette]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void ask(question);
  };

  const refused = result?.status === "refused";
  const abstained = result && (result.status === "no_evidence" || result.status === "awaiting_g1");

  return (
    <div className="page interroger">
      <PageHead verb="Interroger" title="Interroger l'agent">
        <p>
          L'agent lit l'archive et le registre avec des outils en lecture seule, puis compose une réponse qui cite chacune
          de ses pièces. Sans preuve, il s'abstient. Aucun avis médical, aucun conseil de lieu de soins.
        </p>
      </PageHead>
      <div className="agent-identite">
        <span className="agent-avatar" aria-hidden>
          <ScrollText size={16} />
        </span>
        <span>
          <strong>{engine?.agent.model ?? "Qwen3-4B-Instruct-2507"}</strong>
          <small>
            <LiveDot state={engine ? "ok" : "off"} />{" "}
            {engine?.agent.planner === "local_model" ? "Modèle local actif" : "Planification déterministe, repli garanti"} ·{" "}
            {engine ? `${engine.agent.tools.length} outils` : "outils"} en lecture seule
          </small>
        </span>
        <span className="agent-garde">
          <Lock aria-hidden size={13} /> Aucune écriture, aucune requête libre
        </span>
      </div>
      <div className="interroger-grille">
        <section className="bloc greffe" aria-label="Échange">
          <p className="eyebrow">Questions types</p>
          <div className="suggestions">
            {EXAMPLES.map((e) => (
              <button key={e} type="button" className="bouton bouton--petit" onClick={() => {
                setQuestion(e);
                void ask(e);
              }}>
                {e}
              </button>
            ))}
          </div>
          {asked ? (
            <div className="echange" aria-live="polite">
              <p className="question">
                <span className="eyebrow">Vous</span> {asked}
              </p>
              {acts.length ? (
                <ol className="actes" aria-label="Actes">
                  {acts.map((a, i) => (
                    <li key={i} data-fait={i < acts.length - 1 || result ? "" : undefined}>
                      {i < acts.length - 1 || result ? <CircleCheck aria-hidden size={14} /> : <CircleDashed aria-hidden size={14} className="tourne" />}
                      <span>{a.message}</span>
                      <span className="acte-temps num">+{a.at - started.current < 1000 ? `${Math.max(0, a.at - started.current)} ms` : `${((a.at - started.current) / 1000).toFixed(1).replace(".", ",")} s`}</span>
                    </li>
                  ))}
                </ol>
              ) : null}
              {refused ? (
                <div className="refus">
                  <ShieldCheck aria-hidden size={20} />
                  <p>{result!.answer}</p>
                </div>
              ) : text ? (
                <div className={"reponse" + (abstained ? " reponse--abstention" : "")}>
                  <p className="eyebrow">Registre</p>
                  <p>{text}</p>
                  {pieces.length ? (
                    <p className="renvois">
                      Pièces :{" "}
                      {pieces.map((_, i) => (
                        <a key={i} href={"#piece-" + (i + 1)} onClick={(e) => {
                          e.preventDefault();
                          document.getElementById("piece-" + (i + 1))?.focus();
                        }}>
                          [{i + 1}]
                        </a>
                      ))}
                    </p>
                  ) : null}
                </div>
              ) : busy ? (
                <p className="muted">Consultation du registre…</p>
              ) : null}
              {result?.limitations?.length ? (
                <ul className="limites">
                  {result.limitations.map((l) => (
                    <li key={l}>Limite : {l}</li>
                  ))}
                </ul>
              ) : null}
              {result ? (
                <p className="muted meta-reponse">
                  {clock(result.generated_at, zone)} ·{" "}
                  {result.mode === "deterministic" ? "planification déterministe (sans modèle de langage)" : "Qwen3-4B local"} ·{" "}
                  {result.tool_calls.length} appel{result.tool_calls.length > 1 ? "s" : ""} d’outils ·{" "}
                  <button type="button" className="lien-bouton" onClick={() => setRaw((r) => !r)} aria-expanded={raw}>
                    {raw ? "Masquer les actes" : "Voir les actes"}
                  </button>
                </p>
              ) : null}
              {result?.tool_calls?.length ? (
                <ul className="appels" aria-label="Outils appelés">
                  {result.tool_calls.map((call, i) => (
                    <li key={i} data-statut={call.status}>
                      <code>{call.name}</code>
                    </li>
                  ))}
                </ul>
              ) : null}
              {raw && result ? <pre className="calcul">{JSON.stringify(result.tool_calls, null, 1)}</pre> : null}
              {error ? (
                <p className="read-error" role="alert">
                  {error}
                </p>
              ) : null}
            </div>
          ) : (
            <p className="muted">Posez une question sur les relevés, les prévisions, les sources ou le calendrier.</p>
          )}
          <form className="question-form" onSubmit={submit}>
            <label htmlFor="question" className="visually-hidden">
              Question
            </label>
            <textarea
              id="question"
              value={question}
              maxLength={800}
              rows={2}
              placeholder="Posez une question sur les relevés, prévisions…"
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void ask(question);
                }
              }}
            />
            <button type="submit" className="bouton bouton--plein" disabled={busy || question.trim().length < 2}>
              <Send aria-hidden size={15} /> {busy ? "Consultation…" : "Interroger"}
            </button>
          </form>
          <p className="muted">
            Aucun avis médical ni conseil de lieu de soins. En cas d’urgence : 911. Pour un avis santé : Info-Santé 811.
          </p>
        </section>
        <aside className="bloc pieces" aria-label={`Pièces (${pieces.length})`}>
          <p className="eyebrow">Pièces ({pieces.length})</p>
          {pieces.length ? (
            <ol>
              {pieces.map((id, i) => (
                <li key={id} id={"piece-" + (i + 1)} tabIndex={-1}>
                  <Piece id={id} n={i + 1} sites={sites} />
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted">Les pièces consultées s’affichent ici, au fil de la lecture.</p>
          )}
        </aside>
      </div>
    </div>
  );
}

function Piece({ id, n, sites }: { id: string; n: number; sites: ViewProps["sites"] }) {
  if (id.startsWith("forecast:")) {
    const uuid = id.slice(9);
    return (
      <a href={href("/verifier/preuves/" + uuid)}>
        [{n}] Preuve <span className="hash">{shortHash(uuid, 8, 4)}</span>
      </a>
    );
  }
  const [siteId, sha, revision] = id.split(":");
  const site = sites.find((s) => s.id === siteId);
  return (
    <a href={href("/observer/" + siteId, { t: "provenance" })}>
      [{n}] Relevé · {site ? <><SiteMark index={siteIndex(sites, site.id)} /> {siteLabel(site)}</> : siteId} ·{" "}
      <span className="hash">{shortHash(sha)}</span> · {revision}
    </a>
  );
}
