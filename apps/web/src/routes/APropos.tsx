import { PageHead } from "../components/ui";
import { href } from "../lib/router";

const CODE = "https://github.com/gotflo/fluxivance";

/** Ce que fait le site, ce qu'il ne fait pas, et ce qu'il garde de ses visiteurs. Se lit même si l'API est en panne. */
export function APropos() {
  return (
    <div className="page apropos">
      <PageHead title="À propos">
        <p>Fluxivance suit trois urgences du Saguenay : Chicoutimi, Jonquière et La Baie.</p>
      </PageHead>

      <section aria-labelledby="utile-titre">
        <h2 id="utile-titre" className="h3">
          À quoi il sert
        </h2>
        <p>
          À voir combien de personnes sont à l'urgence, et à vérifier si on peut l'annoncer quelques heures d'avance. Quand le
          vrai chiffre arrive, l'erreur est <a href={href("/verifier")}>affichée</a>, petite ou grande.
        </p>
      </section>

      <section aria-labelledby="limites-titre">
        <h2 id="limites-titre" className="h3">
          À quoi il ne sert pas
        </h2>
        <p>
          À choisir un hôpital, à décider de consulter, ni à estimer votre attente : une personne arrivée après vous peut passer
          avant, selon la gravité.
        </p>
        <p>
          Urgence : <strong>911</strong>. Conseil d'une infirmière, jour et nuit : Info-Santé, <strong>811</strong>.
        </p>
      </section>

      <section aria-labelledby="recul-titre">
        <h2 id="recul-titre" className="h3">
          Où en est l'essai
        </h2>
        <p>
          Les prévisions ont commencé le 20&nbsp;décembre&nbsp;2026. Premier bilan le 20&nbsp;janvier&nbsp;2027, puis en
          février et en mars. La façon de les juger a été{" "}
          <a href={CODE + "/blob/main/docs/decisions/0011-regle-des-bilans.md"} target="_blank" rel="noreferrer">
            écrite d'avance
          </a>
          .
        </p>
      </section>

      <section aria-labelledby="vie-privee-titre">
        <h2 id="vie-privee-titre" className="h3">
          Vie privée
        </h2>
        <ul>
          <li>Aucun compte, aucun cookie, aucune mesure des visites.</li>
          <li>Vos choix d'affichage restent dans votre navigateur.</li>
          <li>Les questions posées à l'assistant ne sont pas enregistrées.</li>
          <li>
            Votre adresse Internet sert à limiter le nombre de demandes. Elle reste quelques minutes en mémoire, sans être
            enregistrée.
          </li>
          <li>Les chiffres sont des totaux par hôpital. Le site n'a accès à aucun dossier de patient.</li>
        </ul>
      </section>

      <p>
        Une erreur, une question ?{" "}
        <a href={CODE + "/issues"} target="_blank" rel="noreferrer">
          Écrire sur la page du projet
        </a>
      </p>
    </div>
  );
}
