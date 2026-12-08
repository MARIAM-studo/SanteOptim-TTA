"""Capture every top-level page and exercise the new mobile/Twin controls.
Requires the local API/UI, Chrome, and the project's Playwright environment.
"""
from pathlib import Path
import json
import os
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "demo_captures"
OUT.mkdir(parents=True, exist_ok=True)
URL = os.environ.get("SANTEOPTIM_FRONTEND_URL", "http://127.0.0.1:5175")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
checks = []
js_errors = []
console_errors = []
http_errors = []

def record(label, ok, detail=""):
    checks.append({"check": label, "passed": bool(ok), "detail": detail})

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1200}, device_scale_factor=1.5)
    page.on("pageerror", lambda exc: js_errors.append(str(exc)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("response", lambda response: http_errors.append({"status": response.status, "url": response.url}) if response.status >= 400 else None)
    page.goto(URL, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_selector(".nav-item")
    nav = page.locator(".nav-item")
    pages = [nav.nth(i).inner_text().strip().splitlines()[-1].strip() for i in range(nav.count())]
    for i, label in enumerate(pages):
        nav.nth(i).click()
        page.wait_for_function("label => document.querySelector('.topbar h1')?.innerText === label", arg=label, timeout=15000)
        page.wait_for_selector(".main .card", timeout=45000)
        page.wait_for_timeout(700)
        slug = ["reseau", "dashboard", "diagnostic", "carte", "eclaireur", "analyses", "santetwin", "optimisation", "simulation", "comparaison"][i]
        page.screenshot(path=str(OUT / f"{i+1:02}_{slug}.png"), full_page=True, animations="disabled")
        record(f"Page {label}: contenu rendu et capture réalisée", page.locator(".main .card").count() > 0)

    # The road-network VRP form runs one selected source douar, with explicit demand assumptions.
    page.locator(".nav-item").filter(has_text="ÉCLAIREUR").click()
    select = page.locator("select[multiple]")
    page.wait_for_function("document.querySelector('select[multiple]')?.options.length > 0", timeout=45000)
    available_ids = [select.locator("option").nth(i).get_attribute("value") for i in range(select.locator("option").count())]
    first = "1510303201001" if "1510303201001" in available_ids else available_ids[0]
    select.select_option(first)
    page.get_by_label("Limite trajet journalier (min)").fill("600")
    page.get_by_role("button", name="Optimiser la tournée").click()
    page.wait_for_function("document.querySelector('.state.error') || [...document.querySelectorAll('.kpi-label')].some(e => e.innerText.toUpperCase().includes('DOUARS SERVIS'))", timeout=60000)
    vrp_error = page.locator(".state.error").all_inner_texts()
    vrp_ok = not vrp_error and any("DOUARS SERVIS" in label.upper() for label in page.locator(".kpi-label").all_inner_texts())
    record("VRP multi-véhicules: calcul OR-Tools depuis l'interface", vrp_ok,
           f"douar={first}; erreur={vrp_error[0] if vrp_error else ''}")
    page.screenshot(path=str(OUT / "04_eclaireur_vrp_execute.png"), full_page=True, animations="disabled")
    if int(page.locator(".kpi-value").nth(-3).inner_text()) > 0:
        page.locator("details.joint-panel summary").click()
        page.get_by_role("button", name="Comparer fixe / mobile / mixte").click()
        page.wait_for_function("document.querySelector('.state.error') || [...document.querySelectorAll('.joint-panel tbody tr')].length >= 3", timeout=120000)
        joint_err = page.locator("details.joint-panel .state.error").all_inner_texts()
        joint_ok = not joint_err and page.locator("details.joint-panel tbody tr").count() >= 3
        record("MILP conjoint lancé depuis les packages VRP à budget égal", joint_ok, joint_err[0] if joint_err else "")
        page.screenshot(path=str(OUT / "04_eclaireur_joint_budget.png"), full_page=True, animations="disabled")
    else:
        record("MILP conjoint lancé depuis les packages VRP à budget égal", False, "VRP sans arrêt faisable")

    page.locator(".nav-item").filter(has_text="SantéTwin").click()
    page.locator(".main .card").first.locator("button").click()
    page.wait_for_function("document.querySelector('.state.error') || document.querySelector('.chart-box .recharts-wrapper')", timeout=60000)
    twin_error = page.locator(".state.error").all_inner_texts()
    twin_ok = not twin_error and page.locator(".chart-box .recharts-wrapper").count() > 0
    record("SantéTwin: simulation annuelle interactive exécutée", twin_ok,
           f"erreur={twin_error[0] if twin_error else ''}")
    page.screenshot(path=str(OUT / "06_santetwin_annuel_execute.png"), full_page=True, animations="disabled")

    # Responsive layout and horizontal overflow.
    mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    mobile.goto(URL, wait_until="domcontentloaded")
    mobile.wait_for_selector(".kpi-value", timeout=30000)
    mobile.screenshot(path=str(OUT / "mobile_dashboard.png"), full_page=True)
    width = mobile.evaluate("document.documentElement.scrollWidth")
    record("Tableau de bord mobile sans débordement horizontal", width <= 410, f"largeur={width}")
    record("Aucune exception JavaScript non gérée", not js_errors, " | ".join(js_errors[:10]))
    browser.close()

(OUT / "checks.json").write_text(json.dumps({"checks": checks, "console_errors": console_errors, "http_errors": http_errors}, ensure_ascii=False, indent=2), encoding="utf-8")
capture_count = sum(1 for path in OUT.glob('*.png') if path.name != 'contact_sheet.png')
print(json.dumps({"passed": sum(x["passed"] for x in checks), "total": len(checks), "console_errors": console_errors, "http_errors": http_errors[:20], "captures": capture_count}, ensure_ascii=False))
raise SystemExit(0 if all(x["passed"] for x in checks) else 1)
