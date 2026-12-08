import { useEffect, useMemo, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import './MapView.css'

const center = [35.02, -5.14]
const validPoint = (row) => Number.isFinite(Number(row?.lat)) && Number.isFinite(Number(row?.lon))
  && Math.abs(Number(row.lat)) <= 90 && Math.abs(Number(row.lon)) <= 180

function FitPoints({ points }) {
  const map = useMap()
  useEffect(() => {
    if (!points.length) return
    const bounds = points.map((p) => [Number(p.lat), Number(p.lon)])
    map.fitBounds(bounds, { padding: [24, 24], maxZoom: 10 })
  }, [map, points])
  return null
}

function OfflinePlot({ points }) {
  const lats = points.map((p) => Number(p.lat)); const lons = points.map((p) => Number(p.lon))
  const minLat = Math.min(...lats); const maxLat = Math.max(...lats)
  const minLon = Math.min(...lons); const maxLon = Math.max(...lons)
  const x = (lon) => 36 + (Number(lon) - minLon) / Math.max(maxLon - minLon, 0.001) * 528
  const y = (lat) => 294 - (Number(lat) - minLat) / Math.max(maxLat - minLat, 0.001) * 258
  return (
    <svg className="sante-map-offline" viewBox="0 0 600 330" role="img" aria-label="Schéma géographique hors ligne des communes et établissements">
      <rect x="1" y="1" width="598" height="328" rx="12" />
      <text x="300" y="22" textAnchor="middle" className="offline-title">Vue géographique hors ligne · coordonnées de chefs-lieux</text>
      {points.map((p) => {
        const isSite = p.kind !== 'commune'; const candidate = p.kind === 'candidate'
        const color = isSite ? (candidate ? '#df8518' : '#15917e') : '#1875ad'
        return <g key={`${p.kind}-${p.id}`}>
          <circle cx={x(p.lon)} cy={y(p.lat)} r={candidate ? 6 : isSite ? 5 : 3.8} fill={color} stroke="white" strokeWidth="1.5" />
          <title>{`${p.name} — ${p.status}`}</title>
        </g>
      })}
      <text x="24" y="318" className="offline-note">Fond cartographique indisponible. Les points et leurs coordonnées restent visibles.</text>
    </svg>
  )
}

function pointRows(zones, sites) {
  const communes = (zones || []).filter(validPoint).map((z) => ({
    ...z, id: z.zone_id, name: z.zone_name, kind: 'commune', status: z.data_status || 'coordonnée chef-lieu Wikidata; indicateurs HCP',
  }))
  const facilities = (sites || []).filter(validPoint).map((s) => ({
    ...s, id: s.site_id, name: s.site_name, kind: s.statut === 'candidat' ? 'candidate' : 'facility',
    status: s.data_status || (s.statut === 'candidat' ? 'hypothèse de mise à niveau; position au chef-lieu' : 'établissement listé; position au chef-lieu estimée'),
  }))
  return [...communes, ...facilities]
}

export default function MapView({ zones = [], sites = [], height = 560 }) {
  const [tileErrors, setTileErrors] = useState(0)
  const [tileLoaded, setTileLoaded] = useState(false)
  const points = useMemo(() => pointRows(zones, sites), [zones, sites])
  const useOffline = tileErrors >= 2 && !tileLoaded

  if (!points.length) return <div className="sante-map-empty">Aucune coordonnée géographique valide à afficher. Les coordonnées manquantes restent inconnues.</div>
  return (
    <section className="sante-map" aria-label="Carte interactive des communes et structures sanitaires">
      <div className="sante-map-legend">
        <span><i className="map-dot commune" /> Commune · chef-lieu</span>
        <span><i className="map-dot facility" /> Structure existante · position approximative</span>
        <span><i className="map-dot candidate" /> Site candidat hypothétique</span>
      </div>
      {!useOffline ? (
        <MapContainer center={center} zoom={8} scrollWheelZoom style={{ height, width: '100%' }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            eventHandlers={{ tileload: () => setTileLoaded(true), tileerror: () => setTileErrors((n) => n + 1) }}
          />
          <FitPoints points={points} />
          {points.map((p) => {
            const kind = p.kind; const color = kind === 'commune' ? '#1875ad' : kind === 'facility' ? '#15917e' : '#df8518'
            return <CircleMarker
              key={`${kind}-${p.id}`} center={[Number(p.lat), Number(p.lon)]}
              radius={kind === 'commune' ? 5 : kind === 'candidate' ? 8 : 7}
              pathOptions={{ color, fillColor: color, fillOpacity: .82, weight: kind === 'candidate' ? 3 : 2, dashArray: kind === 'candidate' ? '3 3' : undefined }}
            >
              <Popup>
                <strong>{p.name || p.id}</strong><br />
                {kind === 'commune' ? 'Chef-lieu de commune' : kind === 'candidate' ? 'Mise à niveau candidate (hypothèse)' : 'Structure existante'}<br />
                <small>{p.status}</small><br />
                <small>{Number(p.lat).toFixed(5)}, {Number(p.lon).toFixed(5)}</small>
              </Popup>
            </CircleMarker>
          })}
        </MapContainer>
      ) : <OfflinePlot points={points} />}
      {useOffline && <p className="sante-map-offline-note">Les tuiles OSM sont inaccessibles; affichage local des points sans fond de carte.</p>}
      <p className="sante-map-caveat">Les coordonnées des communes représentent leur chef-lieu. Celles des établissements sont approximées au chef-lieu de leur commune; les candidats sont hypothétiques. Le fond OSM nécessite Internet et son attribution est conservée.</p>
    </section>
  )
}