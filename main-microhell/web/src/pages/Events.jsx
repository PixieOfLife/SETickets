import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, CalendarX, ChevronRight, Plus, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBanner, Notice } from '../components/Banner'
import { DataTable } from '../components/DataTable'
import { EmptyState } from '../components/EmptyState'
import { Field } from '../components/Field'
import { Icon, Spinner } from '../components/Icon'
import { LoadingLabel, Skeleton } from '../components/Skeleton'
import { formatDateTime, formatRand } from '../format'

const EVENT_COLUMNS = [
  {
    key: 'name',
    header: 'event',
    primary: true,
    render: (ev) => <Link to={`/events/${ev.id}`}>{ev.name}</Link>,
  },
  { key: 'venue', header: 'venue' },
  { key: 'starts_at', header: 'starts', mono: true, render: (ev) => formatDateTime(ev.starts_at) },
  {
    key: 'sold',
    header: 'sold',
    numeric: true,
    render: (ev) => `${ev.sold_count ?? 0} / ${ev.capacity}`,
  },
  {
    key: 'open',
    header: '',
    label: 'open',
    shrink: true,
    hideOnMobile: true,
    render: () => <Icon as={ChevronRight} />,
  },
]

export function EventList() {
  const nav = useNavigate()
  const { user } = useAuth()
  const [events, setEvents] = useState(null) // null while loading
  const [error, setError] = useState(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let current = true
    api('/events')
      .then((list) => current && setEvents(list))
      .catch((e) => current && setError(e))
    return () => {
      current = false
    }
  }, [attempt])

  function reload() {
    setEvents(null)
    setError(null)
    setAttempt((n) => n + 1)
  }

  const isOrganiser = user?.role === 'organiser'

  return (
    <div className="stack">
      <header className="page-head">
        <h1>events</h1>
        <p className="lede">pick a night. payfast deals with the akward money bit.</p>
      </header>

      <ErrorBanner error={error} title="couldnt load events" onRetry={reload} />

      {!error && events?.length === 0 && (
        <EmptyState
          icon={CalendarX}
          title="no events yet"
          action={
            isOrganiser ? (
              <Link className="btn" to="/dashboard">
                <Icon as={Plus} />
                make an event
              </Link>
            ) : (
              <button type="button" className="btn secondary" onClick={reload}>
                <Icon as={RefreshCw} />
                check agian
              </button>
            )
          }
        >
          {isOrganiser
            ? 'nobody has made anyting. thats on you actualy.'
            : 'nobody has made anyting yet. check back later, or dont.'}
        </EmptyState>
      )}

      {!error && events?.length !== 0 && (
        <DataTable
          columns={EVENT_COLUMNS}
          rows={events ?? []}
          loading={events === null}
          loadingLabel="wating on pyhton to wake up…"
          onRowClick={(ev) => nav(`/events/${ev.id}`)}
        />
      )}
    </div>
  )
}

function BackToEvents() {
  return (
    <Link className="back-link" to="/">
      <Icon as={ArrowLeft} />
      all events
    </Link>
  )
}

