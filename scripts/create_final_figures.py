"""Create PNG/SVG charts from the archived V5 held-out benchmark using Playwright."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT / "ECLAIREUR_MOBILE_V5_BENCHMARK.json").read_text(encoding="utf-8"))
out = ROOT / "results" / "demo_figures"
out.mkdir(parents=True, exist_ok=True)
colors = ["#175c47", "#148f91", "#8796a4", "#8190a1", "#8190a1", "#be8730"]
rows = data["test_mean_metrics"]

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def bars(title, ylabel, field, percent=False, caveat=""):
    vals = [float(r[field]) * (100 if percent else 1) for r in rows]
    top = max(vals) * 1.2 if vals and max(vals) else 1
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="700" viewBox="0 0 1200 700"><rect width="1200" height="700" fill="#fff"/>']
    svg += [f'<text x="600" y="48" text-anchor="middle" font-family="Arial" font-size="25" font-weight="bold" fill="#153b32">{esc(title)}</text>',
            f'<text x="38" y="340" transform="rotate(-90 38 340)" text-anchor="middle" font-family="Arial" font-size="17" fill="#25343a">{esc(ylabel)}</text>']
    for j in range(5):
        y = 570 - j * 105
        v = top*j/4
        svg += [f'<line x1="110" y1="{y}" x2="1160" y2="{y}" stroke="#dce2dc"/>',f'<text x="100" y="{y+5}" text-anchor="end" font-family="Arial" font-size="13" fill="#64747a">{v:.0f}</text>']
    width = 1050/max(len(rows),1)
    for i,(r,v) in enumerate(zip(rows,vals)):
        h = v/top*420; x=125+i*width+width*.2; y=570-h; w=width*.6
        label = str(r['strategy']).replace('_','\n')
        svg += [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="7" fill="{colors[i%len(colors)]}"/>',
                f'<text x="{x+w/2:.1f}" y="{y-9:.1f}" text-anchor="middle" font-family="Arial" font-size="15" fill="#25343a">{v:.1f}{"%" if percent else ""}</text>',
                f'<text x="{x+w/2:.1f}" y="596" text-anchor="middle" font-family="Arial" font-size="12" fill="#25343a">{esc(label)}</text>']
    footer=f"n={data['replicates_per_split']} graines de test · budget hypothétique commun {data['budget_global_mmad_assumed']} MMAD · {caveat}"
    svg += [f'<text x="110" y="660" font-family="Arial" font-size="14" fill="#64747a">{esc(footer)}</text>','</svg>']
    return ''.join(svg)

figures = {
    "eclaireur_test_consultations": bars("ÉCLAIREUR mobile — consultations cumulées sur le test indépendant","Consultations simulées (moyenne)","consultations_cumulative",caveat="scénarios simulés, pas des observations"),
    "eclaireur_test_vulnerable_coverage": bars("Couverture des besoins vulnérables — test indépendant","Couverture (%)","vulnerable_coverage_rate",percent=True,caveat="vulnérabilité et demande simulées"),
}
diff=data.get("test_paired_consultation_differences",{}).get("eclaireur_benefit_equity_vs_optimized_no_learning",{})
mean=float(diff.get("mean",0)); lo=float(diff.get("ci95_low",0)); hi=float(diff.get("ci95_high",0))
scale=max(abs(lo),abs(hi),1)*1.3; x0=600; x=lambda v: x0+v/scale*450
figures["eclaireur_paired_difference"]=(f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="400" viewBox="0 0 1200 400"><rect width="1200" height="400" fill="#fff"/><text x="600" y="54" text-anchor="middle" font-family="Arial" font-size="25" font-weight="bold" fill="#153b32">Différence appariée des consultations simulées</text><text x="600" y="110" text-anchor="middle" font-family="Arial" font-size="17" fill="#25343a">ÉCLAIREUR orienté équité − tournées optimisées sans apprentissage</text><line x1="150" y1="230" x2="1050" y2="230" stroke="#25343a"/><line x1="600" y1="185" x2="600" y2="280" stroke="#25343a" stroke-width="2"/><line x1="{x(lo):.1f}" y1="230" x2="{x(hi):.1f}" y2="230" stroke="#b64a4e" stroke-width="7"/><circle cx="{x(mean):.1f}" cy="230" r="12" fill="#b64a4e"/><text x="600" y="315" text-anchor="middle" font-family="Arial" font-size="15" fill="#64747a">0 = égalité · IC 95 % [{lo:.2f}, {hi:.2f}] · moyenne {mean:.2f} · n={diff.get('n','NA')}</text><text x="600" y="360" text-anchor="middle" font-family="Arial" font-size="14" fill="#64747a">Résultat historique conservé; tous les intrants sont simulés.</text></svg>')

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    page=browser.new_page(viewport={"width":1200,"height":700},device_scale_factor=2)
    for name,svg in figures.items():
        (out/f"{name}.svg").write_text(svg,encoding="utf-8")
        page.set_content(svg)
        page.screenshot(path=str(out/f"{name}.png"),full_page=True,animations="disabled")
    browser.close()
print(json.dumps({"source":"ECLAIREUR_MOBILE_V5_BENCHMARK.json","figures":sorted(figures)},ensure_ascii=False))
