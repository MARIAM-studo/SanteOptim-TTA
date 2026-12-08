// Client de l'API FastAPI.
export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`${API_URL}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new Error(`Impossible de joindre l'API (${API_URL}). Le backend est-il lancé ?`)
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => `${d.loc?.slice(-1)[0]} : ${d.msg}`).join(' ; ')
      : data.detail
    throw new Error(detail || `Erreur ${res.status}`)
  }
  return data
}

export const api = {
  health: () => request('/api/health'),
  zones: () => request('/api/zones'),
  sites: () => request('/api/sites'),
  dashboard: (seuil = 20) => request(`/api/dashboard?seuil_minutes=${seuil}`),
  scenarios: () => request('/api/scenarios'),
  optimize: (body) => request('/api/optimize', { method: 'POST', body: JSON.stringify(body) }),
  statistics: (seuil = 20) => request(`/api/statistics?seuil_minutes=${seuil}`),
  spatialAssociation: (permutations = 999) => request(`/api/statistics/spatial-association?permutations=${permutations}`),
  lorenz: (metric = 'temps_acces_estime') => request(`/api/statistics/lorenz?metric=${encodeURIComponent(metric)}`),
  weightedIndex: (body) => request('/api/indicators/weighted-index', { method: 'POST', body: JSON.stringify(body) }),
  compare: (body = {}) => request('/api/compare-scenarios', { method: 'POST', body: JSON.stringify(body) }),
  map: () => request('/api/map'),
  eclaireurExperiment: (body = {}) => request('/api/eclaireur/experiment', { method: 'POST', body: JSON.stringify(body) }),
  eclaireurCandidates: (limit = 20) => request(`/api/eclaireur/candidates?limit=${limit}`),
  eclaireurActiveLearning: (body) => request('/api/eclaireur/active-learning', { method: 'POST', body: JSON.stringify(body) }),
  eclaireurMobileRoute: (body) => request('/api/eclaireur/mobile-route', { method: 'POST', body: JSON.stringify(body) }),
  mobileBenchmark: () => request('/api/eclaireur/mobile-benchmark'),
  runMobileBenchmark: (body = {}) => request('/api/eclaireur/mobile-benchmark', { method: 'POST', body: JSON.stringify(body) }),
  mlEvaluation: () => request('/api/ml/evaluation'),
  mlAnomalies: () => request('/api/ml/anomalies'),
  mlValidationClusters: (k = 4) => request(`/api/ml/validation-clusters?k=${k}`),
  mlSurrogate: () => request('/api/ml/surrogate'),
  mlClusters: (k = 4) => request(`/api/ml/clusters?k=${k}`),
  mlShap: (zoneId) => request(`/api/ml/shap${zoneId ? `?zone_id=${encodeURIComponent(zoneId)}` : ''}`),
  healthTwin: () => request('/api/health-twin'),
  healthTwinEclaireur: (body = {}) => request('/api/health-twin/eclaireur', { method: 'POST', body: JSON.stringify(body) }),
  healthTwinAnnual: (body = {}) => request('/api/health-twin/annual-simulation', { method: 'POST', body: JSON.stringify(body) }),
  optimizeAdvanced: (model, body) => request('/api/optimization/' + model, { method: 'POST', body: JSON.stringify(body) }),
  optimizationFrontier: (body) => request('/api/optimization/robust-frontier', { method: 'POST', body: JSON.stringify(body) }),
  optimizationMultiobjective: (body) => request('/api/optimization/multiobjective', { method: 'POST', body: JSON.stringify(body) }),
  jointAllocation: (body) => request('/api/joint/allocation', { method: 'POST', body: JSON.stringify(body) }),
  v3Benchmark: (body = {}) => request('/api/v3/eclaireur/benchmark', { method:'POST', body:JSON.stringify(body) }),
  v4ScientificBenchmark: (body = {}) => request('/api/v3/eclaireur/v4/benchmark', { method:'POST', body:JSON.stringify(body) }),
  v3Douars: () => request('/api/v3/map/douars'),
  v3Roads: (limit = 5000) => request(`/api/v3/map/roads?limit=${limit}`),
  v3Isochrone: (siteId, threshold = 60) => request(`/api/v3/isochrone/${encodeURIComponent(siteId)}?threshold_min=${threshold}`),
  v3MobileRoute: (body) => request('/api/v3/mobile-route', { method:'POST', body:JSON.stringify(body) }),
  v3MobileVrp: (body) => request('/api/v3/mobile-vrp', { method:'POST', body:JSON.stringify(body) }),
  v3HealthTwin: (body = {}) => request('/api/v3/health-twin', { method:'POST', body:JSON.stringify(body) }),
}