export function EventDetail() {
  const { eventId } = useParams()
  const nav = useNavigate()
  const { user, token } = useAuth()
  const [event, setEvent] = useState(null)
  const [typeId, setTypeId] = useState('')
  const [qty, setQty] = useState(1)
  const [loadError, setLoadError] = useState(null)
  const [buyError, setBuyError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  useEffect(() => {
    api(`/events/${eventId}`)
      .then((ev) => {
        setEvent(ev)
        if (ev.ticket_types?.[0]) setTypeId(ev.ticket_types[0].id)
      })
      .catch((e) => setLoadError(e))
  }, [eventId])

  async function buy() {
    if (!token) {
      nav('/login')
      return
    }
    setBusy(true)
    setBuyError(null)
    setMsg('')
    try {
      const data = await api('/checkout', {
        method: 'POST',
        body: { event_id: eventId, ticket_type_id: typeId, quantity: qty },
      })
      if (data.free || !data.payfast) {
        setMsg('free tickets sorted. theyre in my tickets.')
        setBusy(false)
        nav('/tickets')
        return
      }
      const { process_url, fields } = data.payfast
      // auto-post into PayFast — classic merchant redirect ritual
      const form = document.createElement('form')
      form.method = 'POST'
      form.action = process_url
      Object.entries(fields).forEach(([k, v]) => {
        const input = document.createElement('input')
        input.type = 'hidden'
        input.name = k
        input.value = v
        form.appendChild(input)
      })
      // stash m_payment_id so sandbox-complete can finish without real ITN
      sessionStorage.setItem('pending_m_payment_id', data.m_payment_id)
      document.body.appendChild(form)
      form.submit()
    } catch (ex) {
      setBuyError(ex)
      setBusy(false)
    }
  }

  if (!event && !loadError) {
    return (
      <div className="stack narrow" aria-busy="true">
        <Skeleton width={96} />
        <Skeleton width={240} height={32} />
        <div className="stack tight">
          <Skeleton />
          <Skeleton />
          <Skeleton width="64%" />
        </div>
        <Skeleton height={240} />
        <LoadingLabel>wating on pyhton to wake up…</LoadingLabel>
      </div>
    )
  }

  if (!event) {
    return (
      <div className="stack narrow">
        <BackToEvents />
        <ErrorBanner error={loadError} title="couldnt load this event" />
      </div>
    )
  }

  const started = new Date(event.starts_at).getTime() <= Date.now()
  const selected = (event.ticket_types || []).find((t) => t.id === typeId)
  const totalCents = selected && qty >= 1 ? selected.price_cents * qty : null

  let buyLabel = 'pay with payfast'
  if (started) buyLabel = 'sales closed'
  else if (busy) buyLabel = 'sending you to payfast…'
  else if (!user) buyLabel = 'log in to buy'
  else if (totalCents === 0) buyLabel = 'get free tickets'
  else if (totalCents) buyLabel = `pay ${formatRand(totalCents)} with payfast`

  let buyClass = 'btn cta'
  if (started) buyClass = 'btn secondary'
  else if (!user) buyClass = 'btn'

  return (
    <div className="stack narrow">
      <BackToEvents />
      <header className="page-head">
        <h1>{event.name}</h1>
      </header>

      <dl className="facts">
        <div>
          <dt>venue</dt>
          <dd>{event.venue}</dd>
        </div>
        <div>
          <dt>starts</dt>
          <dd className="mono">{formatDateTime(event.starts_at)}</dd>
        </div>
        <div>
          <dt>capacity</dt>
          <dd className="mono">{event.capacity}</dd>
        </div>
        <div>
          <dt>sold</dt>
          <dd className="mono">{event.sold_count}</dd>
        </div>
      </dl>

      {started && <p>sales are closed. this one alredy started, you missed it.</p>}

      <ErrorBanner error={buyError} title="checkout didnt go thru" />
      <Notice>{msg}</Notice>

      <form
        className="form section"
        onSubmit={(e) => {
          e.preventDefault()
          buy()
        }}
      >
        <Field label="ticket type">
          <select
            className="input"
            value={typeId}
            onChange={(e) => setTypeId(e.target.value)}
            disabled={started}
          >
            {(event.ticket_types || []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} — {formatRand(t.price_cents)}
              </option>
            ))}
          </select>
        </Field>
        <Field label="quantity">
          <input
            className="input mono"
            type="number"
            min={1}
            max={10}
            value={qty}
            onChange={(e) => setQty(Number(e.target.value))}
            disabled={started}
          />
        </Field>
        {totalCents !== null && (
          <div className="total">
            <span>total</span>
            <span className="mono">{formatRand(totalCents)}</span>
          </div>
        )}
        <button className={buyClass} disabled={busy || started}>
          {busy && <Spinner />}
          {buyLabel}
        </button>
        {user && !started && (
          <p className="field-hint">payfast opens next. dont close the tab or it gets weird.</p>
        )}
      </form>
    </div>
  )
}

const PAYMENT_COPY = {
  checking: 'cheking with payfast…',
  issued: 'tickets issued. taking you to them now…',
  returned: 'payfast sent you back. your tickets shuold show up in a sec.',
  failed: 'if payfast alredy told us, your tickets might still be there. go look.',
}

export function PaymentReturn() {
  const [state, setState] = useState('checking')
  const [error, setError] = useState(null)
  const nav = useNavigate()

  useEffect(() => {
    const m = sessionStorage.getItem('pending_m_payment_id')
    if (!m) {
      setState('returned')
      return
    }
    // sandbox escape hatch: complete without waiting for ITN tunnel
    api(`/payfast/sandbox-complete?m_payment_id=${encodeURIComponent(m)}`, { method: 'POST' })
      .then(() => {
        sessionStorage.removeItem('pending_m_payment_id')
        setState('issued')
        setTimeout(() => nav('/tickets'), 800)
      })
      .catch((e) => {
        setError(e)
        setState('failed')
      })
  }, [nav])

  return (
    <div className="stack narrow">
      <header className="page-head">
        <h1>payment</h1>
        <p className="lede with-icon" role="status">
          {state === 'checking' && <Spinner />}
          {PAYMENT_COPY[state]}
        </p>
      </header>
      <ErrorBanner error={error} title="couldnt confirm the payment" />
      <div className="actions">
        <Link className="btn secondary" to="/tickets">
          my tickets
        </Link>
      </div>
    </div>
  )
}

export function PaymentCancel() {
  return (
    <div className="stack narrow">
      <header className="page-head">
        <h1>payment cancelled</h1>
        <p className="lede">
          no charge. your seats might stay held for a litle while, so try agian if you still want in.
        </p>
      </header>
      <div className="actions">
        <Link className="btn secondary" to="/">
          <Icon as={ArrowLeft} />
          back to events
        </Link>
      </div>
    </div>
  )
}
