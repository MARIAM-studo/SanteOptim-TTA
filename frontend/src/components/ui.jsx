export function Kpi({ label, value, sub, tone = 'blue' }) {
  return (
    <div className={`kpi kpi-${tone}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  )
}

export function Card({ title, subtitle, children, className = '' }) {
  return (
    <section className={`card ${className}`}>
      {title && <h3>{title}</h3>}
      {subtitle && <p className="card-sub">{subtitle}</p>}
      {children}
    </section>
  )
}

export function Loading({ text = 'Chargement…' }) {
  return <div className="state"><span className="spinner" /> {text}</div>
}

export function ErrorBox({ error, onRetry }) {
  return (
    <div className="state error">
      <strong>Erreur :</strong> {error}
      {onRetry && <button className="btn btn-ghost" onClick={onRetry}>Réessayer</button>}
    </div>
  )
}

export function Badge({ children, tone = 'grey' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

export function DataTag({ status }) {
  const map = {
    synthetique: ['Données synthétiques', 'amber'],
    reel_et_hypotheses: ['Réel + hypothèses', 'teal'],
    reel_source_secondaire: ['Donnée réelle (source secondaire)', 'teal'],
    simule: ['Résultat simulé', 'amber'],
  }
  const [label, tone] = map[status] || [status, 'grey']
  return <Badge tone={tone}>{label}</Badge>
}
