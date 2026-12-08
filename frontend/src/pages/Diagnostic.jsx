import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { api } from '../api'
import { useApi } from '../useApi'
import { COLORS, fmt, TYPE_LABEL } from '../format'
import { Badge, Card, ErrorBox, Loading } from '../components/ui'
import SchematicPlan from '../components/SchematicPlan'
import { IndexStatistics } from '../components/StatsPanels'

export default function Diagnostic() {
  const zones = useApi(() => api.zones())
  const sites = useApi(() => api.sites())
  const [sortKey, setSortKey] = useState('rang_priorite')
  const [typeFilter, setTypeFilter] = useState('tous')
  const [spatial, setSpatial] = useState(null)
  const [spatialError, setSpatialError] = useState('')
  const [spatialBusy, setSpatialBusy] = useState(false)
  const rows = useMemo(() => {
    if (!zones.data) return []
    let r = [...zones.data.zones]
    if (typeFilter !== 'tous') r = r.filter((z) => z.zone_type === typeFilter)
    const asc = sortKey === 'rang_priorite' || sortKey === 'zone_id'
    return r.sort((a, b) => (asc ? (a[sortKey] > b[sortKey] ? 1 : -1) : b[sortKey] - a[sortKey]))
  }, [zones.data, sortKey, typeFilter])

  if (zones.loading || sites.loading) return <Loading />
  if (zones.error) return <ErrorBox error={zones.error} onRetry={zones.reload} />
  if (sites.error) return <ErrorBox error={sites.error} onRetry={sites.reload} />
  const all = zones.data.zones
  async function runSpatial() {
    setSpatialBusy(true); setSpatialError('')
    try { setSpatial(await api.spatialAssociation(999)) } catch (e) { setSpatialError(e.message) } finally { setSpatialBusy(false) }
  }
  const byIvs = [...all].sort((a, b) => b.ivs_demo - a.ivs_demo)

  return (
    <div className="page">
      <div className="grid-2">
        <Card title="Indice de vulnérabilité par zone" subtitle="Indice composite (ICV) calculé sur 4 indicateurs HCP 2024, ce n'est pas l'IVS-TTA officiel. Rouge : forte vulnérabilité (≥ 0,6)">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={byIvs}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="zone_name" tick={{ fontSize: 9 }} interval={0} angle={-60} textAnchor="end" height={90} />
              <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="ivs_demo" name="Vuln. HCP">
                {byIvs.map((z) => <Cell key={z.zone_id} fill={z.forte_vulnerabilite ? COLORS.red : COLORS.light} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Vulnérabilité × éloignement" subtitle="Temps vers la structure existante la plus proche (min) ; taille = demande">
          <ResponsiveContainer width="100%" height={300}>
            <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" dataKey="temps_structure_existante_min" name="Temps" unit=" min" tick={{ fontSize: 11 }} />
              <YAxis type="number" dataKey="ivs_demo" name="Vuln. HCP" domain={[0, 1]} tick={{ fontSize: 11 }} />
              <ZAxis type="number" dataKey="demande_simulee" range={[40, 400]} name="Demande" />
              <Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(v) => fmt(v, 2)}
                labelFormatter={() => ''} />
              <Scatter data={all} fill={COLORS.mid} fillOpacity={0.7} />
            </ScatterChart>
          </ResponsiveContainer>
          <p className="note">En haut à droite : zones à la fois vulnérables et éloignées, donc prioritaires.</p>
        </Card>
      </div>

      <Card title="Classement des zones prioritaires"
        subtitle="Score de priorité = 0,5 × Vuln. HCP + 0,5 × éloignement normalisé (hypothèse de démonstration)">
        <div className="toolbar">
          <label>Trier par
            <select value={sortKey} onChange={(e) => setSortKey(e.target.value)}>
              <option value="rang_priorite">Rang de priorité</option>
              <option value="population">Population</option>
              <option value="ivs_demo">Vulnérabilité</option>
              <option value="demande_simulee">Demande</option>
              <option value="temps_structure_existante_min">Éloignement</option>
            </select>
          </label>
          <label>Type de zone
            <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
              <option value="tous">Tous</option>
              {Object.entries(TYPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <span className="note">{rows.length} zones affichées</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Rang</th><th>Zone</th><th>Type</th><th>Population</th><th>Vuln. HCP</th><th>Demande /an</th><th>Temps estimé vers niveau 2</th><th>Score priorité</th></tr></thead>
            <tbody>
              {rows.map((z) => (
                <tr key={z.zone_id}>
                  <td><strong>{z.rang_priorite}</strong></td>
                  <td>{z.zone_id} <span className="muted">{z.zone_name}</span></td>
                  <td>{TYPE_LABEL[z.zone_type]}</td>
                  <td className="num">{fmt(z.population)}</td>
                  <td className="num">{z.forte_vulnerabilite ? <Badge tone="red">{fmt(z.ivs_demo, 2)}</Badge> : fmt(z.ivs_demo, 2)}</td>
                  <td className="num">{fmt(z.demande_simulee)}</td>
                  <td className="num">{fmt(z.temps_structure_existante_min, 0)} min</td>
                  <td className="num"><div className="bar-cell"><div style={{ width: `${z.score_priorite * 100}%` }} /></div>{fmt(z.score_priorite, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Autocorrélation spatiale exploratoire" subtitle="Moran global et local sur voisinage Queen; tests par permutation, valeurs locales corrigées par Benjamini-Hochberg.">
        <div className="toolbar"><button className="btn" disabled={spatialBusy} onClick={runSpatial}>{spatialBusy ? 'Calcul des permutations…' : 'Calculer Moran et les regroupements locaux'}</button>{spatial && <span>{spatial.permutations} permutations · {spatial.source.boundary_status}</span>}</div>
        {spatialError && <ErrorBox error={spatialError} />}
        {spatial && <><div className="table-scroll"><table><thead><tr><th>Variable</th><th>n</th><th>Moran I</th><th>p permutation (bilatéral)</th><th>Îlots</th></tr></thead><tbody>{Object.entries(spatial.global).map(([key, row]) => <tr key={key}><td>{key === 'indice_vulnerabilite_proxy' ? 'ICV proxy' : 'Temps estimé vers une structure'}</td><td>{row.n}</td><td>{fmt(row.moran_i, 3)}</td><td>{fmt(row.permutation_p_two_sided, 3)}</td><td>{row.n_islands}</td></tr>)}</tbody></table></div><p className="note">{spatial.warning} Limites de source : {spatial.source.boundary_status}; temps de parcours non observés.</p><h4>Regroupements locaux avec p ajusté ≤ 0,05</h4><ul>{Object.entries(spatial.local).flatMap(([key, records]) => records.filter(r => r.significatif_bh_05).map(r => <li key={key+r.zone_id}>{r.zone_name} — {key === 'indice_vulnerabilite_proxy' ? 'ICV proxy' : 'temps estimé'} : {r.quadrant}, p ajusté {fmt(r.p_bh, 3)}</li>))}</ul></>}
      </Card>

      <IndexStatistics />

      <Card title="Carte simplifiée des communes et des structures" subtitle="Coordonnées réelles des chefs-lieux (Wikidata), projetées en km">
        <SchematicPlan zones={all} sites={sites.data.sites} />
      </Card>
    </div>
  )
}
