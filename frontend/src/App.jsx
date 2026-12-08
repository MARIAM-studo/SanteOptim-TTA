import { lazy, Suspense, useState } from 'react'
import { Loading } from './components/ui'

const Dashboard = lazy(() => import('./pages/Dashboard.jsx'))
const Diagnostic = lazy(() => import('./pages/Diagnostic.jsx'))
const Simulation = lazy(() => import('./pages/Simulation.jsx'))
const Comparison = lazy(() => import('./pages/Comparison.jsx'))
const MapPage = lazy(() => import('./pages/MapPage.jsx'))
const EclaireurPage = lazy(() => import('./pages/EclaireurPage.jsx'))
const ExploratoryMlPage = lazy(() => import('./pages/ExploratoryMlPage.jsx'))
const HealthTwinPage = lazy(() => import('./pages/HealthTwinPage.jsx'))
const AdvancedOptimizationPage = lazy(() => import('./pages/AdvancedOptimizationPage.jsx'))
const V3FinalPage = lazy(() => import('./pages/V3FinalPage.jsx'))

const PAGES = [
  { id: 'network', label: 'Réseau & scénarios', icon: '🧪', comp: V3FinalPage },
  { id: 'dashboard', label: 'Tableau de bord', icon: '▦', comp: Dashboard },
  { id: 'diagnostic', label: 'Diagnostic territorial', icon: '◉', comp: Diagnostic },
  { id: 'map', label: 'Carte géographique', icon: '⌖', comp: MapPage },
  { id: 'eclaireur', label: 'ÉCLAIREUR mobile', icon: '✚', comp: EclaireurPage },
  { id: 'ml', label: 'Analyses exploratoires', icon: '∿', comp: ExploratoryMlPage },
  { id: 'healthtwin', label: 'SantéTwin 2030', icon: '↗', comp: HealthTwinPage },
  { id: 'advanced', label: 'Optimisation avancée', icon: '⌘', comp: AdvancedOptimizationPage },
  { id: 'simulation', label: 'Simulation MCLP', icon: '⚙', comp: Simulation },
  { id: 'comparison', label: 'Comparaison & recommandations', icon: '⇄', comp: Comparison },
]

export default function App() {
  const [page, setPage] = useState('dashboard')
  const [menuOpen, setMenuOpen] = useState(false)
  const selected = PAGES.find((p) => p.id === page)
  const Current = selected.comp
  return (
    <div className="layout">
      <aside className={`sidebar ${menuOpen ? 'open' : ''}`}>
        <div className="brand"><div className="logo">✚</div><div><div className="brand-name">SantéOptim-TTA</div><div className="brand-sub">Aide à la décision · accès aux soins</div></div></div>
        <nav>{PAGES.map((p) => <button key={p.id} className={`nav-item ${page === p.id ? 'active' : ''}`} onClick={() => { setPage(p.id); setMenuOpen(false) }}><span className="nav-icon">{p.icon}</span>{p.label}</button>)}</nav>
        <div className="sidebar-foot">Provinces de Chefchaouen & Ouezzane<br /><span>Prototype de démonstration — non déployé</span></div>
      </aside>
      <main className="main">
        <header className="topbar"><button className="burger" onClick={() => setMenuOpen(!menuOpen)} aria-label="Menu">☰</button><h1>{selected.label}</h1></header>
        <div className="banner"><strong>Prototype de démonstration.</strong> Les communes, populations 2024, coordonnées des chefs-lieux, pauvreté HCP et établissements MSPS sont issus des sources documentées. Temps, demande, capacités, coûts, sites candidats, tournée mobile et projections sont des hypothèses/simulations explicitement signalées; ils ne constituent pas des observations terrain.</div>
        <Suspense fallback={<Loading text="Chargement du module…" />}><Current /></Suspense>
      </main>
    </div>
  )
}
