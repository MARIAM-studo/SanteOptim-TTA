"""V2 browser smoke checks. Requires the local API/UI and installed Chrome."""
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5173"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

def main():
    checks=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=CHROME)
        page=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto(URL); page.wait_for_selector(".nav-item")
        for index in range(2,7):
            nav=page.locator(".nav-item").nth(index)
            label=nav.inner_text().strip().splitlines()[-1]; nav.click()
            page.wait_for_function("label => document.querySelector('.main h1')?.innerText === label",arg=label,timeout=15000)
            page.wait_for_selector(".main .card",timeout=30000)
            page.wait_for_timeout(500)
            checks.append((f"module {index}: page and API render",page.locator(".main .card").count()>0))
        page.locator(".nav-item").nth(3).click()
        page.locator(".page input[type=number]").nth(1).fill("2")
        page.locator(".page button.btn").nth(2).click()
        page.wait_for_function("document.querySelectorAll('.page .kpis .kpi-value').length >= 3",timeout=30000)
        checks.append(("ECLAIREUR plans a two-unit fleet",True))
        page.locator(".page button.btn").first.click()
        page.get_by_text("simulated_eclaireur_experiment_not_field_evidence",exact=False).wait_for(timeout=30000)
        page.wait_for_function("document.querySelectorAll('.page .card table tbody tr').length >= 2",timeout=15000)
        checks.append(("ECLAIREUR before/after simulation",True))
        page.locator(".nav-item").nth(4).click()
        page.locator(".page button.btn").nth(1).click()
        page.wait_for_function("document.querySelectorAll('.page .card table tbody tr').length >= 2",timeout=15000)
        checks.append(("ML clustering",True))
        page.locator(".page button.btn").first.click()
        page.get_by_text("Importance globale (moyenne |SHAP|)",exact=False).wait_for(timeout=20000)
        checks.append(("SHAP explanation",True))
        page.locator(".nav-item").nth(5).click()
        page.locator(".page button.btn").first.click()
        page.get_by_text("Capacite mobile simulee ajoutee",exact=False).wait_for(timeout=30000)
        checks.append(("HealthTwin connected to ECLAIREUR",True))
        page.locator(".nav-item").nth(6).click()
        page.locator(".main input[type=number]").first.fill("1")
        page.locator(".page button.btn").first.click()
        page.wait_for_function("document.querySelectorAll('.page .card').length >= 3",timeout=60000)
        checks.append(("P-median and P-center optimization",True))
        browser.close()
    for name,ok in checks: print(("OK   " if ok else "FAIL ")+name)
    print(f"\n{sum(ok for _,ok in checks)}/{len(checks)} V2 browser module checks passed")
    if errors: print("Browser errors:",errors)
    assert all(ok for _,ok in checks) and not errors
if __name__=="__main__": main()



