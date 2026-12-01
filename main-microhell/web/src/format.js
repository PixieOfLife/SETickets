const dateTime = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export function formatDateTime(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : dateTime.format(date)
}

export function formatRand(cents) {
  return `R${(cents / 100).toFixed(2)}`
}

export function shortId(id) {
  return String(id ?? '').slice(-6)
}
