import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Ban, ChevronRight, Download, Lock, RefreshCw, Ticket, TicketX } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBanner, Notice } from '../components/Banner'
import { DataTable } from '../components/DataTable'
import { EmptyState } from '../components/EmptyState'
import { Icon } from '../components/Icon'
import { LoadingLabel, Skeleton } from '../components/Skeleton'
import { TicketStatusBadge } from '../components/StatusBadge'
import { shortId } from '../format'

const TICKET_COLUMNS = [
  {
    key: 'ticket_type_name',
    header: 'ticket',
    primary: true,
    render: (t) => <Link to={`/tickets/${t.id}`}>{t.ticket_type_name}</Link>,
  },
  { key: 'status', header: 'status', render: (t) => <TicketStatusBadge status={t.status} /> },
  { key: 'event_id', header: 'event ID', mono: true, render: (t) => shortId(t.event_id) },
  { key: 'id', header: 'ticket ID', mono: true, render: (t) => shortId(t.id) },
  {
    key: 'open',
    header: '',
    label: 'open',
    shrink: true,
    hideOnMobile: true,
    render: () => <Icon as={ChevronRight} />,
  },
]

export function MyTickets() {
  const nav = useNavigate()
  const { token } = useAuth()
  const [tickets, setTickets] = useState(null) // null while loading
  const [error, setError] = useState(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!token) return
    let current = true
    api('/tickets/mine')
      .then((list) => current && setTickets(list))
      .catch((e) => current && setError(e))
    return () => {
      current = false
    }
  }, [token, attempt])

  function reload() {
    setTickets(null)
    setError(null)
    setAttempt((n) => n + 1)
  }

  if (!token) {
    return (
      <EmptyState
        icon={Lock}
        title="log in to see your tickets"
        action={
          <Link className="btn" to="/login">
            log in
          </Link>
        }
      >
        we dont know who you are yet.
      </EmptyState>
    )
  }

  return (
    <div className="stack">
      <header className="page-head">
        <h1>my tickets</h1>
        <p className="lede">
          the live QR rotates evry 60s. downloading saves a snapshot so the door still works offline.
        </p>
      </header>

      <ErrorBanner error={error} title="couldnt load your tickets" onRetry={reload} />

      {!error && tickets?.length === 0 && (
        <EmptyState
          icon={Ticket}
          title="no tickets yet"
          action={
            <Link className="btn" to="/">
              find an event
            </Link>
          }
        >
          wallet is empty. go buy sumthing.
        </EmptyState>
      )}

      {!error && tickets?.length !== 0 && (
        <DataTable
          columns={TICKET_COLUMNS}
          rows={tickets ?? []}
          loading={tickets === null}
          loadingLabel="diging out your tickets…"
          onRowClick={(t) => nav(`/tickets/${t.id}`)}
        />
      )}
    </div>
  )
}

export function TicketView() {
  const { ticketId } = useParams()
  const [live, setLive] = useState(null)
  const [secs, setSecs] = useState(60)
  const [failure, setFailure] = useState(null) // { error, title }
  const [qrUrl, setQrUrl] = useState('')
  const [msg, setMsg] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [cancelling, setCancelling] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const data = await api(`/tickets/${ticketId}/live`)
      setLive(data)
      const blobRes = await api(`/tickets/${ticketId}/qr.png`)
      const blob = await blobRes.blob()
      setQrUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev)
        return URL.createObjectURL(blob)
      })
      const period = data.period_seconds || 60
      const remain = period - (Math.floor(Date.now() / 1000) % period)
      setSecs(remain)
      setFailure(null)
    } catch (e) {
      setFailure({ error: e, title: 'couldnt load the ticket' })
    }
  }, [ticketId])

  useEffect(() => {
    refresh()
    const tick = setInterval(() => {
      setSecs((s) => {
        if (s <= 1) {
          refresh()
          return 60
        }
        return s - 1
      })
    }, 1000)
    return () => {
      clearInterval(tick)
      setQrUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev)
        return ''
      })
    }
  }, [refresh])

  async function download() {
    try {
      const res = await api(`/tickets/${ticketId}/qr.png?download=true`)
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `ticket-${ticketId}.png`
      a.click()
      URL.revokeObjectURL(url)
      setMsg('downloaded. we kept a snapshot on the servr so offline doors still work.')
    } catch (e) {
      setFailure({ error: e, title: 'the download didnt work' })
    }
  }

  async function cancel() {
    setCancelling(true)
    try {
      await api(`/tickets/${ticketId}/cancel`, { method: 'POST' })
      setMsg('ticket cancelled.')
      setLive((l) => (l ? { ...l, status: 'cancelled' } : l))
      setConfirming(false)
    } catch (e) {
      setFailure({ error: e, title: 'couldnt cancel the ticket' })
    } finally {
      setCancelling(false)
    }
  }

  // the backend only cancels valid tickets; if status is unknown, let it decide
  const cancellable = !live || live.status === 'valid'

  return (
    <div className="stack">
      <Link className="back-link" to="/tickets">
        <Icon as={ArrowLeft} />
        my tickets
      </Link>
      <header className="page-head">
        <div className="title-row">
          <h1>ticket</h1>
          {live && <TicketStatusBadge status={live.status} />}
        </div>
        <p className="lede">show this at the door. the code refreshs on the minit.</p>
      </header>

      <ErrorBanner error={failure?.error} title={failure?.title} />
      <Notice>{msg}</Notice>

      <div className="split ticket">
        <div className={`qr-frame${qrUrl ? '' : ' loading'}`}>
          {qrUrl && <img src={qrUrl} alt="ticket QR code" />}
          {!qrUrl && !failure && (
            <>
              <Skeleton height="100%" />
              <LoadingLabel>drawing the QR…</LoadingLabel>
            </>
          )}
          {!qrUrl && failure && <Icon as={TicketX} size={20} />}
        </div>

        <div className="stack">
          <dl className="facts">
            <div>
              <dt>refreshes in</dt>
              <dd>
                <span className="mono metric">{secs}s</span>
              </dd>
            </div>
            <div>
              <dt>code</dt>
              <dd className="mono">{live ? live.code : '—'}</dd>
            </div>
            <div>
              <dt>ticket ID</dt>
              <dd className="mono">{ticketId}</dd>
            </div>
          </dl>

          <div className="actions fill">
            <button type="button" className="btn" onClick={download}>
              <Icon as={Download} />
              download QR
            </button>
            <button type="button" className="btn secondary" onClick={refresh}>
              <Icon as={RefreshCw} />
              refresh now
            </button>
          </div>

          {confirming ? (
            <div className="confirm" role="group" aria-label="cancel ticket">
              <p>cancel this ticket? only allowed 48h+ before the event.</p>
              <div className="actions">
                <button type="button" className="btn danger" onClick={cancel} disabled={cancelling}>
                  yes, cancel ticket
                </button>
                <button type="button" className="btn secondary" onClick={() => setConfirming(false)}>
                  keep ticket
                </button>
              </div>
            </div>
          ) : (
            cancellable && (
              <div className="actions">
                <button type="button" className="btn danger" onClick={() => setConfirming(true)}>
                  <Icon as={Ban} />
                  cancel ticket
                </button>
              </div>
            )
          )}
        </div>
      </div>
    </div>
  )
}
