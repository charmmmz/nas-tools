type Ref = { id: number; revision: number }
export function reviewRef({ id, revision }: Ref) {
  return id + '.' + revision
}
export function reviewSelection(raw: unknown) {
  if (typeof raw !== 'string') return []
  return [...new Set(raw.split(',').filter((s) => /^[1-9]\d{0,15}\.[1-9]\d{0,15}$/.test(s)))].slice(0, 80)
}
export function reviewQuery(query: Record<string, unknown>) {
  const filter = typeof query.filter === 'string' ? query.filter.slice(0, 120).trim() : ''
  const focus =
    typeof query.focus === 'string' && /^[1-9]\d{0,15}$/.test(query.focus) ? query.focus : undefined
  const checked = reviewSelection(query.checked).join(',')
  return { filter: filter || undefined, focus, checked: checked || undefined }
}
