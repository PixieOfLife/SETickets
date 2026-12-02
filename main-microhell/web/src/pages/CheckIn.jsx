import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Scanner } from '@yudiel/react-qr-scanner'
import { ArrowLeft, CloudDownload, Upload } from 'lucide-react'
import * as OTPAuth from 'otpauth'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBanner, Notice } from '../components/Banner'
import { Field } from '../components/Field'
import { Icon, Spinner } from '../components/Icon'
import { OrganiserOnly } from '../components/OrganiserOnly'
import { StatusBadge } from '../components/StatusBadge'
import { shortId } from '../format'
import {
  clearQueue,
  getSyncPack,
  listQueue,
  markPackTicketCheckedIn,
  queueCheckIn,
  saveSyncPack,
  verifyOffline,
} from '../offline'

export function CheckIn() {
  const { eventId } = useParams()
  const { user } = useAuth()
  const [manual, setManual] = useState('')
  const [online, setOnline] = useState(navigator.onLine)
  const [synced, setSynced] = useState(false)
  const [msg, setMsg] = useState('')
  const [failure, setFailure] = useState(null) // { error, title }
  const [queueLen, setQueueLen] = useState(0)
  const [busy, setBusy] = useState(false)
  const [syncing, setSyncing] = useState(false)
  const [cameraFailed, setCameraFailed] = useState(false)

  useEffect(() => {
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    getSyncPack(eventId).then((p) => setSynced(!!p))
    listQueue().then((q) => setQueueLen(q.length))
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
    }
  }, [eventId])

  async function syncPack() {
    setBusy(true)
    setSyncing(true)
    setFailure(null)
    try {
      const pack = await api(`/events/${eventId}/sync-pack`)
      await saveSyncPack(pack)
      setSynced(true)
      setMsg(`synced ${pack.tickets.length} tickets for offline use.`)
    } catch (e) {
      setFailure({ error: e, title: 'couldnt sync the pack' })
    } finally {
      setBusy(false)
      setSyncing(false)
    }
  }

  async function flushQueue() {
    const q = await listQueue()
    if (!q.length) return
    try {
      const res = await api('/check-in/flush', {
        method: 'POST',
        body: q.map(({ ticket_id, code, checked_in_at }) => ({ ticket_id, code, checked_in_at })),
      })
      await clearQueue()
      setQueueLen(0)
      const fails = (res.results || []).filter((r) => !r.ok)
      setMsg(
        fails.length
          ? `flushed, with ${fails.length} conflicts. somone got scanned twice probly.`
          : 'offline queue flushed.',
      )
    } catch (e) {
      setFailure({ error: e, title: 'couldnt flush the queue' })
    }
  }

  async function handleCode(code) {
    if (!code || busy) return
    setBusy(true)
    setFailure(null)
    setMsg('')
    try {
      if (online) {
        const res = await api('/check-in', { method: 'POST', body: { code } })
        setMsg(`checked in ${res.ticket?.id?.slice(-6) || 'ticket'}`)
        await markPackTicketCheckedIn(eventId, res.ticket?.id)
      } else {
        const result = await verifyOffline(eventId, code, OTPAuth)
        if (!result.ok) {
          setFailure({ error: result.detail, title: 'check-in failed' })
        } else {
          await markPackTicketCheckedIn(eventId, result.ticket.ticket_id)
          await queueCheckIn({
            ticket_id: result.ticket.ticket_id,
            code,
            checked_in_at: new Date().toISOString(),
            event_id: eventId,
          })
          const q = await listQueue()
          setQueueLen(q.length)
          setMsg(`offline check-in queued (${result.via})`)
        }
      }
    } catch (e) {
      // online fail — try offline pack as fallback when network is lying
      const result = await verifyOffline(eventId, code, OTPAuth)
      if (result.ok) {
        await markPackTicketCheckedIn(eventId, result.ticket.ticket_id)
        await queueCheckIn({
          ticket_id: result.ticket.ticket_id,
          code,
          checked_in_at: new Date().toISOString(),
          event_id: eventId,
        })
        setQueueLen((await listQueue()).length)
        setMsg(`fallback offline check-in (${result.via})`)
      } else {
        setFailure({ error: e, title: 'check-in failed' })
      }
    } finally {
      setBusy(false)
    }
  }

  if (!user || user.role !== 'organiser') {
    return <OrganiserOnly user={user} />
  }

  const checking = busy && !syncing

  return (
    <div className="stack">
      <Link className="back-link" to="/dashboard">
        <Icon as={ArrowLeft} />
        dashboard
      </Link>
      <header className="page-head">
        <h1>door check-in</h1>
        <p className="lede">scan or type the ticket code. sync before the venue wifi dies.</p>
      </header>

      <div className="split scan">
        <div className="stack tight">
          <div className="scanner">
            <Scanner
              onScan={(detected) => {
                const text = detected?.[0]?.rawValue
                if (text) handleCode(text)
              }}
              onError={() => setCameraFailed(true)}
              // the built-in finder is bright red; .scanner draws an on-palette one
              components={{ finder: false }}
              styles={{ container: { width: '100%' } }}
            />
          </div>
          {cameraFailed && (
            <p className="note">cant get to the camra. type the code in manualy insted.</p>
          )}
        </div>

        <div className="stack">
          {(msg || failure) && (
            <div className="stack tight">
              <Notice>{msg}</Notice>
              <ErrorBanner error={failure?.error} title={failure?.title} />
            </div>
          )}

          <dl className="facts">
            <div>
              <dt>event ID</dt>
              <dd className="mono">{shortId(eventId)}</dd>
            </div>
            <div>
              <dt>network</dt>
              <dd>
                <StatusBadge tone={online ? 'info' : 'danger'}>
                  {online ? 'online' : 'offline'}
                </StatusBadge>
              </dd>
            </div>
            <div>
              <dt>offline pack</dt>
              <dd>
                <StatusBadge tone={synced ? 'info' : 'neutral'}>
                  {synced ? 'pack ready' : 'not synced'}
                </StatusBadge>
              </dd>
            </div>
            <div>
              <dt>queue</dt>
              <dd>
                <StatusBadge tone={queueLen ? 'active' : 'neutral'}>{queueLen} wating</StatusBadge>
              </dd>
            </div>
          </dl>

          <div className="actions fill">
            <button type="button" className="btn" disabled={busy || !online} onClick={syncPack}>
              {syncing ? <Spinner /> : <Icon as={CloudDownload} />}
              {syncing ? 'syncing…' : 'sync offline pack'}
            </button>
            <button
              type="button"
              className="btn secondary"
              disabled={!online || !queueLen}
              onClick={flushQueue}
            >
              <Icon as={Upload} />
              flush queue
            </button>
          </div>

          <form
            className="form section"
            onSubmit={(e) => {
              e.preventDefault()
              handleCode(manual)
            }}
          >
            <Field label="manual code" hint="for when the camra gives up.">
              <input
                className="input mono"
                value={manual}
                onChange={(e) => setManual(e.target.value)}
                placeholder="ticketId:123456"
              />
            </Field>
            <button className="btn cta" disabled={busy}>
              {checking && <Spinner />}
              {checking ? 'cheking…' : 'check in'}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
