import { useMemo, useState } from 'react'
import { api } from '../api'
import { useApi } from '../useApi'
import { Badge, Card, ErrorBox, Loading } from '../components/ui'
import MobileBenchmarkPanel from '../components/MobileBenchmarkPanel'
import MobileVrpPlanner from '../components/MobileVrpPlanner'

export default function EclaireurPage() {
  const { data, loading, error, reload } = useApi(() => api.eclaireurCandidates(45))
  const [depot, setDepot] = useState('')
  const [capacity, setCapacity] = useState(120)
  const [unitCount, setUnitCount] = useState(1)
  const [route, setRoute] = useState(null)
  const [routeError, setRouteError] = useState('')
  const [observations, setObservations] = useState([])
  const [zone, setZone] = useState('')
  const [outcome, setOutcome] = useState(1)
  const [evidence, setEvidence] = useState('simulated')
  const [source, setSource] = useState('')
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10))
  const [update, setUpdate] = useState(null)
  const [updateError, setUpdateError] = useState('')
  const [busy, setBusy] = useState(false)
  const [experiment, setExperiment] = useState(null)
  const [experimentError, setExperimentError] = useState('')
  const candidates = data?.candidates || []
  const ids = useMemo(() => candidates.map((c) => c.site_id), [candidates])
  if (loading) return <Loading text="Calcul de la valeur d’information…" />
  if (error) return <ErrorBox error={error} onRetry={reload} />

  async function runExperiment() { setBusy(true); setExperimentError(''); try { setExperiment(await api.eclaireurExperiment({survey_stops:6,unit_count:Number(unitCount),daily_capacity_assumed:Number(capacity),seed:2026})) } catch(e) { setExperimentError(e.message) } finally { setBusy(false) } }
  async function makeRoute() {
    setBusy(true); setRouteError(''); setRoute(null)
    try { setRoute(await api.eclaireurMobileRoute({ depot_zone_id: depot || ids[0], daily_capacity_assumed: Number(capacity), unit_count: Number(unitCount) })) }
    catch (e) { setRouteError(e.message) } finally { setBusy(false) }
  }
  async function addObservation() {
    if (!zone) return
    const row = { site_id: zone, outcome: Number(outcome), data_status: evidence }
    if (evidence === 'observed') { row.source_note = source; row.observed_at = date }
    const next = [...observations, row]; setObservations(next); setBusy(true); setUpdateError('')
    try { setUpdate(await api.eclaireurActiveLearning({ observations: next, next_sites: 10 })) }
    catch (e) { setUpdateError(e.message); setObservations(observations) } finally { setBusy(false) }
  }
  const sorted = update?.next_survey_sites || candidates
  const plannedRoutes = route ? (route.routes || [route]) : []
  const plannedStops = plannedRoutes.flatMap((r) => r.ordered_stop_ids || [])
  const unservedStops = route?.unassigned_stop_ids || [...new Set(plannedRoutes.flatMap((r) => r.unserved_stop_ids || []))]
  const totalDistance = plannedRoutes.reduce((sum, r) => sum + Number(r.distance_km_geodesic || 0), 0)
  return <div className="page">
    <MobileBenchmarkPanel />
    <MobileVrpPlanner />
    <Card title="Expérience de service et d’apprentissage (simulation)" subtitle="Valeur de l’information, service immédiat, tournées multi-unités, réentraînement simulé, réoptimisation et comparaison à une stratégie sans collecte."><button className="btn" disabled={busy} onClick={runExperiment}>{busy ? 'Simulation en cours…' : 'Exécuter la comparaison avant / après'}</button>{experimentError && <ErrorBox error={experimentError}/>} {experiment && <><p role="status">{experiment.status} · {experiment.selection.active_learning_visited.length} zones explorées; variance Beta moyenne {Number(experiment.selection.mean_prior_variance_all_communes).toFixed(4)} ? {Number(experiment.selection.mean_posterior_variance_all_communes).toFixed(4)}.</p><div className="table-scroll"><table><thead><tr><th>Stratégie</th><th>Accès simulé</th><th>Bénéfice synthétique</th><th>Écart d’équité</th><th>Co?t cycle de vie (MMAD)</th></tr></thead><tbody>{Object.entries(experiment.comparison).filter(([k,v])=>typeof v==='object'&&v.combined_access_rate_scenario!==undefined).map(([k,v])=><tr key={k}><td>{k.replaceAll('_',' ')}</td><td>{(100*v.combined_access_rate_scenario).toFixed(1)}%</td><td>{Number(v.simulated_expected_health_service_benefit_weight).toLocaleString('fr-FR',{maximumFractionDigits:0})}</td><td>{(100*v.province_equity_gap_scenario).toFixed(1)} pts</td><td>{Number(v.lifecycle_cost_mmad_scenario).toFixed(2)}</td></tr>)}</tbody></table></div><p>Modèle réentraîné : {experiment.model_update.model}; Brier proxy {Number(experiment.model_update.before_brier_proxy_vs_hidden_scenario_probability).toFixed(4)} ? {Number(experiment.model_update.after_brier_proxy_vs_hidden_scenario_probability).toFixed(4)}. Sites modifiés : {experiment.investment_reoptimization.investment_sites_changed ? 'oui' : 'non'}; arrêts mobiles apr?s optimisation : {experiment.comparison.eclaireur_mobile_plus_reoptimized_fixed.mobile_stop_count}.</p><p className="note">{experiment.warning}</p></>}</Card>
    <div className="banner"><strong>ÉCLAIREUR — prototype de planification et de collecte.</strong> Les priorités reposent sur un prior Beta(1,1), la vulnérabilité communale et une pénalité de déplacement. Elles ne sont ni un diagnostic ni une mesure de besoin sanitaire.</div>
    <div className="grid-2">
      <Card title="Priorité de collecte (Active Learning)" subtitle="Gain attendu de réduction d'incertitude; priorité de planification uniquement.">
        <div className="table-scroll"><table><thead><tr><th>Commune candidate</th><th>Priorité VOI</th><th>Vulnérabilité proxy</th><th>Temps estimé</th></tr></thead><tbody>{sorted.slice(0,12).map((c) => <tr key={c.site_id}><td>{c.commune || c.site_id}</td><td>{Number(c.voi_score).toFixed(5)}</td><td>{Number(c.vulnerability).toFixed(3)}</td><td>{Number(c.travel_time_min).toFixed(0)} min</td></tr>)}</tbody></table></div>
        <p className="note">Aucun résultat de collecte terrain n'est présent. Les priorités changent uniquement après saisie de données avec leur statut.</p>
      </Card>
      <Card title="Réoptimiser après une collecte" subtitle="Saisir uniquement une observation de terrain vérifiée comme « réelle »; une donnée de démonstration ne modifie pas le posterior.">
        <label>Commune <select value={zone || ids[0] || ''} onChange={(e) => setZone(e.target.value)}>{candidates.map((c) => <option key={c.site_id} value={c.site_id}>{c.commune}</option>)}</select></label>
        <label>Indicateur binaire de recherche <select value={outcome} onChange={(e) => setOutcome(e.target.value)}><option value="1">Présence (1)</option><option value="0">Absence (0)</option></select></label>
        <label>Provenance <select value={evidence} onChange={(e) => setEvidence(e.target.value)}><option value="simulated">Simulation de démonstration</option><option value="observed">Observation réelle collectée</option></select></label>
        {evidence === 'observed' && <><label>Source / protocole <input value={source} onChange={(e) => setSource(e.target.value)} placeholder="Référence non nominative" /></label><label>Date de collecte <input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label></>}
        <button className="btn" disabled={busy || (evidence === 'observed' && !source.trim())} onClick={addObservation}>Ajouter et recalculer les priorités</button>
        {updateError && <ErrorBox error={updateError} />}
        {update && <p role="status">Mise à jour calculée. Lignes simulées ignorées : <strong>{update.synthetic_rows_ignored}</strong>. Les observations sont conservées en mémoire dans cette page uniquement; aucune persistance n'est activée.</p>}
      </Card>
      <Card title="Planification des unités mobiles" subtitle="La tournée utilise un détour géodésique, pas un calcul de réseau routier.">
        <label>Point de départ (chef-lieu choisi comme proxy) <select value={depot || ids[0] || ''} onChange={(e) => setDepot(e.target.value)}>{candidates.map((c) => <option key={c.site_id} value={c.site_id}>{c.commune}</option>)}</select></label>
        <label>Capacité journalière simulée (consultations) <input type="number" min="0" max="500" value={capacity} onChange={(e) => setCapacity(e.target.value)} /></label>
        <label>Nombre d’unités mobiles <input type="number" min="1" max="10" value={unitCount} onChange={(e) => setUnitCount(e.target.value)} /></label>
        <button className="btn" disabled={busy} onClick={makeRoute}>{busy ? 'Calcul…' : 'Calculer une tournée de scénario'}</button>
        {routeError && <ErrorBox error={routeError} />}
        {route && <><div className="kpis"><div><div className="kpi-label">Arrêts proposés</div><div className="kpi-value">{plannedStops.length}</div></div><div><div className="kpi-label">Arrêts non servis</div><div className="kpi-value">{unservedStops.length}</div></div><div><div className="kpi-label">Distance simulée</div><div className="kpi-value">{totalDistance.toFixed(1)} km</div></div></div><p>Ordre : {plannedStops.join(' -> ') || 'aucun arrêt faisable avec les paramètres actuels'}.</p><Badge tone="amber">{route.status}</Badge><p className="note">Demande = demande annuelle simulée / 365; capacités, vitesse et durée sont hypothétiques. Vérifier les routes, l'état saisonnier, le personnel, le consentement et les horaires avant toute opération.</p></>}
      </Card>
      <Card title="Ce que le prototype ne sait pas" subtitle="Informations à collecter ou valider avec les équipes locales."><ul><li>GPS exacts, routes praticables et temps aller-retour.</li><li>Ressources humaines, véhicule, équipement, carburant et horaires réels.</li><li>Protocole de collecte et définition d'un indicateur de besoin non clinique.</li><li>Autorisation, protection des données et consentement des populations.</li></ul></Card>
    </div>
  </div>
}
