import { useMemo, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { useApi } from '../useApi'
import { Card, ErrorBox, Loading } from '../components/ui'
import { fmt } from '../format'
import DynamicTwinPanel from '../components/DynamicTwinPanel'

export default function HealthTwinPage() {
  const { data, loading, error, reload } = useApi(api.healthTwin)
  const [growth, setGrowth] = useState('central')
  const [policy, setPolicy] = useState('status_quo')
  const [scenario, setScenario] = useState(null)
  const [scenarioError, setScenarioError] = useState('')
  const [busy, setBusy] = useState(false)
  const activeData = scenario || data
  const rows = useMemo(() => (activeData?.province_year_scenarios || []).filter((r) => r.growth_hypothesis === growth && r.policy === policy), [activeData, growth, policy])
  const national = useMemo(() => {
    const byYear = new Map()
    rows.forEach((r) => {
      const v = byYear.get(r.year) || { year: r.year, population: 0, demand: 0, capacity: 0, gap: 0 }
      v.population += r.population_projected_scenario; v.demand += r.demand_projected_scenario; v.capacity += r.capacity_annual_projected_scenario; v.gap += r.capacity_saturation_gap_scenario || 0
      byYear.set(r.year, v)
    })
    return [...byYear.values()].sort((a, b) => a.year - b.year).map((v) => ({ ...v, ratio: v.capacity / v.demand }))
  }, [rows])
  async function connectEclaireur(){setBusy(true);setScenarioError('');try{setScenario(await api.healthTwinEclaireur())}catch(e){setScenarioError(e.message)}finally{setBusy(false)}}
  if (loading) return <Loading text="Génération des scénarios SantéTwin…" />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const policies = Object.keys(activeData.parameters.policies)
  const chart = (key, label, color) => <ResponsiveContainer width="100%" height={250}><LineChart data={national}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="year"/><YAxis tickFormatter={(v) => fmt(v)}/><Tooltip formatter={(v) => fmt(v, 0)}/><Line type="monotone" dataKey={key} name={label} stroke={color} strokeWidth={2} dot/></LineChart></ResponsiveContainer>
  return <div className="page">
    <DynamicTwinPanel />
    <div className="banner"><strong>Jumeau numérique de scénario — pas une prévision officielle.</strong> Les populations de départ sont RGPH 2024; la demande de départ est simulée. Croissance et effets des politiques sont des paramètres illustratifs, sans inférence causale.</div>
    <div className="grid-2"><Card title="Paramètres du scénario"><button className="btn" disabled={busy} onClick={connectEclaireur}>{busy ? "Calcul..." : "Connecter au scenario ECLAIREUR"}</button>{scenarioError && <ErrorBox error={scenarioError}/>} {scenario && <p>Capacite mobile simulee ajoutee a partir de 2026 par ECLAIREUR; ce ne sont pas des observations.</p>}<label>Croissance annuelle hypothétique <select value={growth} onChange={(e) => setGrowth(e.target.value)}>{Object.entries(activeData.parameters.growth_hypotheses).map(([k,v]) => <option key={k} value={k}>{k} — {(Number(v)*100).toFixed(1)} %/an</option>)}</select></label><label>Politique illustrative <select value={policy} onChange={(e) => setPolicy(e.target.value)}>{policies.map((p) => <option key={p} value={p}>{p.replaceAll('_',' ')}</option>)}</select></label><p className="note">{data.metadata.policy_evaluation}</p></Card>
      <Card title="Population projetée — deux provinces" subtitle="Extrapolation mécanique d'un taux annuel hypothétique.">{chart('population','Population', '#1875ad')}</Card>
      <Card title="Demande annuelle simulée" subtitle="Demande initiale du modèle, multipliée par la croissance et le stress choisi.">{chart('demand','Demande simulée', '#df8518')}</Card>
      <Card title="Capacité et ratio scénario" subtitle="Capacité existante source + éventuelle extension proportionnelle hypothétique."><table><thead><tr><th>Année</th><th>Capacité</th><th>Demande simulée</th><th>Capacité / demande</th><th>Deficit</th></tr></thead><tbody>{national.map((r) => <tr key={r.year}><td>{r.year}</td><td>{fmt(r.capacity)}</td><td>{fmt(r.demand)}</td><td>{fmt(r.ratio,2)}</td><td>{fmt(r.gap,0)}</td></tr>)}</tbody></table><p className="note">Ce ratio agrégé ne mesure ni l'accessibilité, ni les délais, ni la qualité des soins.</p></Card>
    </div>
  </div>
}
