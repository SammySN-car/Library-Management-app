const KEYS = ['token', 'role', 'id', 'file_name']

export function session() {
  return { token: localStorage.getItem('token'), role: localStorage.getItem('role'), id: localStorage.getItem('id') }
}
export function saveSession({ token, role, id }) {
  localStorage.setItem('token', token)
  localStorage.setItem('role', role)
  localStorage.setItem('id', id)
}
export function clearSession() {
  KEYS.forEach((k) => localStorage.removeItem(k))
}
export function homeFor(role) {
  return role === 'admin' ? '/admin' : '/dashboard'
}

export function niceDate(value) {
  if (!value) return '—'
  const d = new Date(`${value}T00:00:00`)
  return Number.isNaN(d.getTime()) ? value : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}
export function daysUntil(value) {
  const d = new Date(`${value}T00:00:00`)
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((d - today) / 86400000)
}
export const money = (v) => `$${Number(v || 0).toLocaleString()}`

// A stable colour and size for a book spine, from its genre and ISBN.
const SPINES = ['#1d5b45', '#7b2d26', '#2f4a73', '#8a6418', '#4a3b63', '#2e5e63', '#6b4a2e', '#3f5a2a']
const hash = (s) => [...String(s)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7)
export function spine(book) {
  const h = hash(book.isbn || book.id)
  return {
    color: SPINES[hash(book.genre || '') % SPINES.length],
    height: 150 + (h % 46),
    width: 34 + ((h >> 3) % 16),
  }
}
