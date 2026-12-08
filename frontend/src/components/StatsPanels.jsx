import { useState } from 'react'
import { api } from '../api'
import { useApi } from '../useApi'
import { fmt, pct } from '../format'
import { Badge, Card, ErrorBox, Loading } from './ui'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const LABELS = {
  population: 'Population 2024', ipm: 'IPM (HCP)', taux_vulnerabilite_pct: 'Taux de vulnérabilité (%)',
  priv_eau: 'Privation eau (%)', priv_annees_scolarite: 'Privation scolarité (%)', taux_pauvrete_pct: 'Taux de pauvreté (%)',
  ivs_demo: 'Indice composite (ICV)', demande_simulee: 'Demande simulée', temps_structure_niveau2_min: 'Temps estimé niveau 2 (min)',
}
const sig = (p) => (p < 0.01 ? '**' : p < 0.05 ? '*' : 'n.s.')

// Analyse statistique de l'indice et des indicateurs (page Diagnostic). Données : GET /api/statistics
export function IndexStatistics() {
  const st = useApi(() => api.statistics())
  if (st.loading) return <Loading text="Calcul des statistiques…" />
  if (st.error) return <ErrorBox error={st.error} onRetry={st.reload} />
  const d = st.data
  const ix = d.indice
  const rho = d.correlations.rho
  const pv = d.correlations.p_value
  const corrVars = ['ipm', 'taux_vulnerabilite_pct', 'priv_eau', 'priv_annees_scolarite', 'temps_structure_niveau2_min']
  return (
    <div className="grid-2">
      <Card title="Statistiques descriptives (45 communes)" subtitle="Indicateurs HCP 2024 réels ; demande et temps estimés">
        <div className="table-wrap"><table>
          <thead><tr><th>Variable</th><th>Moyenne</th><th>Écart-type</th><th>Médiane</th><th>Min – Max</th><th>CV</th></tr></thead>
          <tbody>{Object.entries(d.descriptives).map(([k, v]) => (
            <tr key={k}><td>{LABELS[k] || k}</td><td className="num">{fmt(v.moyenne, 2)}</td><td className="num">{fmt(v.ecart_type, 2)}</td>
              <td className="num">{fmt(v.mediane, 2)}</td><td className="num">{fmt(v.min, 2)} – {fmt(v.max, 2)}</td><td className="num">{fmt(v.cv, 2)}</td></tr>))}
          </tbody></table></div>
        <p className="note">CV = coefficient de variation (écart-type / moyenne).</p>
      </Card>
      <Card title="Indice composite : formule et robustesse" subtitle="Indice construit pour SanteOptim-TTA, ce n'est pas l'IVS-TTA officiel">
        <p className="note"><strong>ICV</strong> = moyenne à poids égaux des 4 indicateurs normalisés min-max (valeur haute = plus vulnérable).</p>
        <ul className="stat-list">
          <li>Cohérence interne : alpha de Cronbach = <strong>{fmt(ix.cronbach_alpha, 2)}</strong> ; 1er axe de l'ACP = <strong>{pct(ix.acp_part_variance_axe1)}</strong> de la variance.</li>
          <li>Poids tirés au hasard ({ix.monte_carlo_poids.tirages} tirages de Dirichlet) : corrélation de rang médiane avec le classement de référence = <strong>{fmt(ix.monte_carlo_poids.spearman_median, 2)}</strong> (5e centile {fmt(ix.monte_carlo_poids.spearman_p05, 2)}).</li>
          {Object.entries(ix.methodes_alternatives).map(([k, v]) => (
            <li key={k}>Méthode « {k.replace('_', ' ')} » : Spearman {fmt(v.spearman_vs_reference, 2)}, {v.communes_communes_top10}/10 communes en commun dans le top 10.</li>))}
        </ul>
        <h4>Corrélations de Spearman avec l'indice</h4>
        <div className="table-wrap"><table>
          <thead><tr><th>Variable</th><th>ρ</th><th>p</th><th></th></tr></thead>
          <tbody>{corrVars.map((k) => (
            <tr key={k}><td>{LABELS[k]}</td><td className="num">{fmt(rho.ivs_demo[k], 2)}</td><td className="num">{fmt(pv.ivs_demo[k], 3)}</td>
              <td><Badge tone={pv.ivs_demo[k] < 0.05 ? 'teal' : 'grey'}>{sig(pv.ivs_demo[k])}</Badge></td></tr>))}</tbody>
        </table></div>
        <p className="note">Inégalité d'accès : indice de Gini des temps estimés (pondéré par la population) = {fmt(d.inegalites_acces.gini_temps_pondere_population, 2)}.
          ** p &lt; 0,01 ; * p &lt; 0,05 ; n.s. = non significatif (n = 45).</p>
      </Card>
      <IndexWeightExplorer />
      <LorenzCard />
    </div>
  )
}

