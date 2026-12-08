export const fmt = (n, d = 0) =>
  n === null || n === undefined ? '—' : Number(n).toLocaleString('fr-FR', { maximumFractionDigits: d, minimumFractionDigits: d })
export const pct = (x, d = 1) => (x === null || x === undefined ? '—' : `${fmt(x * 100, d)} %`)
export const COLORS = {
  navy: '#0b2545', blue: '#13315c', mid: '#1f6feb', light: '#4ea8de', pale: '#dbeafe',
  teal: '#2a9d8f', amber: '#e9a23b', red: '#d1495b', grey: '#8d99ae',
}
export const TYPE_LABEL = {
  urbain: 'Urbain', periurbain: 'Périurbain', rural: 'Rural (Ouezzane)', rural_montagne: 'Rural montagne (Chefchaouen)',
}
