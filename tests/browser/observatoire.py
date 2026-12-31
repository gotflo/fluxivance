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


WIDTHS = (320, 375, 430, 768, 1024, 1280, 1500)


def refuse(status):
    return lambda route: route.fulfill(status=status, body="{}")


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

        # Accueil : une ligne par hôpital dans l'ordre géographique, chiffres identiques à l'API.
        page.goto(base + "/#/", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_contain_text(re.compile(r"Les urgences de "))
        menu = page.get_by_role("navigation", name="Navigation principale")
        expect(menu.get_by_role("link")).to_have_text(["Accueil", "Habitudes", "Fiabilité", "Poser une question"])
        sites = page.request.get(api + "/sites").json()["items"]
        assert len(sites) == 3, sites
        pistes = page.locator("li.piste")
        expect(pistes).to_have_count(len(sites))
        ordered = [s["id"] for s in sorted(sites, key=lambda s: (s["lon"], s["id"]))]
        hrefs = [pistes.nth(i).locator("h2 a").get_attribute("href") for i in range(len(sites))]
        assert hrefs == ["#/observer/" + i for i in ordered], hrefs
        waiting = 0
        for site in sites:
            values = page.request.get(api + "/sites/" + site["id"] + "/latest").json()["values"]
            waiting += values["patients_waiting"] or 0
            piste = pistes.filter(has=page.locator(f'h2 a[href="#/observer/{site["id"]}"]'))
            expect(piste.locator(".valeur")).to_contain_text(re.compile(rf"^{re.escape(shown(values['patients_waiting']))}\s"))
            expect(piste.locator(".case-fait strong").first).to_have_text(shown(values["patients_present"]))
        expect(page.locator(".resume strong")).to_have_text(re.compile(rf"^{waiting}\s"))
        expect(page.locator(".piste .mini").first).to_be_visible()
        expect(page.locator(".fraicheur")).to_contain_text(re.compile(r"\d{1,2} h \d\d"))
        expect(page.locator("footer")).to_contain_text("911")
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.fonts.check('600 16px Poppins')"), "Poppins non chargée"
        page.screenshot(path=out / "accueil.png", full_page=True)
        runs.append("Accueil : trois hôpitaux d'ouest en est, chiffres confrontés à l'API, heure des chiffres, Poppins chargée.")

        # Établissement : période, indicateur, tableau et export CSV sourcé.
        site = next(s for s in sites if "JONQUI" in s["name"].upper())
        pistes.filter(has=page.locator(f'h2 a[href="#/observer/{site["id"]}"]')).locator("h2 a").click()
        expect(page.get_by_role("heading", level=1)).to_contain_text(re.compile("Jonquière", re.I))
        page.get_by_role("radiogroup", name="Période").get_by_role("radio", name="7 jours", exact=True).click()
        page.get_by_role("radiogroup", name="Montrer").get_by_role("radio", name=re.compile("^Civières")).click()
        expect(page.locator(".courbe canvas")).to_be_visible()
        page.get_by_role("button", name="Voir en tableau").click()
        expect(page.get_by_role("region", name="Chiffres publiés").locator("tbody tr").first).to_be_visible()
        with page.expect_download() as download_info:
            page.get_by_role("link", name="Télécharger (CSV)").click()
        rows = list(csv.DictReader(io.StringIO(Path(download_info.value.path()).read_text(encoding="utf-8-sig"))))
        assert rows and all(r["site_id"] == site["id"] and r["metric"] == "occupancy_pct" and r["raw_sha256"]
                            for r in rows), rows[:2]
        page.get_by_text("D'où viennent ces chiffres ?").click()
        expect(page.locator("section.provenance")).to_be_visible()
        runs.append(f"Établissement Jonquière : 7 jours, civières, tableau, provenance et CSV de {len(rows)} relevés sourcés.")

        # La mesure choisie suit dans le menu ; Retour ramène à la même page, à la même hauteur.
        page.set_viewport_size({"width": 1280, "height": 600})
        page.evaluate("scrollTo(0, 500)")
        page.wait_for_timeout(100)
        # Le clic de Playwright déplace la page avant d'appuyer : celui du navigateur la laisse en place.
        menu.get_by_role("link", name="Habitudes").evaluate("a => a.click()")
        expect(page.get_by_role("radio", name="Civières", exact=True)).to_be_checked()
        assert page.evaluate("scrollY") == 0
        page.go_back()
        expect(page.get_by_role("heading", level=1)).to_contain_text(re.compile("Jonquière", re.I))
        page.wait_for_function("Math.abs(scrollY - 500) < 3")
        page.set_viewport_size({"width": 1500, "height": 1024})
        runs.append("Navigation : la mesure choisie suit dans le menu, Retour ramène à la même hauteur.")

        # Page technique : collecte et modèles lus dans /engine.
        engine = page.request.get(api + "/engine").json()
        page.goto(base + "/#/moteur", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("Fonctionnement technique")
        expect(page.locator(".battement").first).to_be_visible()
        expect(page.locator(".modeles li")).to_have_count(len(engine["models"]))
        page.screenshot(path=out / "moteur.png", full_page=True)
        runs.append(f"Page technique : collecte et {len(engine['models'])} modèles lus dans /engine.")

        # Fiabilité : l'écart affiché vient des mesures de l'API, sans chiffre inventé.
        status = page.request.get(api + "/sites/" + site["id"] + "/forecasts", params={"metric": "patients_waiting"}).json()
        gated = status.get("status") == "awaiting_g1"
        page.goto(base + "/#/verifier", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("Peut-on se fier aux prévisions ?")
        if gated:
            expect(page.get_by_text("Aucune prévision comparée pour le moment.")).to_be_visible()
        else:
            measured = page.request.get(api + "/validation/metrics", params={"metric": "patients_waiting"}).json()["items"]
            bilan = page.locator(".table-bilan tbody tr")
            for index, place in enumerate(ordered):
                row = [m for h in (1, 3, 6) for m in measured
                       if m["site_id"] == place and m["horizon_h"] == h and m["model_version"] == "persistence-v1"]
                texts = bilan.nth(index).locator("td").all_inner_texts()
                assert texts == [str(max(1, int(m["mae"] + 0.5))) for m in row], (texts, row)
            page.get_by_text("Tableau complet, pour les spécialistes").click()
            expect(page.locator(".table-fiches tbody tr")).to_have_count(sum(m["site_id"] == ordered[0] for m in measured))
            page.get_by_role("link", name="Prévisions passées").click()
            expect(page.locator(".table-passees tbody a").first).to_be_visible()
        runs.append("Fiabilité : " + ("registre en attente de G1, aucun score affiché." if gated
                                      else "écarts identiques à l'API, tableau complet et prévisions passées."))

        # Anciennes adresses et adresse inconnue.
        for old, new in (("/previsions", "#/"), (f"/anticiper?site={site['id']}", "#/observer/" + site["id"]),
                         ("/sources", "#/verifier/sources")):
            page.goto(base + "/#" + old, wait_until="networkidle")
            expect(page).to_have_url(base + "/" + new)
        page.goto(base + "/#/nimporte-quoi", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("Cette page n'existe pas.")
        page.get_by_role("link", name="Revenir à l'accueil").click()
        expect(pistes).to_have_count(len(sites))
        runs.append("Adresses : les anciennes mènent à la bonne page, une inconnue est annoncée comme telle.")

        # Fiche de preuve de démonstration : bandeau synthétique et recalcul identique au registre.
        page.goto(base + "/#/verifier/preuves/demo", wait_until="networkidle")
        expect(page.get_by_text(re.compile("^EXEMPLE FICTIF")).first).to_be_visible()
        fold = page.get_by_text("Preuve complète, pour vérifier soi-même")
        fold.click()
        page.get_by_role("button", name="Refaire le calcul").click()
        expect(page.get_by_text(re.compile(r"^Même résultat\s: écart"))).to_be_visible()
        expect(page.locator(".controles li[data-ok='false']")).to_have_count(0)
        page.screenshot(path=out / "preuve-demo.png", full_page=True)
        runs.append("Fiche de preuve synthétique : sceau, recalcul identique au registre, contrôles verts.")

        # Fiches réelles, une par état du registre : chiffres de l'API, état exact, aucun reste de la fiche précédente.
        kinds = {}
        if not gated:
            for place in sites:
                for model in (None, "lightgbm"):
                    params = {"limit": 1000, **({"model": model} if model else {})}
                    for row in page.request.get(api + f"/sites/{place['id']}/forecasts", params=params).json()["items"]:
                        kinds.setdefault((row["evaluation_status"], row["q10"] is not None), row)
        states = {"awaiting_target": "à venir", "pending": "attendu", "abstained": "sans objet", "invalid": "sans chiffre",
                  "missing": "jamais publié", "conflict": "à examiner"}
        recomputed = page.get_by_text(re.compile(r"^Même résultat\s: écart"))
        # Les fiches vérifiées passent d'abord : leur recalcul ne doit pas rester sur les suivantes.
        for (state, _), row in sorted(kinds.items(), key=lambda k: k[0][0] != "verified"):
            page.goto(base + "/#/verifier/preuves/" + row["id"], wait_until="networkidle")
            proof = page.request.get(api + f"/forecasts/{row['id']}/proof").json()["forecast"]
            unit = "\u00a0%" if proof["metric"] == "occupancy_pct" else ""
            whole = lambda value: f"{int(value + 0.5)}{unit}"  # noqa: E731
            expect(page.locator(".resultat dd")).to_have_count(2)
            announced, arrived = page.locator(".resultat dd").all_inner_texts()
            assert announced == ("Aucun chiffre" if proof["point"] is None else whole(proof["point"])), (row, announced)
            assert arrived == (whole(proof["actual"]) if state == "verified" else states[state]), (row, arrived)
            expect(recomputed).to_have_count(0)
            fold.click()
            expect(page.locator(".controles li[data-ok='false']")).to_have_count(0)
            if state == "verified":
                page.get_by_role("button", name="Refaire le calcul").click()
                expect(recomputed).to_be_visible()
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 1024})
                assert no_horizontal_scroll(page), (state, width)
        pages = ("/", "/observer/" + site["id"], "/observer/" + site["id"] + "?v=tableau&t=provenance", "/verifier",
                 "/verifier/preuves", "/verifier/sources", "/moteur", "/comprendre", "/interroger", "/a-propos", "/administration")
        for path in pages:
            page.goto(base + "/#" + path, wait_until="networkidle")
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 1024})
                assert no_horizontal_scroll(page), (path, width)
        page.set_viewport_size({"width": 1500, "height": 1024})
        runs.append(f"{len(pages)} écrans : aucun défilement horizontal de {WIDTHS[0]} à {WIDTHS[-1]} px.")
        if kinds:
            runs.append(f"Fiches réelles : {len(kinds)} fiches, états {', '.join(sorted({k[0] for k in kinds}))}, "
                        "chiffres identiques à l'API, sans défilement horizontal.")

        # Habitudes : calendrier civil parcouru jusqu'à Noël.
        weeks, year = weeks_to_christmas(datetime.now(ZONE).date())
        page.goto(base + f"/#/comprendre?s={weeks}", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_have_text("Quand y a-t-il du monde ?")
        calendar = page.locator("details", has=page.locator(".semaine"))
        expect(calendar.locator("summary")).to_contain_text("jour férié (Noël)")
        calendar.evaluate("d => { d.open = true }")
        expect(page.get_by_text(re.compile(r"^Férié\s: Noël"))).to_be_visible()
        runs.append(f"Habitudes : semaine du 25 décembre {year} ({weeks} semaine(s) en avant), férié affiché.")

        # Sources : chaque source du registre apparaît une fois.
        sources = page.request.get(api + "/sources").json()["items"]
        page.goto(base + "/#/verifier/sources", wait_until="networkidle")
        used = [s for s in sources if s["enabled"] and s["qualification_status"] == "qualified"]
        expect(page.locator("section.bloc")).to_have_count(len(used))
        expect(page.locator(".sources-autres li")).to_have_count(len(sources) - len(used))
        runs.append(f"Sources : {len(used)} utilisée, {len(sources) - len(used)} autres étudiées.")

        # Question posée depuis l'accueil : la réponse s'ouvre sur sa page, avec un lien vers l'hôpital.
        page.goto(base + "/#/", wait_until="networkidle")
        page.get_by_label("Votre question").fill("Combien à Jonquière ?")
        page.get_by_role("button", name="Demander", exact=True).click()
        expect(page.locator(".reponse")).to_contain_text(re.compile(r"Jonquière\s: "), timeout=20_000)
        expect(page.get_by_role("link", name="Voir Jonquière")).to_be_visible()
        page.get_by_label("Votre question").fill("J'ai mal au ventre, où aller ?")
        page.keyboard.press("Enter")
        expect(page.locator(".reponse")).to_contain_text(re.compile("^Si c'est urgent, appelez le 911"), timeout=20_000)
        expect(page.get_by_role("link", name="Voir Jonquière")).to_have_count(0)
        runs.append("Question : réponse avec lien vers l'hôpital, besoin de santé renvoyé d'abord au 911.")

        # Pannes : un message simple, et les chiffres déjà lus restent.
        broken = desktop.new_page()
        for code in (429, 503):
            broken.route("**/api/v1/sites/*/latest", refuse(code))
            broken.route("**/api/v1/sites/*/forecasts?**", refuse(code))
            broken.goto("about:blank")
            broken.goto(base + "/#/", wait_until="networkidle")
            expect(broken.get_by_text("Les chiffres n'arrivent pas pour le moment.").first).to_be_visible()
            expect(broken.locator("li.piste .valeur").first).to_contain_text(ABSENT)
            expect(broken.locator("li.piste .case-prevu").first).to_contain_text(ABSENT)
        broken.route("**/api/v1/assistant/query", refuse(429))
        broken.goto(base + "/#/interroger", wait_until="networkidle")
        broken.get_by_label("Votre question").fill("Combien à Jonquière ?")
        broken.keyboard.press("Enter")
        expect(broken.get_by_role("alert")).to_contain_text("Réessayez dans une minute.")
        expect(broken.get_by_label("Votre question")).to_have_value("Combien à Jonquière ?")
        broken.close()
        runs.append("Pannes 429 et 503 : message simple, aucun chiffre inventé, question gardée pour réessayer.")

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
        expect(stale.get_by_role("heading", level=1)).to_have_text("Quand y a-t-il du monde ?")
        stale.route("**/assets/Moteur-*.js", lambda route: route.fulfill(status=404))
        stale.goto(base + "/#/moteur")
        expect(stale.get_by_text("Cette page n'a pas pu s'afficher.")).to_be_visible()
        stale.get_by_role("link", name="Accueil").first.click()
        expect(stale.locator("li.piste").first).to_be_visible()
        stale.close()
        runs.append("Mise à jour du site : un onglet ouvert se recharge seul et ne reste jamais vide.")

        # Clavier : lien d'évitement en premier, flèches dans un choix.
        page.goto(base + "/#/comprendre", wait_until="networkidle")
        page.reload(wait_until="networkidle")
        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="Aller au contenu")).to_be_focused()
        page.get_by_role("radio", name="En attente", exact=True).focus()
        page.keyboard.press("ArrowRight")
        expect(page.get_by_role("radio", name="Présents", exact=True)).to_be_checked()
        expect(page.get_by_role("radio", name="Présents", exact=True)).to_be_focused()
        runs.append("Clavier : lien d'évitement, choix de la mesure aux flèches.")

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
        expect(small.get_by_role("heading", level=1)).to_have_text("Quand y a-t-il du monde ?")
        assert no_horizontal_scroll(small)
        small.goto(base + "/#/verifier/preuves/demo", wait_until="networkidle")
        small.get_by_text("Preuve complète, pour vérifier soi-même").click()
        expect(small.get_by_role("button", name="Refaire le calcul")).to_be_visible()
        assert no_horizontal_scroll(small)
        runs.append("Mobile 390 px : barre d'onglets, Habitudes et fiche de preuve sans défilement horizontal.")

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
