import { useMemo, useState } from 'react'
import { GeoJSON, MapContainer, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { api } from '../api'
import { useApi } from '../useApi'
import { Card, ErrorBox } from './ui'

export default function MobileVrpPlanner() {
  const { data, loading, error: loadError } = useApi(api.v3Douars)
  const communes = useApi(api.zones)
  const source = useMemo(() => (data?.features || []).filter(f => f.properties?.demand_entity_type === 'source_douar'), [data])
  const [selected, setSelected] = useState([])
  const [units, setUnits] = useState(2)
  const [perCapita, setPerCapita] = useState(0.005)
  const [capacity, setCapacity] = useState(24)
  const [maxRouteMinutes, setMaxRouteMinutes] = useState(480)
  const [serviceMinutes, setServiceMinutes] = useState(10)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [days, setDays] = useState(180)
  const [budget, setBudget] = useState(30)
  const [unitCapex, setUnitCapex] = useState(0.5)
  const [unitOpex, setUnitOpex] = useState(0.65)
  const [routeCost, setRouteCost] = useState(0.15)
  const [joint, setJoint] = useState(null)
  const [jointError, setJointError] = useState('')
  const candidates = useMemo(() => [...source].sort((a,b) => Number(b.properties.population)-Number(a.properties.population)).slice(0,60), [source])
  const chosen = useMemo(() => candidates.filter(f => selected.includes(f.properties.douar_id)), [candidates, selected])
  async function solve() {
    setBusy(true); setError(''); setJoint(null); setJointError('')
    try {
      const consultations = chosen.map(f => Math.max(1, Math.round(Number(f.properties.population) * Number(perCapita))))
      setResult(await api.v3MobileVrp({ douar_ids: selected, estimated_consultations: consultations, units: Number(units), capacity_consultations: Array(Number(units)).fill(Number(capacity)), max_route_time_min: Number(maxRouteMinutes), service_min_per_consultation: Number(serviceMinutes) }))
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  async function solveJoint() {
    setBusy(true); setJointError('')
    try {
      const zoneByName = new Map((communes.data?.zones || []).map(z => [String(z.zone_name).trim().toLocaleLowerCase(), String(z.zone_id)]))
      const douarById = new Map(source.map(f => [String(f.properties.douar_id), f.properties]))
      const routeOptions = result.routes.filter(r => r.consultations_assigned > 0).map((r, i) => {
        const zoneIds = [...new Set(r.legs.map(l => zoneByName.get(String(douarById.get(String(l.to_douar_id))?.commune || '').trim().toLocaleLowerCase())).filter(Boolean))]
        return { route_id: `VRP-${i+1}`, vehicle_id: r.vehicle_id, zone_ids: zoneIds,
          annual_route_cost_mmad: Number(routeCost), annual_consultation_capacity: Number(r.consultations_assigned) * Number(days),
          duration_minutes: Number(r.estimated_route_minutes) }
      }).filter(r => r.zone_ids.length)
      const vehicles = [...new Set(routeOptions.map(r => r.vehicle_id))].map(vehicle_id => ({ vehicle_id,
        capex_mmad: Number(unitCapex), annual_opex_mmad: Number(unitOpex) }))
      if (!routeOptions.length) throw new Error('Aucun package de tournée réalisable à convertir en communes.')
      setJoint(await api.jointAllocation({ compare: true, budget_lifecycle_mmad: Number(budget), horizon_years: 5,
        threshold_minutes: 45, max_facilities: 4, max_routes: routeOptions.length, max_shift_minutes: Number(maxRouteMinutes), vehicles, routes: routeOptions }))
    } catch (e) { setJointError(e.message) } finally { setBusy(false) }
  }
  return <Card title="Tournées multi-véhicules (OR-Tools)" subtitle="CVRP sur temps de plus court chemin du graphe routier estimé, avec capacité de consultations, durée de service et limite de journée.">
    {loadError && <ErrorBox error={loadError}/>}
    <div className="toolbar">
      <label>Douars candidats (choisir dans les 60 plus peuplés)<select multiple size="6" value={selected} onChange={e => setSelected([...e.target.selectedOptions].map(x => x.value))}>{candidates.map(f => <option key={f.properties.douar_id} value={f.properties.douar_id}>{f.properties.name} · {f.properties.commune} · {Number(f.properties.population).toLocaleString('fr-FR')} hab.</option>)}</select></label>
      <label>Véhicules<input type="number" min="1" max="8" value={units} onChange={e => setUnits(e.target.value)}/></label>
      <label>Capacité / véhicule / jour<input type="number" min="1" max="500" value={capacity} onChange={e => setCapacity(e.target.value)}/></label>
      <label>Limite trajet journalier (min)<input type="number" min="30" max="1440" step="30" value={maxRouteMinutes} onChange={e => setMaxRouteMinutes(e.target.value)}/></label>
      <label>Service par consultation (min)<input type="number" min="1" max="240" value={serviceMinutes} onChange={e => setServiceMinutes(e.target.value)}/></label>
      <label>Taux de consultations estimé / habitant<input type="number" min="0.001" max="0.1" step="0.001" value={perCapita} onChange={e => setPerCapita(e.target.value)}/></label>
      <button className="btn" disabled={busy || loading || selected.length === 0} onClick={solve}>{busy ? 'Optimisation OR-Tools…' : 'Optimiser la tournée'}</button>
    </div>
    <p className="note">La demande par douar ci-dessus est construite par un taux modifiable × population RGPH; elle est entièrement simulée et ne représente pas des consultations observées. La journée maximale est modifiable. Coordonnées géographiques et temps routiers restent signalés comme estimés/synthétiques.</p>
    {error && <ErrorBox error={error}/>}
    {result && <>
      <div className="kpis"><div className="kpi"><div className="kpi-label">Douars servis</div><div className="kpi-value">{result.visited_stop_ids.length}</div></div><div className="kpi kpi-amber"><div className="kpi-label">Non servis</div><div className="kpi-value">{result.unserved_stop_ids.length}</div></div><div className="kpi kpi-teal"><div className="kpi-label">Distance réseau estimée</div><div className="kpi-value">{Number(result.summary.estimated_distance_km_total).toFixed(1)} km</div></div></div>
      <MapContainer center={[35.0,-5.2]} zoom={8} style={{height:360,width:'100%',borderRadius:12}}><TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>{result.routes.filter(r => r.route_geojson?.geometry?.coordinates?.length > 1).map(r => <GeoJSON key={r.vehicle_id} data={r.route_geojson} style={{color:['#175c47','#148f91','#c28a2c','#62748b'][Number(String(r.vehicle_id).replace(/\D/g,''))%4],weight:4}}/>)}</MapContainer>
      <div className="table-wrap"><table><thead><tr><th>Véhicule</th><th>Ordre des arrêts</th><th>Consultations simulées</th><th>Durée estimée</th><th>Distance</th><th>Faisable</th></tr></thead><tbody>{result.routes.map(r => <tr key={r.vehicle_id}><td>{r.vehicle_id}</td><td>{r.legs.map(l=>l.to_douar_id).join(' → ') || 'aucun arrêt'}</td><td>{r.consultations_assigned}</td><td>{Number(r.estimated_route_minutes).toFixed(0)} min</td><td>{Number(r.estimated_distance_km).toFixed(1)} km</td><td>{r.feasible ? 'Oui' : 'Non'}</td></tr>)}</tbody></table></div>
      <p className="note">{result.data_status}. Solution {result.status}; la qualité dépend du graphe de routes et des durées supposées.</p>
      <details className="joint-panel"><summary>Réallouer ensemble les sites fixes et packages mobiles</summary>
        <p className="note">Les arrêts VRP sont agrégés par commune puis fournis au MILP; le budget ci-dessous est partagé sur 5 ans. Les montants et jours d'exploitation sont hypothèses.</p>
        <div className="toolbar"><label>Budget global cycle de vie (MMAD)<input type="number" min="0" max="500" value={budget} onChange={e=>setBudget(e.target.value)}/></label><label>Jours de service / an<input type="number" min="1" max="365" value={days} onChange={e=>setDays(e.target.value)}/></label><label>CAPEX unité (MMAD)<input type="number" min="0" step="0.1" value={unitCapex} onChange={e=>setUnitCapex(e.target.value)}/></label><label>OPEX unité annuel (MMAD)<input type="number" min="0" step="0.1" value={unitOpex} onChange={e=>setUnitOpex(e.target.value)}/></label><label>Coût annuel package route (MMAD)<input type="number" min="0" step="0.05" value={routeCost} onChange={e=>setRouteCost(e.target.value)}/></label><button className="btn" disabled={busy || communes.loading} onClick={solveJoint}>{busy ? 'Résolution du MILP…' : 'Comparer fixe / mobile / mixte'}</button></div>
        {jointError && <ErrorBox error={jointError}/>}
        {joint && <><div className="table-wrap"><table><thead><tr><th>Stratégie</th><th>Sites ajoutés</th><th>Consultations annuelles simulées</th><th>Couverture demande</th><th>Coût cycle de vie (MMAD)</th><th>Statut solveur</th></tr></thead><tbody>{joint.strategies.map(s=><tr key={s.strategy}><td>{s.strategy}</td><td>{s.selected_candidate_sites.join(', ') || 'aucun'}</td><td>{Math.round(s.annual_metrics.consultations_served_annual_simulated).toLocaleString('fr-FR')}</td><td>{(100*s.annual_metrics.coverage_rate).toFixed(1)}%</td><td>{Number(s.cost_lifecycle_mmad.total).toFixed(2)}</td><td>{s.solver_status}</td></tr>)}</tbody></table></div><p className="note">{joint.data_status}; l'OPEX des structures existantes n'est pas inclus faute de données.</p></>}
      </details>
    </>}
  </Card>
}
