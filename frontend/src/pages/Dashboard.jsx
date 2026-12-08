import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { useApi } from '../useApi'
import { COLORS, fmt, pct, TYPE_LABEL } from '../format'
import { Card, DataTag, ErrorBox, Kpi, Loading } from '../components/ui'

export default function Dashboard() {
  const { data, loading, error, reload } = useApi(() => api.dashboard(20))
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const c = data.couverture_actuelle
  const byType = data.par_type_zone.map((t) => ({ ...t, type: TYPE_LABEL[t.zone_type] || t.zone_type }))
  const pie = [
    { name: 'Demande couverte', value: c.demande_couverte },
    { name: 'Demande non couverte', value: c.demande_non_couverte },
  ]
  const ctx = data.contexte_reel
  return (
    <div className="page">
      <div className="kpis">
        <Kpi label="Communes étudiées" value={data.nb_zones} sub={`${data.nb_sites_existants} communes avec structure de niveau 2 · ${data.nb_sites_candidats} candidates à une mise à niveau`} />
        <Kpi label="Population 2024" value={fmt(data.population_totale)} sub="habitants (RGPH 2024, réel)" />
        <Kpi label="Vulnérabilité moyenne" value={fmt(data.ivs_moyen, 2)} sub="proxy HCP 2024 (0 à 1)" tone="amber" />
        <Kpi label="Demande simulée" value={fmt(data.demande_totale)} sub="consultations / an" />
        <Kpi label="Couverture actuelle simulée" value={pct(c.taux_couverture_demande)} sub={`à ≤ ${data.seuil_minutes} min · ${c.zones_couvertes}/${data.nb_zones} zones`} tone="teal" />
        <Kpi label="Zones très vulnérables couvertes" value={`${c.zones_forte_vulnerabilite_couvertes} / ${c.zones_forte_vulnerabilite}`} sub="proxy ≥ 0,6" tone="red" />
      </div>

      <div className="grid-2">
        <Card title="Demande simulée par type de commune" subtitle="Consultations/an (hypothèse : 1,2 consultation/hab./an modulée par la vulnérabilité)">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={byType}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="type" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v) => fmt(v)} />
              <Bar dataKey="demande" name="Demande" fill={COLORS.mid} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Couverture actuelle de la demande" subtitle={`Structures existantes seules, seuil ${data.seuil_minutes} min`}>
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={pie} dataKey="value" nameKey="name" innerRadius={60} outerRadius={95} paddingAngle={2}>
                <Cell fill={COLORS.teal} /><Cell fill={COLORS.red} />
              </Pie>
              <Tooltip formatter={(v) => fmt(v)} /><Legend />
            </PieChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Vulnérabilité moyenne par type de commune" subtitle="Proxy construit sur les indicateurs HCP 2024 (pas l'IVS-TTA officiel)">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={byType}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="type" tick={{ fontSize: 12 }} />
              <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="ivs_moyen" name="Vulnérabilité moyenne" fill={COLORS.amber} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Contexte réel du territoire">
          {ctx?.available ? (
            <div className="context">
              <DataTag status={ctx.data_status} />
              <p className="big">{fmt(ctx.population_totale)} habitants</p>
              <p>Chefchaouen ({fmt(ctx.population_chefchaouen)}) et Ouezzane ({fmt(ctx.population_ouezzane)}), {ctx.nb_communes} communes (recensement {ctx.annee}).</p>
              <p className="note">Source : {ctx.source}</p>
              <p className="note">Autres sources réelles utilisées : HCP, cartographie de la pauvreté multidimensionnelle 2024 ; MSPS, liste des ESSP 2025 et des hôpitaux 2024 (data.gov.ma) ; Wikidata (coordonnées).</p>
            </div>
          ) : <p>Aucune donnée réelle disponible.</p>}
          <p className="note">Temps moyen vers la structure existante la plus proche : <strong>{fmt(data.temps_moyen_structure_existante_min, 1)} min</strong> (pondéré par la population : {fmt(data.temps_moyen_pondere_population_min, 1)} min), estimé (vol d'oiseau x détour, vitesse hypothétique).</p>
        </Card>
      </div>
    </div>
  )
}
