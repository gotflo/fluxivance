import { useEffect, useRef, useState, type FormEvent } from "react";
import { Send, ShieldCheck } from "lucide-react";
import { API, siteLabel } from "../data";
import { clock } from "../lib/format";
import { href, replaceQuery } from "../lib/router";
import { PageHead } from "../components/ui";
import type { ViewProps } from "./common";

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
  "Combien de personnes attendent à Chicoutimi ?",
  "Y a-t-il plus de monde que d'habitude à Jonquière ?",
  "Quelle est la prévision à La Baie dans 3 heures ?",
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
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [step, setStep] = useState("");
  const [pieces, setPieces] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [result, setResult] = useState<Answer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);

  const ask = async (value: string) => {
    const q = value.trim();
    if (q.length < 2 || busy) return;
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setAsked(q);
    setStep("Lecture des chiffres");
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
          setStep(String(payload.message));
        } else if (event === "evidence") {
          const ids = (payload.evidence_ids as string[]) ?? [];
          setPieces((p) => [...new Set([...p, ...ids])]);
        } else if (event === "token") {
          setText((t) => (t ? t + " " : "") + String(payload.text));
        } else if (event === "done") {
          setResult(payload as unknown as Answer);
        } else if (event === "error") {
          setError(String(payload.message ?? "Erreur de l'assistant."));
        }
      }
    } catch (e) {
      if (!abort.signal.aborted) setError(e instanceof Error ? e.message : "Erreur réseau.");
    } finally {
      if (controller.current === abort) setBusy(false);
    }
  };

  // Question transmise par la palette de commandes (?q=...) : posée une fois, puis retirée de l'adresse.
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
      <PageHead title="Poser une question">
        <p>
          Écrivez comme vous parlez. La réponse vient des chiffres gardés par le site ; s'il ne sait pas, il le dit. Il ne
          donne aucun conseil de santé.
        </p>
      </PageHead>
      <section className="bloc greffe" aria-label="Échange">
        <form className="question-form" onSubmit={submit}>
          <label htmlFor="question" className="visually-hidden">
            Question
          </label>
          <textarea
            id="question"
            value={question}
            maxLength={800}
            rows={2}
            placeholder="Votre question"
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void ask(question);
              }
            }}
          />
          <button type="submit" className="bouton bouton--plein" disabled={busy || question.trim().length < 2}>
            <Send aria-hidden size={15} /> {busy ? "Un instant..." : "Demander"}
          </button>
        </form>
        <p className="muted">Par exemple :</p>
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
            {refused ? (
              <div className="refus">
                <ShieldCheck aria-hidden size={20} />
                <p>{result!.answer}</p>
              </div>
            ) : text ? (
              <div className={"reponse" + (abstained ? " reponse--abstention" : "")}>
                <p className="eyebrow">Réponse</p>
                <p>{text}</p>
              </div>
            ) : busy ? (
              <p className="muted">{step}...</p>
            ) : null}
            {result?.limitations?.length ? (
              <ul className="limites">
                {result.limitations.map((l) => (
                  <li key={l}>Limite : {l}</li>
                ))}
              </ul>
            ) : null}
            {result && !refused ? (
              <details className="options">
                <summary>D'où vient cette réponse ?</summary>
                {pieces.length ? (
                  <ul className="pieces" aria-label="Chiffres utilisés">
                    {pieces.filter(oncePerSite).map((id) => (
                      <li key={id}>
                        <Piece id={id} sites={sites} />
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">Aucun chiffre n'a servi à cette réponse.</p>
                )}
                <p className="muted">
                  Répondu à {clock(result.generated_at, zone)}{" "}
                  {result.mode === "deterministic"
                    ? "par des règles écrites d'avance, sans intelligence artificielle"
                    : "avec le modèle de langage Qwen3-4B, installé sur ce poste"}
                  , après {result.tool_calls.length} lecture{result.tool_calls.length > 1 ? "s" : ""} dans la base.
                </p>
              </details>
            ) : null}
            {error ? (
              <p className="read-error" role="alert">
                {error}
              </p>
            ) : null}
          </div>
        ) : null}
      </section>
    </div>
  );
}

/** Plusieurs relevés d'un même hôpital mènent à la même page : un seul lien suffit. */
const oncePerSite = (id: string, index: number, all: string[]) =>
  id.startsWith("forecast:") || all.findIndex((other) => other.split(":")[0] === id.split(":")[0]) === index;

function Piece({ id, sites }: { id: string; sites: ViewProps["sites"] }) {
  if (id.startsWith("forecast:")) {
    return <a href={href("/verifier/preuves/" + id.slice(9))}>La prévision et sa preuve</a>;
  }
  const [siteId] = id.split(":");
  const site = sites.find((s) => s.id === siteId);
  return (
    <a href={href("/observer/" + siteId, { t: "provenance" })}>
      Les chiffres de {site ? siteLabel(site) : siteId} et leur origine
    </a>
  );
}
