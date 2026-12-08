import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { Card, ErrorBox } from './ui'

const NAMES = {
  fixed_nonadaptive: 'Tournées fixes non adaptatives',
  optimized_no_learning: 'Tournées optimisées sans apprentissage',
  adaptive_random: 'Adaptation avec exploration aléatoire',
  thompson_sampling: 'Thompson Sampling',
  ucb: 'Upper Confidence Bound (UCB)',
  eclaireur_benefit_equity: 'ÉCLAIREUR orienté bénéfice et équité',
}
const n = (value, digits = 1) => Number(value ?? 0).toLocaleString('fr-FR', { maximumFractionDigits: digits })

export default function MobileBenchmarkPanel() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let active = true
    api.mobileBenchmark().then((result) => { if (active) setData(result) }).catch((e) => { if (active) setError(e.message) })
    return () => { active = false }
  }, [])
  async function rerun() {
    setBusy(true); setError('')
    try { setData(await api.runMobileBenchmark({ replicates: 100 })) }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  const metrics = data?.test_mean_metrics || []
  const chart = metrics.map((row) => ({ ...row, label: NAMES[row.strategy] || row.strategy, vulnerable_coverage_pct: 100*Number(row.vulnerable_coverage_rate) }))
  const paired = data?.test_paired_consultation_differences?.eclaireur_benefit_equity_vs_optimized_no_learning
  return <Card title="ÉCLAIREUR mobile — évaluation longitudinale" subtitle="Six stratégies comparées sur les mêmes scénarios simulés; ensembles de développement, validation et test indépendants.">
    <div className="toolbar">
      <button className="btn primary" disabled={busy} onClick={rerun}>{busy ? 'Simulation en cours (300 blocs de graines)…' : 'Relancer le benchmark (300 blocs de graines)'}</button>
      {data && <span role="status">Test indépendant : {data.replicates_per_split} graines · budget commun hypothétique {n(data.budget_global_mmad_assumed, 2)} MMAD</span>}
    </div>
    {error && <ErrorBox error={error} />}
    {data && <>
      <div className="banner"><strong>Résultats simulés, pas des observations sanitaires.</strong> La demande, les arrivées et les temps de déplacement sont modélisés; les coûts sont des hypothèses. Le regret est calculé par rapport à une borne optimiste sans temps de trajet, non au VRP optimal.</div>
      <div className="grid-2">
        <Card title="Consultations cumulées — test indépendant"><ResponsiveContainer width="100%" height={290}><BarChart data={chart} margin={{ bottom: 55 }}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="label" angle={-18} textAnchor="end" interval={0} height={80}/><YAxis/><Tooltip/><Bar dataKey="consultations_cumulative" name="Consultations simulées" fill="#287f9f"/></BarChart></ResponsiveContainer></Card>
        <Card title="Couverture des besoins vulnérables"><ResponsiveContainer width="100%" height={290}><BarChart data={chart} margin={{ bottom: 55 }}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="label" angle={-18} textAnchor="end" interval={0} height={80}/><YAxis unit=" %"/><Tooltip formatter={(v) => `${n(100*Number(v), 2)} %`}/><Bar dataKey="vulnerable_coverage_pct" name="Besoins vulnérables desservis (simulés)" fill="#d9983f"/></BarChart></ResponsiveContainer></Card>
      </div>
      <div className="table-scroll"><table><thead><tr><th>Stratégie</th><th>Consultations</th><th>Demande non satisfaite</th><th>Couverture vulnérable</th><th>Coût/consultation (MMAD)</th><th>Distance estimée (km)</th><th>Trajet (h)</th><th>Regret proxy</th><th>Équité : écart</th><th>Réduction d’incertitude proxy</th></tr></thead><tbody>
        {metrics.map((row) => <tr key={row.strategy}><td>{NAMES[row.strategy] || row.strategy}</td><td>{n(row.consultations_cumulative)}</td><td>{n(row.unmet_demand_cumulative_simulated)}</td><td>{n(100*row.vulnerable_coverage_rate, 2)} %</td><td>{n(row.cost_per_consultation_mmad, 5)}</td><td>{n(row.distance_km_network_estimated, 0)}</td><td>{n(row.travel_time_hours_network_estimated)}</td><td>{n(row.cumulative_regret_vs_zero_travel_capacity_upper_bound)}</td><td>{n(100*row.equity_gap_commune_need_coverage, 2)} pts</td><td>{n(row.uncertainty_variance_reduction_gamma_proxy, 5)}</td></tr>)}
      </tbody></table></div>
      {paired && <p className="note">ÉCLAIREUR moins tournées optimisées sans apprentissage : {n(paired.mean, 2)} consultations (IC95 % {n(paired.ci95_low, 2)} à {n(paired.ci95_high, 2)}; n={paired.n}). Le résultat est négatif dans le test enregistré : aucun gain d’ÉCLAIREUR n’est démontré. Méthode adaptative retenue sur validation : {NAMES[data.selected_adaptive_on_validation] || data.selected_adaptive_on_validation}.</p>}
      <p className="note">Provenance : {data.demand_data_status} · {data.travel_data_status}. Ce benchmark ne persiste pas de données terrain et n’alimente pas SantéTwin.</p>
    </>}
    {!data && !error && <p role="status">Chargement du benchmark pré-calculé…</p>}
  </Card>
}
