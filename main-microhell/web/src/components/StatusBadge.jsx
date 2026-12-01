// Ticket statuses come straight from the backend, so the labels stay spelled right.
const TICKET_STATUS = {
  valid: { tone: 'active', label: 'valid' },
  checked_in: { tone: 'info', label: 'checked in' },
  cancelled: { tone: 'danger', label: 'cancelled' },
  pending_payment: { tone: 'neutral', label: 'pending payment' },
}

/** tone: neutral | active (orange dot) | info (blue dot) | danger (red dot) */
export function StatusBadge({ tone = 'neutral', children }) {
  return <span className={`badge ${tone}`}>{children}</span>
}

export function TicketStatusBadge({ status }) {
  const known = TICKET_STATUS[status]
  return (
    <StatusBadge tone={known?.tone}>
      {known?.label ?? String(status ?? 'unknown').replaceAll('_', ' ')}
    </StatusBadge>
  )
}
