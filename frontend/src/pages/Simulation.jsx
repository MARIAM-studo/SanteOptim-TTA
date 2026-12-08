import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { useApi } from '../useApi'
import { COLORS, fmt, pct, TYPE_LABEL } from '../format'
import { Badge, Card, ErrorBox, Kpi, Loading } from '../components/ui'
import SchematicPlan from '../components/SchematicPlan'

const SITE_TYPE = { mise_a_niveau_csr2: 'Amélioration d\'une structure existante (CSR-1 → CSR-2, hypothèse)', csr2: 'Existant CSR-2', centre_urbain: 'Existant urbain', hopital_provincial: 'Hôpital provincial' }
const DEFAULT = { budget_mmad: 40, max_sites: 4, seuil_minutes: 20, inclure_existants: true, ponderation: 'demande', capacitaire: false }

export default function Simulation() {
  const scen = useApi(() => api.scenarios())
  const zones = useApi(() => api.zones())
  const sites = useApi(() => api.sites())
  const [scenarioId, setScenarioId] = useState('S2')
  const [params, setParams] = useState(DEFAULT)
  const [result, setResult] = useState(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState(null)
  const [history, setHistory] = useState([])

  // Quand on choisit un scénario, on recopie ses paramètres dans le formulaire.
  useEffect(() => {
    const s = scen.data?.scenarios.find((x) => x.scenario_id === scenarioId)
    if (s) setParams((p) => ({ ...p, budget_mmad: s.budget_mmad, max_sites: s.max_sites, seuil_minutes: s.seuil_minutes, inclure_existants: s.inclure_existants }))
  }, [scenarioId, scen.data])

  const run = async (p = params) => {
    setRunning(true); setError(null)
    try {
      const body = { ...p, budget_mmad: Number(p.budget_mmad), max_sites: Number(p.max_sites), seuil_minutes: Number(p.seuil_minutes) }
      const r = await api.optimize(body)
      setResult(r)
      setHistory((h) => [{
        n: h.length + 1, label: scenarioId === 'perso' ? 'Personnalisé' : scenarioId, ...r.parametres, modele: r.modele,
        cout: r.cout_total_mmad, taux: r.indicateurs.taux_couverture_demande, zones: r.indicateurs.zones_couvertes,
        hv: `${r.indicateurs.zones_forte_vulnerabilite_couvertes}/${r.indicateurs.zones_forte_vulnerabilite}`,
        sites: r.sites_selectionnes.map((s) => s.site_id).join(', ') || '—',
      }, ...h].slice(0, 8))
    } catch (e) { setError(e.message) } finally { setRunning(false) }
  }

  // Première simulation automatique (scénario S2) dès que les scénarios sont chargés.
  useEffect(() => {
    const s = scen.data?.scenarios.find((x) => x.scenario_id === 'S2')
    if (s && !result) run({ ...DEFAULT, budget_mmad: s.budget_mmad, max_sites: s.max_sites, seuil_minutes: s.seuil_minutes })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scen.data])

  const set = (k) => (e) => { setScenarioId('perso'); setParams({ ...params, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }) }

  if (scen.loading || zones.loading || sites.loading) return <Loading />
  if (scen.error) return <ErrorBox error={scen.error} onRetry={scen.reload} />
  if (zones.error) return <ErrorBox error={zones.error} onRetry={zones.reload} />

  const ind = result?.indicateurs
  const base = result?.situation_sans_nouveaux_sites
  const covChart = result ? [
    { name: 'Sans nouveau site', taux: base.taux_couverture_demande * 100 },
    { name: 'Avec sites optimisés', taux: ind.taux_couverture_demande * 100 },
  ] : []
  return (
    <div className="page">
      <div className="sim-layout">
        <Card title="Paramètres de la simulation" className="form-card">
          <label>Scénario de départ
            <select value={scenarioId} onChange={(e) => setScenarioId(e.target.value)}>
              {scen.data.scenarios.map((s) => <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_id} · {s.nom}</option>)}
              <option value="perso">Personnalisé</option>
            </select>
          </label>
          <label>Budget (MMAD fictifs) : <strong>{params.budget_mmad}</strong>
            <input type="range" min="0" max="120" step="1" value={params.budget_mmad} onChange={set('budget_mmad')} />
          </label>
          <label>Nombre maximal de nouveaux sites (K) : <strong>{params.max_sites}</strong>
            <input type="range" min="0" max="17" step="1" value={params.max_sites} onChange={set('max_sites')} />
          </label>
          <label>Seuil d'accessibilité (temps estimé) : <strong>{params.seuil_minutes} min</strong>
            <input type="range" min="5" max="60" step="5" value={params.seuil_minutes} onChange={set('seuil_minutes')} />
          </label>
          <label>Pondération de l'objectif
            <select value={params.ponderation} onChange={set('ponderation')}>
              <option value="demande">Demande simulée (MCLP classique)</option>
              <option value="demande_x_vulnerabilite">Demande × (1 + vulnérabilité)</option>
            </select>
          </label>
          <label className="check"><input type="checkbox" checked={params.inclure_existants} onChange={set('inclure_existants')} /> Inclure les structures existantes</label>
          <label className="check"><input type="checkbox" checked={params.capacitaire} onChange={set('capacitaire')} /> Extension capacitaire (respect des capacités)</label>
          <button className="btn" onClick={() => run()} disabled={running}>{running ? 'Calcul en cours…' : '▶ Lancer la simulation'}</button>
          {error && <ErrorBox error={error} />}
          <p className="note">Chaque clic exécute réellement le modèle MCLP (PuLP/CBC) côté serveur.</p>
        </Card>

        <div className="sim-results">
          {!result && running && <Loading text="Optimisation en cours…" />}
          {result && (
            <>
              <div className="kpis">
                <Kpi label="Couverture de la demande" value={pct(ind.taux_couverture_demande)} sub={`+${fmt((ind.taux_couverture_demande - base.taux_couverture_demande) * 100, 1)} pts vs sans nouveau site`} tone="teal" />
                <Kpi label="Sites sélectionnés" value={result.nb_sites_selectionnes} sub={`sur ${result.parametres.max_sites} autorisés`} />
                <Kpi label="Coût total (fictif)" value={`${fmt(result.cout_total_mmad, 1)} MMAD`} sub={`reste ${fmt(result.budget_restant_mmad, 1)} MMAD`} tone="amber" />
                <Kpi label="Zones couvertes" value={`${ind.zones_couvertes} / ${ind.zones_couvertes + ind.zones_non_couvertes}`} sub={`demande non couverte : ${fmt(ind.demande_non_couverte)}`} />
                <Kpi label="Zones très vulnérables couvertes" value={`${ind.zones_forte_vulnerabilite_couvertes} / ${ind.zones_forte_vulnerabilite}`} sub={`${pct(ind.taux_couverture_forte_vulnerabilite)} de leur demande`} tone="red" />
                {ind.taux_demande_servie_capacitaire !== undefined &&
                  <Kpi label="Demande réellement servie" value={pct(ind.taux_demande_servie_capacitaire)} sub="avec capacités" tone="teal" />}
              </div>
              <p className="note">{result.modele} · statut du solveur : <strong>{result.statut_solveur}</strong> · {fmt(result.temps_resolution_s * 1000, 0)} ms · {result.avertissement}</p>
            </>
          )}
        </div>
      </div>

      {result && (
        <>
          <div className="grid-2">
            <Card title="Sites sélectionnés par le modèle">
              {result.sites_selectionnes.length === 0 ? <p>Aucun nouveau site sélectionné (budget, K ou seuil trop contraignants, ou aucun gain possible).</p> : (
                <div className="table-wrap"><table>
                  <thead><tr><th>Site</th><th>Type</th><th>Coût</th><th>Capacité /an</th><th>Zones à portée</th></tr></thead>
                  <tbody>{result.sites_selectionnes.map((s) => (
                    <tr key={s.site_id}><td><strong>{s.site_id}</strong> <span className="muted">{s.site_name}</span></td><td>{SITE_TYPE[s.type_site] || s.type_site}</td>
                      <td className="num">{fmt(s.cout_installation_mmad, 1)}</td><td className="num">{fmt(s.capacite_annuelle)}</td><td>{s.zones_a_portee.join(', ') || '—'}</td></tr>))}
                  </tbody></table></div>)}
            </Card>
            <Card title="Gain de couverture" subtitle="Part de la demande simulée à moins du seuil">
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={covChart} layout="vertical" margin={{ left: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} unit=" %" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="name" width={130} tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(v) => `${fmt(v, 1)} %`} />
                  <Bar dataKey="taux" name="Couverture"><Cell fill={COLORS.grey} /><Cell fill={COLORS.teal} /></Bar>
                </BarChart>
              </ResponsiveContainer>
            </Card>
          </div>

          {result.controle_capacites.length > 0 && (
            <Card title="Contrôle des capacités" subtitle={result.modele.includes('capacitaire')
              ? 'Charges issues du modèle capacitaire (capacités respectées)'
              : 'Contrôle a posteriori : le MCLP de base ne tient PAS compte des capacités. Chaque zone couverte est affectée au site ouvert le plus proche.'}>
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={result.controle_capacites.map((c) => ({ ...c, util: c.taux_utilisation * 100 }))}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="site_id" /><YAxis unit=" %" tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => `${fmt(v, 0)} %`} />
                  <ReferenceLine y={100} stroke={COLORS.red} strokeDasharray="4 4" label={{ value: 'capacité', fontSize: 11, fill: COLORS.red }} />
                  <Bar dataKey="util" name="Taux d'utilisation">
                    {result.controle_capacites.map((c) => <Cell key={c.site_id} fill={c.surcharge ? COLORS.red : COLORS.mid} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Card>
          )}

          <div className="grid-2">
            <Card title="Zones couvertes et non couvertes">
              <div className="table-wrap tall"><table>
                <thead><tr><th>Zone</th><th>Type</th><th>Demande</th><th>IVS</th><th>Temps estimé au site ouvert le + proche</th><th>Statut</th></tr></thead>
                <tbody>{[...result.zones].sort((a, b) => a.couverte - b.couverte || b.ivs_demo - a.ivs_demo).map((z) => (
                  <tr key={z.zone_id}><td>{z.zone_id} <span className="muted">{z.zone_name}</span></td><td>{TYPE_LABEL[z.zone_type]}</td><td className="num">{fmt(z.demande_simulee)}</td>
                    <td className="num">{fmt(z.ivs_demo, 2)}</td><td className="num">{fmt(z.temps_site_ouvert_le_plus_proche_min, 0)} min</td>
                    <td>{z.couverte ? <Badge tone="teal">Couverte</Badge> : <Badge tone="red">Non couverte</Badge>}
                      {z.part_demande_servie !== undefined && z.part_demande_servie < 0.999 && z.part_demande_servie > 0 &&
                        <span className="muted"> ({fmt(z.part_demande_servie * 100, 0)} % servie)</span>}</td></tr>))}
                </tbody></table></div>
            </Card>
            <Card title="Carte de la solution" subtitle="Chefs-lieux de commune (coordonnées Wikidata), projetés en km">
              <SchematicPlan zones={zones.data.zones} sites={sites.data.sites} result={result} height={330} />
            </Card>
          </div>

          <Card title="Comparer mes simulations" subtitle="Historique des dernières simulations lancées dans cette session">
            <div className="table-wrap"><table>
              <thead><tr><th>#</th><th>Base</th><th>Budget</th><th>K</th><th>Seuil</th><th>Pondération</th><th>Modèle</th><th>Sites</th><th>Coût</th><th>Couverture</th><th>Zones</th><th>Très vuln.</th></tr></thead>
              <tbody>{history.map((h) => (
                <tr key={h.n}><td>{h.n}</td><td>{h.label}</td><td className="num">{h.budget_mmad}</td><td className="num">{h.max_sites}</td><td className="num">{h.seuil_minutes}</td>
                  <td>{h.ponderation === 'demande' ? 'demande' : 'dem. × vuln.'}</td><td>{h.modele.includes('capacitaire') ? 'capacitaire' : 'base'}</td><td>{h.sites}</td>
                  <td className="num">{fmt(h.cout, 1)}</td><td className="num"><strong>{pct(h.taux)}</strong></td><td className="num">{h.zones}</td><td className="num">{h.hv}</td></tr>))}
              </tbody></table></div>
          </Card>
        </>
      )}
    </div>
  )
}
