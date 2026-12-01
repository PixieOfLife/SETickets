import { openDB } from 'idb'

const DB_NAME = 'setickets-offline'
const VERSION = 1

async function db() {
  return openDB(DB_NAME, VERSION, {
    upgrade(database) {
      // sync packs + queued door scans live here when stadium wifi dies mid-set
      if (!database.objectStoreNames.contains('packs')) {
        database.createObjectStore('packs', { keyPath: 'event_id' })
      }
      if (!database.objectStoreNames.contains('queue')) {
        database.createObjectStore('queue', { keyPath: 'id', autoIncrement: true })
      }
    },
  })
}

export async function saveSyncPack(pack) {
  const database = await db()
  await database.put('packs', pack)
}

export async function getSyncPack(eventId) {
  const database = await db()
  return database.get('packs', eventId)
}

export async function listPacks() {
  const database = await db()
  return database.getAll('packs')
}

export async function queueCheckIn(item) {
  const database = await db()
  await database.add('queue', { ...item, queued_at: new Date().toISOString() })
}

export async function listQueue() {
  const database = await db()
  return database.getAll('queue')
}

export async function clearQueue() {
  const database = await db()
  await database.clear('queue')
}

export async function markPackTicketCheckedIn(eventId, ticketId) {
  const database = await db()
  const pack = await database.get('packs', eventId)
  if (!pack) return
  pack.tickets = pack.tickets.map((t) =>
    t.ticket_id === ticketId ? { ...t, status: 'checked_in' } : t,
  )
  await database.put('packs', pack)
}

/** Local verify: live TOTP via otpauth OR snapshot match. */
export async function verifyOffline(eventId, payload, OTPAuth) {
  const pack = await getSyncPack(eventId)
  if (!pack) return { ok: false, detail: 'no offline pack for this event. sync first.' }

  let ticketId = null
  let code = payload.trim()
  if (payload.includes(':')) {
    const [tid, totp] = payload.split(':')
    ticketId = tid
    code = totp
  }

  const snaps = pack.code_snapshots || []
  const snapHit = snaps.find((s) => s.code === payload.trim() || (ticketId && s.code === `${ticketId}:${code}`))
  if (snapHit) {
    const t = pack.tickets.find((x) => x.ticket_id === snapHit.ticket_id)
    if (!t) return { ok: false, detail: 'unknown ticket' }
    if (t.status === 'checked_in') return { ok: false, detail: 'ticket alredy checked in' }
    if (t.status === 'cancelled') return { ok: false, detail: 'ticket is cancelled' }
    return { ok: true, ticket: t, via: 'snapshot' }
  }

  const candidates = ticketId
    ? pack.tickets.filter((t) => t.ticket_id === ticketId)
    : pack.tickets

  for (const t of candidates) {
    if (t.status === 'checked_in') continue
    if (t.status === 'cancelled') continue
    try {
      const secret = t.otp_secret + '='.repeat((8 - (t.otp_secret.length % 8)) % 8)
      const totp = new OTPAuth.TOTP({
        secret: OTPAuth.Secret.fromBase32(secret),
        digits: 6,
        period: pack.period_seconds || 60,
      })
      const delta = totp.validate({ token: code, window: 1 })
      if (delta !== null) return { ok: true, ticket: t, via: 'totp' }
    } catch {
      /* keep looking */
    }
  }
  return { ok: false, detail: 'invalid ticket code' }
}
