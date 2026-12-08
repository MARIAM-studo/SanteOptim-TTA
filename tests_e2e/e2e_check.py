"""
Test de bout en bout du frontend (navigateur réel, Chrome headless) + captures d'écran.
Prérequis : backend sur :8000 et frontend sur :5173 lancés.
Lancement : python tests_e2e/e2e_check.py [chemin_chrome]
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "presentation" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
URL = "http://localhost:5173"
results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(("OK   " if cond else "FAIL ") + name)


with sync_playwright() as p:
    kw = {"executable_path": sys.argv[1]} if len(sys.argv) > 1 else {}
    browser = p.chromium.launch(**kw)
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto(URL)
    page.wait_for_selector(".kpi-value")
    page.wait_for_timeout(1200)
    txt = page.inner_text(".main")
    check("Tableau de bord : 45 communes affichées", "45" in page.inner_text(".kpis"))
    check("Tableau de bord : population réelle 687 290", re.search(r"687\s?290", txt) is not None)
    page.screenshot(path=str(SHOTS / "01_tableau_de_bord.png"), full_page=True)

    page.click("text=Diagnostic territorial")
    page.wait_for_selector("table tbody tr")
    page.wait_for_timeout(1000)
    check("Diagnostic : 45 lignes dans le tableau", page.locator(".card table").first.locator("tbody tr").count() == 45)
    page.select_option(".toolbar select >> nth=1", "rural_montagne")
    page.wait_for_timeout(300)
    check("Diagnostic : filtre montagne -> 27 communes rurales de Chefchaouen", page.locator(".card table").first.locator("tbody tr").count() == 27)
    page.select_option(".toolbar select >> nth=1", "tous")
    page.wait_for_selector("text=Statistiques descriptives (45 communes)", timeout=20000)
    dtxt = page.inner_text(".main")
    check("Diagnostic : analyse statistique affichée (Cronbach, Spearman)", "Cronbach" in dtxt and "Spearman" in dtxt)
    check("Diagnostic : indice présenté comme composite, pas IVS-TTA officiel", "pas l'IVS-TTA officiel" in dtxt)
    page.screenshot(path=str(SHOTS / "02_diagnostic.png"), full_page=True)

    page.click("text=Simulation MCLP")
    page.wait_for_selector("text=Couverture de la demande")
    page.wait_for_timeout(1000)
    first = page.inner_text(".sim-results .kpi-value >> nth=0")
    check(f"Simulation S2 automatique : couverture {first}", "87,3" in first)
    page.screenshot(path=str(SHOTS / "03_simulation_S2.png"), full_page=True)
    # Changer de scénario -> S3, lancer
    page.select_option(".form-card select >> nth=0", "S3")
    page.wait_for_timeout(200)
    page.click("text=Lancer la simulation")
    page.wait_for_function("document.querySelector('.sim-results .kpi-value').innerText.includes('92,7')", timeout=15000)
    check("Simulation S3 : couverture 92,7 %", True)
    # Modifier le seuil via le slider (clavier) -> valeur doit changer
    slider = page.locator(".form-card input[type=range] >> nth=2")
    slider.focus()
    for _ in range(3):
        page.keyboard.press("ArrowRight")
    page.click("text=Lancer la simulation")
    page.wait_for_timeout(1500)
    after = page.inner_text(".sim-results .kpi-value >> nth=0")
    check(f"Seuil 35 min : couverture modifiée ({after})", after != "92,7 %")
    # Extension capacitaire
    page.check("text=Extension capacitaire")
    page.click("text=Lancer la simulation")
    page.wait_for_selector("text=Demande réellement servie")
    check("Extension capacitaire : KPI 'demande réellement servie' affiché", True)
    check("Historique : 4 simulations", page.locator("text=Comparer mes simulations").count() == 1
          and page.locator(".card:has-text('Comparer mes simulations') tbody tr").count() == 4)
    page.screenshot(path=str(SHOTS / "04_simulation_capacitaire.png"), full_page=True)
    # Erreur gérée : budget 0 + K 0 sans existants -> doit fonctionner (pas d'erreur), couverture 0
    page.uncheck("text=Extension capacitaire")
    page.uncheck("text=Inclure les structures existantes")
    page.locator(".form-card input[type=range] >> nth=1").fill("0")
    page.click("text=Lancer la simulation")
    page.wait_for_timeout(1500)
    check("Cas limite K=0 sans existants : couverture 0 %", "0,0" in page.inner_text(".sim-results .kpi-value >> nth=0"))

    page.click("text=Comparaison & recommandations")
    page.wait_for_selector("text=Comparaison des trois scénarios")
    page.wait_for_timeout(1500)
    ctext = page.inner_text(".main")
    check("Comparaison : trois taux 83,1 / 87,3 / 92,7", all(v in ctext for v in ("83,1", "87,3", "92,7")))
    check("Comparaison : zones jamais couvertes listées", "Amtar" in ctext and "Laghdir" in ctext and "Mzefroune" in ctext)
    page.wait_for_selector("text=Intervalle à 95 %", timeout=30000)
    ctext = page.inner_text(".main")
    check("Comparaison : incertitude Monte Carlo affichée", "Monte Carlo" in ctext)
    check("Comparaison : communes couvertes sur 45", "/45" in ctext and "/20" not in ctext)
    page.screenshot(path=str(SHOTS / "05_comparaison.png"), full_page=True)
    page.select_option(".toolbar select >> nth=0", "cap")
    page.wait_for_selector("text=MCLP capacitaire (extension) ·", timeout=20000)
    page.wait_for_timeout(800)
    check("Comparaison capacitaire recalculée (77,5 %)", "77,5" in page.inner_text(".main"))
    check("Comparaison capacitaire : demande réellement servie affichée (91,5 %)", "91,5" in page.inner_text(".main"))

    # Responsive
    m = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    m.goto(URL); m.wait_for_selector(".kpi-value"); m.wait_for_timeout(800)
    check("Mobile : menu burger visible", m.is_visible(".burger"))
    m.screenshot(path=str(SHOTS / "06_mobile.png"))
    sw = m.evaluate("document.documentElement.scrollWidth")
    check(f"Mobile : pas de débordement horizontal (largeur {sw})", sw <= 400)

    # Gestion d'erreur : API injoignable
    e = browser.new_page()
    e.route("**/api/**", lambda r: r.abort())
    e.goto(URL); e.wait_for_selector(".state.error", timeout=10000)
    check("API injoignable : message d'erreur affiché", "Impossible de joindre" in e.inner_text(".state.error"))

    real_errors = [x for x in errors if "Failed to load resource" not in x]
    check(f"Aucune erreur JavaScript dans la console ({len(real_errors)})", not real_errors)
    for x in real_errors[:5]:
        print("   ", x[:200])
    browser.close()

ok = sum(r for _, r in results)
print(f"\n{ok}/{len(results)} vérifications réussies")
sys.exit(0 if ok == len(results) else 1)