function LorenzCard() {
  const state = useApi(() => api.lorenz('temps_acces_estime'))
  if (state.loading) return <Card title="Courbe de Lorenz de l'accès estimé"><Loading text="Calcul distributionnel…" /></Card>
  if (state.error) return <ErrorBox error={state.error} onRetry={state.reload} />
  const chart = state.data.population_share.map((x, i) => ({ population: x, access: state.data.value_share[i], equality: x }))
  return <Card title="Courbe de Lorenz des temps d'accès estimés" subtitle="Courbe pondérée par la population; distribution descriptive des temps aux structures existantes.">
    <ResponsiveContainer width="100%" height={250}><LineChart data={chart}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="population" type="number" domain={[0,1]} tickFormatter={v => `${Math.round(v*100)}%`} label={{ value: 'Part cumulée de la population', position: 'insideBottom', offset: -4 }}/><YAxis type="number" domain={[0,1]} tickFormatter={v => `${Math.round(v*100)}%`} label={{ value: 'Part cumulée des temps estimés', angle: -90, position: 'insideLeft' }}/><Tooltip formatter={v => `${(100*Number(v)).toFixed(1)}%`}/><Line dataKey="equality" name="Égalité" stroke="#94a3a8" strokeDasharray="5 5" dot={false}/><Line dataKey="access" name="Lorenz" stroke="#147e79" strokeWidth={3} dot={false}/></LineChart></ResponsiveContainer>
    <p className="note">Gini pondéré = {fmt(state.data.gini, 3)}. Les temps sont estimés sur le réseau; l'indicateur ne représente pas l'utilisation réelle, la qualité ou les résultats des soins.</p>
  </Card>
}


function IndexWeightExplorer() {
  const [weights,setWeights]=useState({ipm:.25,taux_vulnerabilite_pct:.25,priv_eau:.25,priv_annees_scolarite:.25})
  const [result,setResult]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const labels={ipm:'Pauvreté multidimensionnelle',taux_vulnerabilite_pct:'Vulnérabilité',priv_eau:'Privation d’eau',priv_annees_scolarite:'Privation scolaire'}
  async function recalculate(){setBusy(true);setError('');try{setResult(await api.weightedIndex({weights}))}catch(e){setError(e.message)}finally{setBusy(false)}}
  return <Card title="Sensibilité interactive des poids de l’ICV" subtitle="Les poids sont des choix d’analyse. L’indice reste un proxy, jamais un indice officiel du HCP.">
    {Object.entries(weights).map(([key,value])=><label key={key}>{labels[key]} · {(100*value).toFixed(0)} %<input type="range" min="0" max="1" step="0.01" value={value} onChange={e=>setWeights({...weights,[key]:Number(e.target.value)})}/></label>)}
    <button className="btn" disabled={busy} onClick={recalculate}>{busy?'Recalcul…':'Recalculer le classement'}</button>{error&&<ErrorBox error={error}/>}
    {result&&<><p>Corrélation de rang avec la pondération uniforme : <strong>{fmt(result.spearman_vs_reference,3)}</strong>. Les poids sont renormalisés à somme 1.</p><div className="table-wrap"><table><thead><tr><th>Rang pondéré</th><th>Commune</th><th>ICV proxy</th><th>Rang uniforme</th><th>Variation</th></tr></thead><tbody>{result.top10.map(r=><tr key={r.zone_id}><td>{r.rang_pondere}</td><td>{r.commune} ({r.zone_id})</td><td>{fmt(r.score_proxy,3)}</td><td>{r.rang_reference}</td><td>{r.variation_rang>0?'+':''}{r.variation_rang}</td></tr>)}</tbody></table></div><p className="note">{result.warning}</p></>}
  </Card>
}

// Incertitude des résultats liée aux hypothèses de temps (page Comparaison). Données : GET /api/statistics
export function UncertaintyTable() {
  const st = useApi(() => api.statistics())
  if (st.loading) return <Loading text="Simulation Monte Carlo…" />
  if (st.error) return <ErrorBox error={st.error} onRetry={st.reload} />
  const u = st.data.incertitude_temps
  return (
    <Card title="Incertitude liée aux temps estimés (Monte Carlo)"
      subtitle={`${u.tirages} tirages : détour × ${u.multiplicateur_detour.join('–')}, vitesse × ${u.multiplicateur_vitesse.join('–')}, seuil ${u.seuil_minutes} min, sites fixés`}>
      <div className="table-wrap"><table>
        <thead><tr><th>Situation</th><th>Couverture (référence)</th><th>Moyenne</th><th>Intervalle à 95 %</th></tr></thead>
        <tbody>{Object.entries(u.resultats).map(([k, v]) => (
          <tr key={k}><td>{k}</td><td className="num">{pct(v.valeur_reference)}</td><td className="num">{pct(v.moyenne)}</td>
            <td className="num">{pct(v.ic95_bas)} – {pct(v.ic95_haut)}</td></tr>))}</tbody>
      </table></div>
      <p className="note">{u.lecture}</p>
    </Card>
  )
}
