import { createRoot } from "react-dom/client";
import "@fontsource/poppins/400.css";
import "@fontsource/poppins/500.css";
import "@fontsource/poppins/600.css";
import "@fontsource/poppins/700.css";
import "@fontsource-variable/geist-mono/wght.css";
import "./design/tokens.css";
import "./style.css";
import App from "./App";

// Après une mise à jour du site, un onglet déjà ouvert demande des fichiers qui n'existent plus : il se recharge
// seul, une fois par minute au plus pour ne jamais tourner en boucle.
window.addEventListener("vite:preloadError", () => {
  const last = Number(sessionStorage.getItem("fluxivance-rechargement"));
  if (Date.now() - last < 60_000) return;
  sessionStorage.setItem("fluxivance-rechargement", String(Date.now()));
  window.location.reload();
});

createRoot(document.getElementById("root")!).render(<App />);
