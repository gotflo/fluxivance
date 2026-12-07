/** Point d'état fixe (aucune pulsation) : en marche, en retard ou arrêté. La couleur double un libellé. */
export function LiveDot({ state = "ok" }: { state?: "ok" | "late" | "off" }) {
  return <span className={"live-dot live-dot--" + state} aria-hidden />;
}
