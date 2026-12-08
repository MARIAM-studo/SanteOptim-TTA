import { useMemo, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { Card, ErrorBox } from './ui'

const colors = { fixed_only: '#175c47', mobile_only: '#148f91', adaptive_mixed: '#c28a2c', eclaireur_experimental: '#62748b' }

export default function DynamicTwinPanel() {
  const [budget, setBudget] = useState(30)
  const [growth, setGrowth] = useState(0.01)
  const [scenario, setScenario] = useState('baseline')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const rows = useMemo(() => {
    if (!result) return []
    const grouped = new Map()
    for (const row of result.annual_scenarios) {
      const point = grouped.get(row.year) || { year: row.year }
      point[row.policy] = row.total_service_volume_scenario
      grouped.set(row.year, point)
    }
    return [...grouped.values()].sort((a, b) => a.year - b.year)
  }, [result])
  async function run() {
    setBusy(true); setError('')
    try { setResult(await api.healthTwinAnnual({ budget_lifecycle_mmad: Number(budget), lifecycle_years: 7, population_growth_rate: Number(growth), scenario, max_mobile_units: 4 })) }
    catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return <Card title="Jumeau pluriannuel et réallocation" subtitle="Recalcule chaque année quatre politiques sous un même plafond de cycle de vie; les hypothèses restent modifiables.">
    <div className="toolbar">
      <label>Budget plafond (MMAD)<input type="number" min="0" max="500" value={budget} onChange={e => setBudget(e.target.value)} /></label>
      <label>Croissance annuelle hypothétique<input type="number" min="-0.05" max="0.1" step="0.005" value={growth} onChange={e => setGrowth(e.target.value)} /></label>
      <label>Scénario de stress<select value={scenario} onChange={e => setScenario(e.target.value)}><option value="baseline">Référence</option><option value="health_shock_2028">Choc sanitaire 2028</option><option value="access_disruption_2027">Rupture d’accès 2027</option><option value="budget_cut_2028">Baisse budgétaire 2028</option><option value="compound_stress_2028">Choc composé 2028</option></select></label>
      <button className="btn" disabled={busy} onClick={run}>{busy ? 'Calcul annuel…' : 'Simuler les politiques jusqu’en 2030'}</button>
    </div>
    {error && <ErrorBox error={error} />}
    {result && <>
      <div className="chart-box"><ResponsiveContainer width="100%" height={300}><LineChart data={rows}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="year"/><YAxis/><Tooltip/><Line dataKey="fixed_only" name="Structures fixes" stroke={colors.fixed_only} strokeWidth={2}/><Line dataKey="mobile_only" name="Unités mobiles" stroke={colors.mobile_only} strokeWidth={2}/><Line dataKey="adaptive_mixed" name="Mixte adaptatif" stroke={colors.adaptive_mixed} strokeWidth={2}/><Line dataKey="eclaireur_experimental" name="ÉCLAIREUR expérimental" stroke={colors.eclaireur_experimental} strokeWidth={2}/></LineChart></ResponsiveContainer></div>
      <div className="table-wrap"><table><thead><tr><th>Année</th><th>Politique</th><th>Demandes servies simulées</th><th>Non satisfaites</th><th>Couverture</th><th>Coût annuel (MMAD)</th><th>Écart provincial</th></tr></thead><tbody>{result.annual_scenarios.map(r => <tr key={`${r.year}-${r.policy}`}><td>{r.year}</td><td>{r.policy.replaceAll('_',' ')}</td><td>{Math.round(r.total_service_volume_scenario).toLocaleString('fr-FR')}</td><td>{Math.round(r.unmet_demand_scenario).toLocaleString('fr-FR')}</td><td>{(r.coverage_rate_scenario*100).toFixed(1)} %</td><td>{r.annual_cost_mmad_assumed.toFixed(2)}</td><td>{(r.province_coverage_gap_scenario*100).toFixed(1)} pts</td></tr>)}</tbody></table></div>
      <p className="note">Statut : scénario illustratif, sans prévision clinique. Demande et capacités sont simulées, vitesses de déplacement estimées, coûts supposés; l’OPEX des structures existantes est exclu faute de données. Observations ÉCLAIREUR : simulées uniquement, sans persistance.</p>
    </>}
  </Card>
}
