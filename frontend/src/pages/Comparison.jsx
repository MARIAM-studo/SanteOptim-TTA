import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { useApi } from '../useApi'
import { COLORS, fmt, pct, TYPE_LABEL } from '../format'
import { Badge, Card, ErrorBox, Loading } from '../components/ui'
import { UncertaintyTable } from '../components/StatsPanels'

export default function Comparison() {
  const [capacitaire, setCapacitaire] = useState(false)
  const [ponderation, setPonderation] = useState('demande')
  const cmp = useApi(() => api.compare({ capacitaire, ponderation }), [capacitaire, ponderation])
  const zones = useApi(() => api.zones())

  const controls = (
    <div className="toolbar">
      <label>Modèle
        <select value={capacitaire ? 'cap' : 'base'} onChange={(e) => setCapacitaire(e.target.value === 'cap')}>
          <option value="base">MCLP de base</option>
          <option value="cap">MCLP capacitaire (extension)</option>
        </select>
      </label>
      <label>Pondération
        <select value={ponderation} onChange={(e) => setPonderation(e.target.value)}>
          <option value="demande">Demande</option>
          <option value="demande_x_vulnerabilite">Demande × (1 + vulnérabilité)</option>
        </select>
      </label>
      <button className="btn btn-ghost" onClick={cmp.reload}>↻ Recalculer</button>
    </div>
  )
  if (cmp.loading || zones.loading) return <div className="page">{controls}<Loading text="Exécution des 3 scénarios par le MCLP…" /></div>
  if (cmp.error) return <div className="page">{controls}<ErrorBox error={cmp.error} onRetry={cmp.reload} /></div>
  if (zones.error) return <ErrorBox error={zones.error} onRetry={zones.reload} />

  const rows = cmp.data.comparaison
  const base = cmp.data.details[0].situation_sans_nouveaux_sites
  const chart = [
    { nom: 'Actuel', taux: base.taux_couverture_demande * 100, cout: 0, hv: base.taux_couverture_forte_vulnerabilite * 100 },
    ...rows.map((r) => ({ nom: r.scenario_id, taux: r.taux_couverture_demande * 100, cout: r.cout_total_mmad, hv: r.taux_couverture_forte_vulnerabilite * 100 })),
  ]
  const top = zones.data.zones.slice(0, 8)
  const zoneStatus = (zid, r) => !r.zones_non_couvertes.includes(zid)
  const nameOf = Object.fromEntries(zones.data.zones.map((z) => [z.zone_id, z]))
  const sens = cmp.data.sensibilite
  const best = rows.filter((r) => r.cout_par_1000_demandes_gagnees_mmad !== null)
    .sort((a, b) => a.cout_par_1000_demandes_gagnees_mmad - b.cout_par_1000_demandes_gagnees_mmad)[0]
  const last = rows[rows.length - 1]
  const first = rows[0]

  return (
    <div className="page">
      {controls}
      <div className="grid-2">
        <Card title="Évolution de la couverture" subtitle="Part de la demande simulée à moins du seuil (et part de la demande des zones très vulnérables)">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={chart}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="nom" /><YAxis domain={[0, 100]} unit=" %" tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v) => `${fmt(v, 1)} %`} /><Legend />
              <Bar dataKey="taux" name="Demande totale couverte" fill={COLORS.mid} radius={[4, 4, 0, 0]} />
              <Bar dataKey="hv" name="Demande des zones très vulnérables couverte" fill={COLORS.red} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Coûts simulés et couverture" subtitle="Coût total des sites choisis (MMAD fictifs)">
          <ResponsiveContainer width="100%" height={280}>
            <ComposedChart data={chart}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="nom" />
              <YAxis yAxisId="l" tick={{ fontSize: 11 }} unit=" M" />
              <YAxis yAxisId="r" orientation="right" domain={[0, 100]} unit=" %" tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v, n) => (n.startsWith('Coût') ? `${fmt(v, 1)} MMAD` : `${fmt(v, 1)} %`)} /><Legend />
              <Bar yAxisId="l" dataKey="cout" name="Coût total" fill={COLORS.amber} radius={[4, 4, 0, 0]} />
              <Line yAxisId="r" dataKey="taux" name="Couverture" stroke={COLORS.navy} strokeWidth={2} />
            </ComposedChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <Card title="Comparaison des trois scénarios" subtitle={`${cmp.data.modele} · ${cmp.data.avertissement}`}>
        <div className="table-wrap"><table>
          <thead><tr><th>Indicateur</th><th>Actuel</th>{rows.map((r) => <th key={r.scenario_id}>{r.scenario_id} · {r.nom}</th>)}</tr></thead>
          <tbody>
            <tr><td>Budget / K / seuil</td><td>—</td>{rows.map((r) => <td key={r.scenario_id}>{r.budget_mmad} MMAD · {r.max_sites} sites · {r.seuil_minutes} min</td>)}</tr>
            <tr><td>Sites sélectionnés</td><td>—</td>{rows.map((r) => <td key={r.scenario_id}>{r.sites_selectionnes.join(', ') || '—'}</td>)}</tr>
            <tr><td>Coût total</td><td>0</td>{rows.map((r) => <td key={r.scenario_id} className="num">{fmt(r.cout_total_mmad, 1)} MMAD</td>)}</tr>
            <tr><td>Demande couverte</td><td className="num">{fmt(base.demande_couverte)}</td>{rows.map((r) => <td key={r.scenario_id} className="num">{fmt(r.demande_couverte)}</td>)}</tr>
            <tr><td><strong>Taux de couverture de la demande</strong></td><td className="num">{pct(base.taux_couverture_demande)}</td>{rows.map((r) => <td key={r.scenario_id} className="num"><strong>{pct(r.taux_couverture_demande)}</strong></td>)}</tr>
            <tr><td>Demande non couverte</td><td className="num">{fmt(base.demande_non_couverte)}</td>{rows.map((r) => <td key={r.scenario_id} className="num">{fmt(r.demande_non_couverte)}</td>)}</tr>
            <tr><td>Population couverte (RGPH 2024)</td><td className="num">{fmt(base.population_couverte)} ({pct(base.taux_couverture_population)})</td>{rows.map((r) => <td key={r.scenario_id} className="num">{fmt(r.population_couverte)} ({pct(r.taux_couverture_population)})</td>)}</tr>
            <tr><td>Population non couverte</td><td className="num">{fmt(base.population_non_couverte)}</td>{rows.map((r) => <td key={r.scenario_id} className="num">{fmt(r.population_non_couverte)}</td>)}</tr>
            {capacitaire && <tr><td>Demande réellement servie (capacités)</td><td>—</td>{rows.map((r) => <td key={r.scenario_id} className="num">{pct(r.taux_demande_servie_capacitaire)}</td>)}</tr>}
            <tr><td>Communes couvertes</td><td className="num">{base.zones_couvertes}/{base.zones_couvertes + base.zones_non_couvertes}</td>{rows.map((r) => <td key={r.scenario_id} className="num">{r.zones_couvertes}/{base.zones_couvertes + base.zones_non_couvertes}</td>)}</tr>
            <tr><td>Communes très vulnérables non couvertes</td><td>—</td>{rows.map((r) => <td key={r.scenario_id}>{r.communes_tres_vulnerables_non_couvertes.map((z) => nameOf[z]?.zone_name || z).join(', ') || 'aucune'}</td>)}</tr>
            <tr><td>Communes très vulnérables couvertes</td><td className="num">{base.zones_forte_vulnerabilite_couvertes}/{base.zones_forte_vulnerabilite}</td>{rows.map((r) => <td key={r.scenario_id} className="num">{r.zones_forte_vulnerabilite_couvertes}/{r.zones_forte_vulnerabilite}</td>)}</tr>
            <tr><td>Coût par 1 000 consultations gagnées</td><td>—</td>{rows.map((r) => <td key={r.scenario_id} className="num">{r.cout_par_1000_demandes_gagnees_mmad === null ? '—' : `${fmt(r.cout_par_1000_demandes_gagnees_mmad, 2)} MMAD`}</td>)}</tr>
          </tbody>
        </table></div>
      </Card>

      <UncertaintyTable />

      <div className="grid-2">
        <Card title="Sensibilité au seuil d'accessibilité" subtitle={`Scénario ${sens.reference}, MCLP de base`}>
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={sens.par_seuil.map((s) => ({ ...s, taux: s.taux_couverture_demande * 100 }))}>
              <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="seuil_minutes" unit=" min" />
              <YAxis domain={[0, 100]} unit=" %" tick={{ fontSize: 11 }} /><Tooltip formatter={(v) => `${fmt(v, 1)} %`} />
              <Line dataKey="taux" name="Couverture" stroke={COLORS.mid} strokeWidth={2} dot />
            </LineChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Rendements décroissants selon le nombre de sites" subtitle="Budget non limitant, seuil 20 min, MCLP de base">
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={sens.par_nombre_sites.map((s) => ({ ...s, taux: s.taux_couverture_demande * 100 }))}>
              <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="max_sites" />
              <YAxis domain={[0, 100]} unit=" %" tick={{ fontSize: 11 }} /><Tooltip formatter={(v) => `${fmt(v, 1)} %`} />
              <Line dataKey="taux" name="Couverture" stroke={COLORS.teal} strokeWidth={2} dot />
            </LineChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <div className="grid-2">
        <Card title="Zones prioritaires : couvertes selon les scénarios ?" subtitle="Les 8 premières zones du classement de priorité">
          <div className="table-wrap"><table>
            <thead><tr><th>Rang</th><th>Zone</th><th>Type</th><th>IVS</th>{rows.map((r) => <th key={r.scenario_id}>{r.scenario_id}</th>)}</tr></thead>
            <tbody>{top.map((z) => (
              <tr key={z.zone_id}><td>{z.rang_priorite}</td><td>{z.zone_id} <span className="muted">{z.zone_name}</span></td><td>{TYPE_LABEL[z.zone_type]}</td><td className="num">{fmt(z.ivs_demo, 2)}</td>
                {rows.map((r) => <td key={r.scenario_id}>{zoneStatus(z.zone_id, r) ? <Badge tone="teal">✓</Badge> : <Badge tone="red">✗</Badge>}</td>)}</tr>))}
            </tbody></table></div>
        </Card>
        <Card title="Résumé et recommandations (calculés)">
          <ul className="reco">
            <li>Passer de la situation actuelle au scénario {last.scenario_id} fait passer la couverture simulée de <strong>{pct(base.taux_couverture_demande)}</strong> à <strong>{pct(last.taux_couverture_demande)}</strong> pour un coût fictif de {fmt(last.cout_total_mmad, 1)} MMAD.</li>
            {best && <li>Le scénario le plus « efficient » (coût par consultation gagnée) est <strong>{best.scenario_id}</strong> : {fmt(best.cout_par_1000_demandes_gagnees_mmad, 2)} MMAD par 1 000 consultations gagnées.</li>}
            <li>Le site <strong>{first.sites_selectionnes.filter((s) => rows.every((r) => r.sites_selectionnes.includes(s))).join(', ') || '—'}</strong> est retenu dans tous les scénarios : c'est un choix robuste.</li>
            <li>Communes couvertes dans aucun des trois scénarios : <strong>{cmp.data.zones_jamais_couvertes.map((z) => `${nameOf[z]?.zone_name || z} (${z})`).join(', ') || 'aucune'}</strong>. Pour elles, il faut davantage de budget, de nouveaux sites candidats ou des unités mobiles.</li>
            <li>Au-delà de {sens.par_nombre_sites.length - 1} sites, chaque site supplémentaire apporte de moins en moins (rendements décroissants).</li>
            <li className="warn">Ces résultats combinent des données réelles (communes, population, pauvreté, établissements) et des hypothèses (temps de trajet, coûts, capacités) : ils illustrent la méthode et doivent être validés (temps routiers réels, coûts du Ministère) avant toute décision.</li>
          </ul>
        </Card>
      </div>
    </div>
  )
}
