import { useApi } from '../useApi'
import { api } from '../api'
import MapView from '../components/MapView'
import { Card, ErrorBox, Loading } from '../components/ui'

export default function MapPage() {
  const { data, loading, error, reload } = useApi(api.map)
  if (loading) return <Loading text="Chargement des coordonnées…" />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  return <div className="page"><Card title="Communes et structures" subtitle="Marqueurs au chef-lieu; distinguer les données géographiques réelles des hypothèses de sites.">
    <MapView zones={data.zones} sites={data.sites} />
    <p className="note">{data.coordinate_note} Aucun polygone ni temps de réseau routier n’est inféré par cette vue.</p>
  </Card></div>
}