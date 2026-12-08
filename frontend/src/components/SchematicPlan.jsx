import { CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { COLORS } from '../format'

// Carte simplifiée : chefs-lieux de commune positionnés par leurs coordonnées réelles (Wikidata),
// projetées en km (origine 5,5° O / 34,5° N). Les établissements sont placés au chef-lieu de leur commune (approximation).
export default function SchematicPlan({ zones, sites, result, height = 360 }) {
  const open = new Set(result ? [...result.sites_existants, ...result.sites_selectionnes.map((s) => s.site_id)] : [])
  const covered = new Set(result ? result.zones.filter((z) => z.couverte).map((z) => z.zone_id) : [])
  const zpts = zones.map((z) => ({ ...z, x: z.x_km, y: z.y_km, size: z.population }))
  const zc = result ? zpts.filter((z) => covered.has(z.zone_id)) : zpts
  const zu = result ? zpts.filter((z) => !covered.has(z.zone_id)) : []
  const spt = sites.map((s) => ({ ...s, x: s.x_km, y: s.y_km, size: 1 }))
  const existing = spt.filter((s) => s.statut === 'existant')
  const chosen = spt.filter((s) => s.statut === 'candidat' && open.has(s.site_id))
  const others = spt.filter((s) => s.statut === 'candidat' && !open.has(s.site_id))

  const tip = ({ payload }) => {
    if (!payload?.length) return null
    const p = payload[0].payload
    return (
      <div className="tooltip">
        <strong>{p.zone_id || p.site_id}</strong> {p.zone_name || p.site_name}
        {p.population && <div>Population 2024 : {p.population.toLocaleString('fr-FR')}</div>}
        {p.ivs_demo !== undefined && <div>Vulnérabilité (proxy HCP) : {p.ivs_demo}</div>}
        {p.cout_installation_mmad !== undefined && <div>Coût hypothétique : {p.cout_installation_mmad} MMAD</div>}
      </div>
    )
  }
  return (
    <div>
      <ResponsiveContainer width="100%" height={height}>
        <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" dataKey="x" domain={['dataMin - 5', 'dataMax + 5']} name="Est" unit=" km" tick={{ fontSize: 11 }} />
          <YAxis type="number" dataKey="y" domain={['dataMin - 5', 'dataMax + 5']} name="Nord" unit=" km" tick={{ fontSize: 11 }} />
          <ZAxis type="number" dataKey="size" range={[60, 420]} />
          <Tooltip content={tip} />
          <Legend />
          <Scatter name={result ? 'Zone couverte' : 'Zone'} data={zc} fill={result ? COLORS.teal : COLORS.light} fillOpacity={0.7} />
          {result && <Scatter name="Zone non couverte" data={zu} fill={COLORS.red} fillOpacity={0.7} />}
          <Scatter name="Structure existante" data={existing} fill={COLORS.navy} shape="square" />
          <Scatter name="Site sélectionné" data={chosen} fill={COLORS.amber} shape="star" />
          <Scatter name="Site candidat non retenu" data={others} fill={COLORS.grey} shape="triangle" />
        </ScatterChart>
      </ResponsiveContainer>
      <p className="note">Positions : chefs-lieux de commune (coordonnées Wikidata). Les établissements sont placés au chef-lieu de leur commune, pas à leur adresse exacte. Distances à vol d'oiseau x facteur de détour (hypothèse), pas un réseau routier.</p>
    </div>
  )
}
