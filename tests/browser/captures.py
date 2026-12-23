"""Captures du README, prises sur un observatoire en marche.

Usage : python tests/browser/captures.py --url http://127.0.0.1:8180 --out docs/captures
Les images montrent les données servies à cet instant. Rien n'est retouché.
"""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from observatoire import browser_binary

QUESTION = "Combien de patients attendent à Chicoutimi ?"


def verified_proof(page, api):
    """Dernière prévision à 3 heures déjà vérifiée, pour l'attente au premier hôpital qui en a une."""
    for site in page.request.get(api + "/sites?territory=saguenay").json()["items"]:
        rows = page.request.get(api + f"/sites/{site['id']}/forecasts",
                                params={"metric": "patients_waiting", "horizon": 3, "limit": 200}).json()["items"]
        done = [row for row in rows if row["evaluation_status"] == "verified" and row["model_version"] == "persistence-v1"]
        if done:
            return max(done, key=lambda row: row["target_at"])["id"]
    raise SystemExit("Aucune prévision vérifiée à montrer.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    base, api = args.url.rstrip("/"), args.url.rstrip("/") + "/api/v1"
    args.out.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=browser_binary())

        def visit(name, path, *, size=(1280, 800), dark=False, act=None):
            page = browser.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=2,
                                    color_scheme="dark" if dark else "light", locale="fr-CA",
                                    timezone_id="America/Toronto", reduced_motion="reduce")
            page.goto(base + "/#" + path, wait_until="networkidle")
            expect(page.get_by_role("heading", level=1)).to_be_visible()
            if act:
                act(page)
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(600)
            page.screenshot(path=args.out / f"{name}.png")
            page.close()
            print(name)

        def ask(page):
            page.get_by_label("Question", exact=True).fill(QUESTION)
            page.get_by_role("button", name="Demander", exact=True).click()
            page.get_by_text("D'où vient cette réponse ?").click(timeout=20_000)
            expect(page.locator(".pieces li").first).to_be_visible()

        probe = browser.new_page()
        proof = verified_proof(probe, api)
        probe.close()
        visit("observer", "/", size=(1280, 1240))
        visit("observer-sombre", "/", size=(1280, 1240), dark=True)
        visit("etablissement", "/observer/51218394", size=(1280, 1040))
        visit("preuve", f"/verifier/preuves/{proof}", size=(1280, 640))
        visit("verifier", "/verifier")
        visit("moteur", "/moteur")
        visit("interroger", "/interroger", size=(1280, 960), act=ask)
        visit("mobile", "/", size=(390, 844), act=lambda page: page.evaluate(
            "document.querySelector('.piste').scrollIntoView({block: 'start'}); scrollBy(0, -150)"))
        browser.close()


if __name__ == "__main__":
    main()
