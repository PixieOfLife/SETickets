import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { CalendarPlus, Plus, ScanLine } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBanner, Notice } from '../components/Banner'
import { DataTable } from '../components/DataTable'
import { EmptyState } from '../components/EmptyState'
import { Field } from '../components/Field'
import { Icon, Spinner } from '../components/Icon'
import { OrganiserOnly } from '../components/OrganiserOnly'
import { Skeleton } from '../components/Skeleton'
import { formatDateTime } from '../format'

export function Dashboard() {
  const { user } = useAuth()
  const [events, setEvents] = useState(null) // null while loading
  const [stats, setStats] = useState({}) // eventId -> stats, or null when that fetch failed
  const [loadError, setLoadError] = useState(null)
  const [createError, setCreateError] = useState(null)
  const [msg, setMsg] = useState('')
  const [form, setForm] = useState({
    name: '',
    venue: '',
    starts_at: '',
    capacity: 100,
    type_name: 'General',
    price_rands: 50,
  })
  const [busy, setBusy] = useState(false)
  const nameInput = useRef(null)

  async function load() {
    try {
      const list = await api('/organiser/events')
      setEvents(list)
      setLoadError(null)
      const entries = await Promise.all(
        list.map(async (ev) => {
          try {
            const s = await api(`/events/${ev.id}/stats`)
            return [ev.id, s]
          } catch {
            return [ev.id, null]
          }
        }),
      )
      setStats(Object.fromEntries(entries))
    } catch (e) {
      setLoadError(e)
    }
  }

  useEffect(() => {
    if (user?.role === 'organiser') load()
  }, [user])

  async function createEvent(e) {
    e.preventDefault()
    setBusy(true)
    setCreateError(null)
    setMsg('')
    try {
      await api('/events', {
        method: 'POST',
        body: {
          name: form.name,
          venue: form.venue,
          starts_at: new Date(form.starts_at).toISOString(),
          capacity: Number(form.capacity),
          ticket_types: [
            {
              name: form.type_name,
              price_cents: Math.round(Number(form.price_rands) * 100),
            },
          ],
        },
      })
      setForm((f) => ({ ...f, name: '', venue: '' }))
      setMsg('published. its real now.')
      await load()
    } catch (ex) {
      setCreateError(ex)
    } finally {
      setBusy(false)
    }
  }

  if (!user || user.role !== 'organiser') {
    return <OrganiserOnly user={user} />
  }

  function focusForm() {
    nameInput.current?.focus()
  }

  function retryLoad() {
    setLoadError(null)
    load()
  }

  function stat(ev, pick) {
    const s = stats[ev.id]
    if (s === undefined) return <Skeleton width={32} />
    if (s === null) return '—'
    return pick(s)
  }

  const columns = [
    {
      key: 'name',
      header: 'event',
      primary: true,
      render: (ev) => (
        <>
          <Link to={`/events/${ev.id}`}>{ev.name}</Link>
          <span className="cell-sub">{ev.venue}</span>
        </>
      ),
    },
    { key: 'starts_at', header: 'starts', mono: true, render: (ev) => formatDateTime(ev.starts_at) },
    {
      key: 'sold',
      header: 'sold',
      numeric: true,
      render: (ev) => stat(ev, (s) => s.sold_count ?? s.sold),
    },
    {
      key: 'checked_in',
      header: 'checked in',
      numeric: true,
      render: (ev) => stat(ev, (s) => s.checked_in),
    },
    {
      key: 'remaining',
      header: 'left',
      numeric: true,
      render: (ev) => stat(ev, (s) => s.remaining),
    },
    {
      key: 'door',
      header: '',
      label: 'door check-in',
      shrink: true,
      render: (ev) => (
        <Link className="btn secondary sm" to={`/checkin/${ev.id}`}>
          <Icon as={ScanLine} />
          door check-in
        </Link>
      ),
    },
  ]

  return (
    <div className="stack">
      <header className="page-head spread">
        <div className="page-head">
          <h1>dashboard</h1>
          <p className="lede">make events, watch the numbrs, open the door.</p>
        </div>
        <button type="button" className="btn" onClick={focusForm}>
          <Icon as={Plus} />
          new event
        </button>
      </header>

      <ErrorBanner error={loadError} title="couldnt load your events" onRetry={retryLoad} />

      {!loadError && events?.length === 0 && (
        <EmptyState
          icon={CalendarPlus}
          title="no events yet"
          action={
            <button type="button" className="btn" onClick={focusForm}>
              make your first event
            </button>
          }
        >
          you havent made anyting. the form is right there, waiting.
        </EmptyState>
      )}

      {!loadError && events?.length !== 0 && (
        <DataTable
          columns={columns}
          rows={events ?? []}
          loading={events === null}
          loadingLabel="counting your events…"
        />
      )}

      <ErrorBanner error={createError} title="couldnt publish taht" />
      <Notice>{msg}</Notice>

      <form className="form section" onSubmit={createEvent}>
        <h2>new event</h2>
        <div className="field-row three">
          <Field label="name">
            <input
              ref={nameInput}
              className="input"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </Field>
          <Field label="venue">
            <input
              className="input"
              required
              value={form.venue}
              onChange={(e) => setForm({ ...form, venue: e.target.value })}
            />
          </Field>
          <Field label="starts at">
            <input
              className="input"
              type="datetime-local"
              required
              value={form.starts_at}
              onChange={(e) => setForm({ ...form, starts_at: e.target.value })}
            />
          </Field>
          <Field label="capacity">
            <input
              className="input mono"
              type="number"
              min={1}
              value={form.capacity}
              onChange={(e) => setForm({ ...form, capacity: e.target.value })}
            />
          </Field>
          <Field label="ticket type">
            <input
              className="input"
              value={form.type_name}
              onChange={(e) => setForm({ ...form, type_name: e.target.value })}
            />
          </Field>
          <Field label="price (R)">
            <input
              className="input mono"
              type="number"
              min={0}
              step="0.01"
              value={form.price_rands}
              onChange={(e) => setForm({ ...form, price_rands: e.target.value })}
            />
          </Field>
        </div>
        <button className="btn cta" disabled={busy}>
          {busy && <Spinner />}
          {busy ? 'publishing…' : 'publish event'}
        </button>
      </form>
    </div>
  )
}
