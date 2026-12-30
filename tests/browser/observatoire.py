"""Parcours Playwright de l'observatoire : chaque chiffre affiché est confronté à l'API, puis capturé.

Usage : python tests/browser/observatoire.py --url http://127.0.0.1:8765 --out reports/observatoire
Les valeurs affichées sont confrontées à l'API servie par la même origine. Aucune requête externe n'est tolérée.
"""
import argparse
import csv
import io
import json
import os
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from playwright.sync_api import expect, sync_playwright

ZONE = ZoneInfo("America/Toronto")
ABSENT = "n.\u00a0d."


def browser_binary():
    candidates = [os.getenv("FLUXIVANCE_BROWSER_BIN"),
                  r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
    return next((p for p in candidates if p and Path(p).is_file()), None)


def shown(value, digits=0):
    """Rendu fr-CA du chiffre principal : « n. d. » pour une valeur absente, jamais 0."""
    if value is None:
        return ABSENT
    return f"{value:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def weeks_to_christmas(today: date) -> tuple[int, int]:
    """Semaines entre le lundi courant et le lundi de la semaine du prochain 25 décembre."""
    year = today.year if today <= date(today.year, 12, 25) else today.year + 1
    christmas = date(year, 12, 25)
    monday = today - timedelta(days=today.weekday())
    return (christmas - timedelta(days=christmas.weekday()) - monday).days // 7, year


def no_horizontal_scroll(page):
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def check(base, out):
    if urlparse(base).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Cette recette cible un observatoire local.")
    out.mkdir(parents=True, exist_ok=True)
    runs, errors, external = [], [], []
    now = datetime.now(UTC)
    api = base + "/api/v1"

    def watch(page):
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("request", lambda req: external.append(req.url) if req.url.startswith("http") and
                urlparse(req.url).hostname != urlparse(base).hostname else None)

    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=browser_binary(), headless=True)
        desktop = browser.new_context(viewport={"width": 1500, "height": 1024}, locale="fr-CA",
                                      timezone_id="America/Toronto", reduced_motion="reduce",
                                      accept_downloads=True)
        page = desktop.new_page()
        watch(page)

        # Observer : pistes du territoire dans l'ordre géographique, chiffres identiques à l'API.
        page.goto(base + "/#/", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_contain_text(re.compile(r"Les urgences de "))
        expect(page.get_by_role("navigation", name="Navigation principale").get_by_role("link")).to_have_count(4)
        sites = page.request.get(api + "/sites").json()["items"]
        assert len(sites) == 3, sites
        pistes = page.locator("li.piste")
        expect(pistes).to_have_count(len(sites))
        ordered = [s["id"] for s in sorted(sites, key=lambda s: (s["lon"], s["id"]))]
        expect(pistes.first.locator(".piste-identite h2 a")).to_be_visible()
        hrefs = [pistes.nth(i).locator(".piste-identite h2 a").get_attribute("href") for i in range(len(sites))]
        assert hrefs == ["#/observer/" + i for i in ordered], hrefs
        waiting = 0
        for site in sites:
            latest = page.request.get(api + "/sites/" + site["id"] + "/latest").json()
            value = latest["values"]["patients_waiting"]
            waiting += value or 0
            piste = pistes.filter(has=page.locator(f'h2 a[href="#/observer/{site["id"]}"]'))
            expect(piste.locator(".valeur .num")).to_have_text(shown(value) if value is not None else ABSENT)
        expect(page.locator(".resume strong")).to_contain_text(str(waiting))
        expect(page.locator(".piste canvas").first).to_be_visible()
        expect(page.locator(".fraicheur")).to_contain_text(re.compile(r"^Chiffres de \d\d h \d\d, "))
        expect(page.get_by_role("heading", name="Peut-on se fier aux prévisions ?")).to_be_visible()
        assert page.locator("[class*='carte-site'], .hero, .fab").count() == 0
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.fonts.check('600 16px Poppins')"), "Poppins non chargée"
        page.screenshot(path=out / "accueil.png", full_page=True)
        runs.append("Observer : trois pistes ouest-est, chiffres confrontés à l'API, heure des chiffres, Poppins chargée.")

        # Établissement : période, indicateur, tableau et export CSV sourcé.
        site = next(s for s in sites if "JONQUI" in s["name"].upper())
        pistes.filter(has=page.locator(f'h2 a[href="#/observer/{site["id"]}"]')).locator(".piste-identite h2 a").click()
        expect(page.get_by_role("heading", level=1)).to_contain_text(re.compile("Jonquière", re.I))
        page.get_by_role("radiogroup", name="Période").get_by_role("radio", name="7 jours", exact=True).click()
        page.get_by_role("radiogroup", name="Montrer").get_by_role("radio", name="Civières").click()
        page.get_by_role("radiogroup", name="Affichage").get_by_role("radio", name="Tableau").click()
        expect(page.locator("section[aria-label='Relevés'] tbody tr").first).to_be_visible()
        with page.expect_download() as download_info:
            page.get_by_role("link", name="Télécharger (CSV)").click()
        rows = list(csv.DictReader(io.StringIO(Path(download_info.value.path()).read_text(encoding="utf-8-sig"))))
        assert rows and all(r["site_id"] == site["id"] and r["metric"] == "occupancy_pct" and r["raw_sha256"]
                            for r in rows), rows[:2]
        page.get_by_role("tab", name="Origine").click()
        expect(page.locator("section.provenance")).to_be_visible()
        runs.append(f"Établissement Jonquière : 7 jours, civières, tableau, provenance et CSV de {len(rows)} relevés sourcés.")

        # Moteur : modules, modèles et agent lus dans /engine.
        engine = page.request.get(api + "/engine").json()
        page.goto(base + "/#/moteur", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_contain_text("Fonctionnement technique")
        expect(page.locator(".boucle li")).to_have_count(5)
        expect(page.locator(".battement-texte")).to_contain_text(re.compile(r"Relevé MSSS .*Collecte"))
        expect(page.locator("a.module")).to_have_count(6)
        expect(page.locator("li.modele")).to_have_count(len(engine["models"]))
        expect(page.locator(".outils li")).to_have_count(len(engine["agent"]["tools"]))
        if any(m["state"] == "weights_absent" for m in engine["models"]):
            expect(page.get_by_text("Poids non installés").first).to_be_visible()
        page.screenshot(path=out / "moteur.png", full_page=True)
        runs.append(f"Moteur : 6 modules, {len(engine['models'])} modèles et {len(engine['agent']['tools'])} outils de l'agent, "
                    "états lus dans /engine.")

        # Palette de commandes : Ctrl+K, recherche d'un établissement, ouverture.
        page.keyboard.press("Control+k")
        palette = page.get_by_role("dialog", name="Recherche")
        expect(palette).to_be_visible()
        # Le champ prend le curseur juste après l'ouverture : avant, les lettres se perdent.
        expect(palette.get_by_role("combobox")).to_be_focused()
        page.keyboard.type("La Baie")
        page.keyboard.press("Enter")
        baie = next(s for s in sites if "BAIE" in s["name"].upper())
        expect(page).to_have_url(re.compile(r"#/observer/" + baie["id"] + "$"))
        runs.append("Palette : Ctrl+K, recherche « La Baie », ouverture de l'établissement.")

        # Anticiper et Vérifier : état du registre prospectif, sans chiffre inventé.
        status = page.request.get(api + "/sites/" + site["id"] + "/forecasts", params={"metric": "patients_waiting"}).json()
        gated = status.get("status") == "awaiting_g1"
        page.goto(base + "/#/anticiper", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("Et dans les prochaines heures ?")
        if gated:
            expect(page.get_by_text("Aucune prévision pour le moment.")).to_be_visible()
        page.goto(base + "/#/verifier", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("Nos prévisions sont-elles bonnes ?")
        if gated:
            expect(page.get_by_text("Aucun résultat pour le moment.")).to_be_visible()
        runs.append("Anticiper et Vérifier : " + ("registre en attente de G1, aucun score affiché." if gated
                                                  else "registre ouvert, prévisions et évaluations lues."))

        # Fiche de preuve de démonstration : bandeau synthétique et recalcul identique au registre.
        page.goto(base + "/#/verifier/preuves/demo", wait_until="networkidle")
        expect(page.get_by_text(re.compile("^EXEMPLE FICTIF")).first).to_be_visible()
        page.get_by_role("button", name="Refaire le calcul").click()
        expect(page.get_by_text(re.compile(r"^Même résultat\s: écart"))).to_be_visible()
        expect(page.locator(".controles li[data-ok='false']")).to_have_count(0)
        page.screenshot(path=out / "preuve-demo.png", full_page=True)
        runs.append("Fiche de preuve synthétique : sceau, tampon, recalcul identique au registre, contrôles verts.")

        # Fiches réelles, une par état du registre : chiffres de l'API, tampon exact, aucun reste de la fiche précédente.
        kinds = {}
        if not gated:
            for place in sites:
                for model in (None, "lightgbm"):
                    params = {"limit": 1000, **({"model": model} if model else {})}
                    for row in page.request.get(api + f"/sites/{place['id']}/forecasts", params=params).json()["items"]:
                        kinds.setdefault((row["evaluation_status"], row["q10"] is not None), row)
        stamps = {"verified": "Comparée", "awaiting_target": "Enregistrée", "pending": "Chiffre réel attendu",
                  "abstained": "Pas de prévision", "invalid": "Sans chiffre", "missing": "Jamais publié", "conflict": "À examiner"}
        recomputed = page.get_by_text(re.compile(r"^Même résultat\s: écart"))
        # Les fiches vérifiées passent d'abord : leur recalcul ne doit pas rester sur les suivantes.
        for (state, _), row in sorted(kinds.items(), key=lambda k: k[0][0] != "verified"):
            page.goto(base + "/#/verifier/preuves/" + row["id"], wait_until="networkidle")
            slip = page.get_by_role("complementary", name="Talon de la preuve")
            expect(slip.locator(".tampon")).to_have_text(stamps[state])
            expect(recomputed).to_have_count(0)
            expect(page.locator(".controles li[data-ok='false']")).to_have_count(0)
            proof = page.request.get(api + f"/forecasts/{row['id']}/proof").json()["forecast"]
            values = slip.locator("dd.num").all_inner_texts()
            digits = [None if text in (ABSENT, "") else float(text.replace(",", "."))
                      for text in (values[0], values[-2])]
            for text, value in zip(digits, (proof["point"], proof["actual"] if state == "verified" else None)):
                assert (text is None) == (value is None) and (value is None or abs(text - value) <= 0.051), (row, values)
            if state == "verified":
                page.locator(".talon-actions").evaluate("d => { d.open = true }")
                page.get_by_role("button", name="Refaire le calcul").click()
                expect(recomputed).to_be_visible()
            for width in (320, 390, 768, 1024, 1500):
                page.set_viewport_size({"width": width, "height": 1024})
                assert no_horizontal_scroll(page), (state, width)
        for path in ("/", "/anticiper", "/verifier", "/verifier/preuves", "/verifier/sources", "/moteur", "/comprendre", "/a-propos"):
            page.goto(base + "/#" + path, wait_until="networkidle")
            for width in (320, 390, 768, 1024, 1500):
                page.set_viewport_size({"width": width, "height": 1024})
                assert no_horizontal_scroll(page), (path, width)
        runs.append("Huit pages principales : aucun défilement horizontal de 320 à 1500 px.")
        if kinds:
            runs.append(f"Fiches réelles : {len(kinds)} fiches, états {', '.join(sorted({k[0] for k in kinds}))}, "
                        "chiffres identiques à l'API, de 320 à 1500 px sans défilement horizontal.")

        # Comprendre : calendrier civil parcouru jusqu'à Noël.
        weeks, year = weeks_to_christmas(datetime.now(ZONE).date())
        page.goto(base + f"/#/comprendre?s={weeks}", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("À quelles heures y a-t-il le plus de monde ?")
        calendar = page.locator("details", has=page.locator(".semaine"))
        expect(calendar.locator("summary")).to_contain_text("jour férié (Noël)")
        calendar.evaluate("d => { d.open = true }")
        expect(page.get_by_text("Férié : Noël")).to_be_visible()
        runs.append(f"Comprendre : semaine du 25 décembre {year} ({weeks} semaine(s) en avant), férié affiché.")

        # Sources : chaque source du registre apparaît une fois.
        sources = page.request.get(api + "/sources").json()["items"]
        page.goto(base + "/#/verifier/sources", wait_until="networkidle")
        expect(page.locator("article.source")).to_have_count(len(sources))
        runs.append(f"Sources : {len(sources)} sources classées par cycle de qualification.")

        # Interroger : réponse composée de pièces du registre.
        page.goto(base + "/#/interroger", wait_until="networkidle")
        page.get_by_label("Question", exact=True).fill("Quel est le dernier relevé à Jonquière ?")
        page.get_by_role("button", name="Demander", exact=True).click()
        page.get_by_text("D'où vient cette réponse ?").click(timeout=20_000)
        pieces = page.locator(".pieces li")
        expect(pieces.first).to_be_visible()
        expect(pieces.filter(has_text="Jonquière").first).to_be_visible()
        runs.append(f"Interroger : réponse en lecture seule avec {pieces.count()} pièce(s) du registre.")

        # Administration : jeton masqué, API fermée sans jeton.
        page.goto(base + "/#/administration", wait_until="networkidle")
        expect(page.get_by_label("Jeton d'administration")).to_have_attribute("type", "password")
        assert page.request.get(api + "/admin/jobs").status == 401
        runs.append("Administration : jeton masqué, journal refusé sans jeton (401).")

        # Site mis à jour pendant qu'un onglet est ouvert : rechargement automatique, sinon un message et la navigation.
        stale = desktop.new_page()
        stale.goto(base + "/#/", wait_until="networkidle")
        stale.route("**/assets/Comprendre-*.js", lambda route: route.fulfill(status=404), times=1)
        stale.goto(base + "/#/comprendre")
        expect(stale.get_by_role("heading", level=1)).to_have_text("À quelles heures y a-t-il le plus de monde ?")
        stale.route("**/assets/Moteur-*.js", lambda route: route.fulfill(status=404))
        stale.goto(base + "/#/moteur")
        expect(stale.get_by_text("Cette page n'a pas pu s'afficher.")).to_be_visible()
        stale.get_by_role("link", name="Accueil").first.click()
        expect(stale.locator("li.piste").first).to_be_visible()
        stale.close()
        runs.append("Mise à jour du site : un onglet ouvert se recharge seul et ne reste jamais vide.")

        # Thème : bascule clair/sombre sans erreur.
        before = page.evaluate("document.documentElement.dataset.theme")
        page.get_by_role("button", name=re.compile(r"^Passer au thème")).click()
        after = page.evaluate("document.documentElement.dataset.theme")
        assert before != after, (before, after)
        runs.append(f"Thème : bascule de {before} à {after}.")

        # Mobile : barre d'onglets basse, aucune barre de défilement horizontale.
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                     locale="fr-CA", timezone_id="America/Toronto", is_mobile=True, has_touch=True,
                                     reduced_motion="reduce")
        small = mobile.new_page()
        watch(small)
        small.goto(base + "/#/", wait_until="networkidle")
        expect(small.locator("li.piste").first).to_be_visible()
        assert no_horizontal_scroll(small)
        small.evaluate("document.fonts.ready")
        small.screenshot(path=out / "mobile.png", full_page=True)
        tabs = small.get_by_role("navigation", name="Navigation mobile")
        expect(tabs).to_be_visible()
        tabs.get_by_role("link", name="Habitudes").click()
        expect(small.get_by_role("heading", level=1)).to_have_text("À quelles heures y a-t-il le plus de monde ?")
        assert no_horizontal_scroll(small)
        small.goto(base + "/#/verifier/preuves/demo", wait_until="networkidle")
        expect(small.get_by_role("button", name="Refaire le calcul")).to_be_visible()
        assert no_horizontal_scroll(small)
        runs.append("Mobile 390 px : barre d'onglets, Comprendre et fiche de preuve sans défilement horizontal.")

        assert not errors, errors
        assert not external, external
        result = {"status": "PASS", "started_at": now.isoformat(), "finished_at": datetime.now(UTC).isoformat(),
                  "browser": browser.version, "base_url": base, "checks": runs, "page_errors": errors,
                  "external_requests": external}
        (out / "playwright.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        browser.close()
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--out", type=Path, default=Path("reports/observatoire"))
    args = parser.parse_args()
    check(args.url.rstrip("/"), args.out)
