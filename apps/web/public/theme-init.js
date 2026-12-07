// Pose le thème avant le premier rendu (choix enregistré, sinon préférence système).
// Fichier séparé : la politique CSP du site interdit les scripts en ligne.
(function () {
  var dark = false;
  try {
    var saved = localStorage.getItem("fx-theme");
    dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  } catch (e) {
    dark = false;
  }
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
