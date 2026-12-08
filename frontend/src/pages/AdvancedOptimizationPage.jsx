import { useState } from 'react'
import { api } from '../api'
import { Card, ErrorBox } from '../components/ui'
import { fmt } from '../format'

export default function AdvancedOptimizationPage() {
  const [p, setP] = useState(4); const [criterion, setCriterion] = useState('worst_case')
  const [equity, setEquity] = useState(''); const [adverse, setAdverse] = useState(1.2)
  const [results, setResults] = useState(null); const [frontier, setFrontier] = useState(null); const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  async function solve() {
    setBusy(true); setError(''); setResults(null)
    const body = { p: Number(p), robust_criterion: criterion, adverse_factor: Number(adverse), equity_gap_max: equity === '' ? null : Number(equity), include_existing: true }
    try { const [median, center] = await Promise.all([api.optimizeAdvanced('p-median', body), api.optimizeAdvanced('p-center', body)]); setResults({ median, center }) }
    catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  async function loadFrontier() { setBusy(true); setError(''); try { setFrontier(await api.optimizationFrontier({ budget_lifecycle_mmad:30, max_sites:Math.min(4,Number(p)), threshold_minutes:20, adverse_factor:Number(adverse) })) } catch (e) { setError(e.message) } finally { setBusy(false) } }
  const card = (name, result) => <Card title={name} subtitle={`${result.robust_criterion} · optimum ${fmt(result.objective_value, 2)} (${result.objective_unit})`}>
    <p>Sites candidats ajoutés ({result.new_sites_p}) : <strong>{result.selected_candidates.map((s) => s.site_name || s.site_id).join(', ') || 'aucun'}</strong></p>
    <div className="table-scroll"><table><thead><tr><th>Profil</th><th>Objectif</th><th>Écart moyen Chefchaouen/Ouezzane</th><th>Couverture ≤ 20 min</th></tr></thead><tbody>{Object.entries(result.scenario_objectives).map(([scenario,value]) => { const e=result.province_equity_by_scenario[scenario]; const prov=Object.values(e.provinces); return <tr key={scenario}><td>{scenario}</td><td>{fmt(value,2)}</td><td>{fmt(e.mean_travel_gap_minutes,1)} min</td><td>{prov.map((x) => `${fmt(x.coverage_pct,1)} %`).join(' / ')}</td></tr> })}</tbody></table></div>
    <p className="note">Critère d'équité : écart des temps moyens pondérés entre provinces. {result.equity_limit_minutes === null ? 'Aucune contrainte maximale imposée.' : `Contrainte appliquée : ${result.equity_limit_minutes} minutes.`}</p>
  </Card>
  return <div className="page">
    <div className="banner"><strong>Optimisation exploratoire.</strong> Les 28 sites existants sont fixes; p compte les candidats ajoutés. Les temps de départ sont calculés/simulés et le facteur défavorable est un stress hypothétique. Les choix ne sont pas des recommandations d'implantation validées.</div>
    <div className="grid-2"><Card title="Paramètres"><label>Nombre de nouveaux candidats p <input type="number" min="0" max="17" value={p} onChange={(e) => setP(e.target.value)} /></label><label>Critère robuste <select value={criterion} onChange={(e) => setCriterion(e.target.value)}><option value="worst_case">Pire cas</option><option value="expected">Espérance (scénarios équiprobables)</option></select></label><label>Facteur adverse sur les temps estimés <input type="number" step="0.05" min="1" max="3" value={adverse} onChange={(e) => setAdverse(e.target.value)} /></label><label>Écart provincial maximal (min; vide = non contraint) <input type="number" min="0" max="600" value={equity} onChange={(e) => setEquity(e.target.value)} /></label><button className="btn" disabled={busy} onClick={solve}>{busy ? 'Résolution MILP…' : 'Comparer P-médiane et P-centre'}</button><button className="btn btn-ghost" disabled={busy} onClick={loadFrontier}>Explore cost / access / equity trade-off</button></Card>
      {error && <ErrorBox error={error} />}{results && <>{card('P-médiane — demande pondérée × temps',results.median)}{card('P-centre — minimisation du pire temps',results.center)}</>}
    </div>
  </div>
}