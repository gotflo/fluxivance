import { useEffect, useRef, useState, type FormEvent } from "react";
import { API, siteLabel } from "../data";
import { clock, tied } from "../lib/format";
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

/** Des questions prêtes, écrites avec les hôpitaux du territoire affiché. */
const examples = (names: string[]) => [
  `Combien de personnes attendent à ${names[0]} ?`,
  `Y a-t-il plus de monde que d'habitude à ${names[1] ?? names[0]} ?`,
  `Qu'est-ce qui est prévu à ${names[2] ?? names[0]} dans 3 heures ?`,
  "Quel est le prochain jour férié ?",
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
            ? "Beaucoup de questions en ce moment. Réessayez dans une minute."
            : response.status === 422
              ? "Question trop courte ou trop longue (2 à 800 caractères)."
              : "La réponse n'arrive pas pour le moment. Réessayez dans une minute.",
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
          // Le champ se vide pour la question suivante, sauf si elle est déjà commencée.
          setQuestion((current) => (current.trim() === q ? "" : current));
        } else if (event === "error") {
          setError(String(payload.message ?? "La réponse n'arrive pas pour le moment. Réessayez dans une minute."));
        }
      }
    } catch {
      if (!abort.signal.aborted) setError("La réponse n'arrive pas pour le moment. Réessayez dans une minute.");
    } finally {
      if (controller.current === abort) setBusy(false);
    }
  };

  // Question écrite sur l'accueil (?q=...) : posée une fois, puis retirée de l'adresse.
  const fromHome = route.query.get("q");
  useEffect(() => {
    if (!fromHome) return;
    setQuestion(fromHome);
    void ask(fromHome);
    replaceQuery(route, { q: null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fromHome]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void ask(question);
  };

  const refused = result?.status === "refused";
  // Sans chiffre à donner, la réponse dit déjà pourquoi.
  const limits = (result?.limitations ?? []).filter((l) => !result!.answer.includes(l));

  // Les pages d'où viennent les chiffres : un lien par hôpital, un par prévision, sous la réponse.
  const links = result && !refused ? pieces.filter(oncePerSite) : [];

  return (
    <div className="page interroger">
      <PageHead title="Poser une question">
        <p>Écrivez comme vous parlez. La réponse vient des chiffres du site. Aucun conseil de santé.</p>
      </PageHead>
      <section className="bloc" aria-label="Échange">
        <form className="champ" onSubmit={submit}>
          <input
            type="text"
            aria-label="Votre question"
            value={question}
            maxLength={800}
            placeholder="Écrivez votre question"
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button type="submit" className="bouton bouton--plein" disabled={busy || question.trim().length < 2}>
            {busy ? "Un instant..." : "Demander"}
          </button>
        </form>
        {asked ? (
          <div className="echange" aria-live="polite">
            <p className="question">{asked}</p>
            {result || text ? (
              <p className="reponse">{tied(refused ? result!.answer : text)}</p>
            ) : busy ? (
              <p className="muted">{step}...</p>
            ) : null}
            {limits.length ? (
              <ul className="limites">
                {limits.map((l) => (
                  <li key={l}>{tied(l)}</li>
                ))}
              </ul>
            ) : null}
            {links.length ? (
              <p className="actions pieces">
                {links.map((id) => (
                  <Piece key={id} id={id} sites={sites} />
                ))}
              </p>
            ) : null}
            {result && !refused ? (
              <details className="repli">
                <summary>D'où vient cette réponse ?</summary>
                <p className="note">
                  Répondu à {clock(result.generated_at, zone)}, après {result.tool_calls.length} lecture
                  {result.tool_calls.length > 1 ? "s" : ""} dans la base,{" "}
                  {result.mode === "deterministic"
                    ? "par des règles écrites d'avance, sans intelligence artificielle"
                    : "avec le modèle de langage Qwen3-4B, sans service extérieur"}
                  .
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
        <div className="suggestions">
          <p className="note">{asked ? "Une autre question :" : "Par exemple :"}</p>
          {examples(sites.map(siteLabel)).map((e) => (
            <button
              key={e}
              type="button"
              disabled={busy}
              onClick={() => {
                setQuestion(e);
                void ask(e);
              }}
            >
              {e}
            </button>
          ))}
        </div>
      </section>
      <p className="actions">
        <a href={href("/")}>Voir les hôpitaux</a>
        <a href={href("/comprendre")}>Voir les heures les plus chargées</a>
      </p>
    </div>
  );
}

/** Plusieurs relevés d'un même hôpital mènent à la même page : un seul lien suffit. */
const oncePerSite = (id: string, index: number, all: string[]) =>
  id.startsWith("forecast:") || all.findIndex((other) => other.split(":")[0] === id.split(":")[0]) === index;

function Piece({ id, sites }: { id: string; sites: ViewProps["sites"] }) {
  if (id.startsWith("forecast:")) {
    return <a href={href("/verifier/preuves/" + id.slice(9))}>Voir la prévision et sa preuve</a>;
  }
  const [siteId] = id.split(":");
  const site = sites.find((s) => s.id === siteId);
  return site ? <a href={href("/observer/" + siteId)}>Voir {siteLabel(site)}</a> : null;
}
