const CODE = "https://github.com/gotflo/fluxivance";

/** Ce que fait le site, ce qu'il ne fait pas, et ce qu'il garde de ses visiteurs. Se lit même si l'API est en panne. */
export function APropos() {
  return (
    <div className="page apropos">
      <header className="page-head">
        <h1>À propos de Fluxivance</h1>
        <p className="page-lede">
          Un observatoire indépendant des urgences du Saguenay. Il garde les chiffres publics, annonce les prochaines
          heures, puis montre s'il avait raison.
        </p>
      </header>

      <div className="apropos-grille">
        <section className="bloc" aria-labelledby="utile-titre">
          <h2 id="utile-titre" className="section-titre">
            À quoi il sert
          </h2>
          <p>
            À suivre le nombre de personnes dans trois urgences, Chicoutimi, Jonquière et La Baie, et à vérifier si on peut
            l'annoncer quelques heures d'avance.
          </p>
          <p>
            Chaque prévision est enregistrée avant l'heure visée et ne peut plus être modifiée. Quand le vrai chiffre arrive,
            l'erreur est <a href="#/verifier">affichée</a>, petite ou grande.
          </p>
        </section>

        <section className="bloc" aria-labelledby="limites-titre">
          <h2 id="limites-titre" className="section-titre">
            À quoi il ne sert pas
          </h2>
          <p>
            À choisir un hôpital, à décider de consulter, ni à estimer votre propre attente. Une personne arrivée avant vous
            peut passer après, selon la gravité.
          </p>
          <p>
            Urgence : <strong>911</strong>. Conseil d'une infirmière, jour et nuit : Info-Santé, <strong>811</strong>.
          </p>
        </section>

        <section className="bloc" aria-labelledby="recul-titre">
          <h2 id="recul-titre" className="section-titre">
            Ce qu'on peut en conclure
          </h2>
          <p>
            Les prévisions réelles ont commencé le 20&nbsp;décembre&nbsp;2026. Un premier bilan est prévu le
            20&nbsp;janvier&nbsp;2027, puis deux autres en février et en mars.
          </p>
          <p>
            La façon de les juger a été{" "}
            <a href={CODE + "/blob/main/docs/decisions/0011-regle-des-bilans.md"} target="_blank" rel="noreferrer">
              écrite d'avance
            </a>
            , pour ne pas la choisir après avoir vu les résultats.
          </p>
        </section>

        <section className="bloc" aria-labelledby="vie-privee-titre">
          <h2 id="vie-privee-titre" className="section-titre">
            Vie privée
          </h2>
          <ul className="apropos-liste">
            <li>Aucun compte, aucun cookie, aucune mesure des visites, rien qui vienne d'un autre site.</li>
            <li>Vos choix d'affichage restent dans votre navigateur.</li>
            <li>Les questions posées à l'assistant ne sont pas enregistrées.</li>
            <li>
              Votre adresse Internet sert à limiter le nombre de demandes par visiteur. Elle reste en mémoire quelques
              minutes, sans être enregistrée.
            </li>
            <li>Les chiffres affichés sont des totaux par hôpital. Le site n'a accès à aucun dossier de patient.</li>
          </ul>
        </section>
      </div>

      <p className="apropos-fin">
        Fluxivance est un projet de gotflo, sans lien avec le ministère, les hôpitaux ni Temps aux Urgences. Pour signaler
        une erreur ou poser une question :{" "}
        <a href={CODE + "/issues"} target="_blank" rel="noreferrer">
          la page du projet
        </a>
        .
      </p>
    </div>
  );
}
