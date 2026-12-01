const TOKEN_KEY = 'setickets_token'
const USER_KEY = 'setickets_user'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function getUser() {
  const raw = localStorage.getItem(USER_KEY)
  return raw ? JSON.parse(raw) : null
}

export function setAuth(token, user) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

/**
 * Every failed request throws one of these.
 *   status  HTTP status, or 0 when the request never reached the server
 *   issues  [{ field, message }], backend text verbatim; field is '' unless
 *           FastAPI pointed at a specific input (422 validation errors)
 *   message the issues joined into one line, for anything that only wants a string
 */
export class ApiError extends Error {
  constructor(status, issues) {
    super(issues.map((i) => (i.field ? `${i.field}: ${i.message}` : i.message)).join('; '))
    this.name = 'ApiError'
    this.status = status
    this.issues = issues
  }
}

// FastAPI reports locations as ["body", "ticket_types", 0, "price_cents"]
function fieldFromLoc(loc) {
  if (!Array.isArray(loc)) return ''
  const source = ['body', 'query', 'path', 'header', 'cookie']
  return (source.includes(loc[0]) ? loc.slice(1) : loc).join('.')
}

function issuesFromDetail(detail) {
  if (typeof detail === 'string') {
    return detail.trim() ? [{ field: '', message: detail }] : []
  }
  if (Array.isArray(detail)) {
    return detail.flatMap((item) => {
      if (item && typeof item === 'object' && typeof item.msg === 'string') {
        return [{ field: fieldFromLoc(item.loc), message: item.msg }]
      }
      return issuesFromDetail(item)
    })
  }
  if (detail && typeof detail === 'object') {
    const text = detail.msg ?? detail.message ?? detail.error
    return [{ field: '', message: typeof text === 'string' ? text : JSON.stringify(detail) }]
  }
  return []
}

async function errorFromResponse(res) {
  let payload = null
  try {
    payload = await res.json()
  } catch {
    /* not JSON: an nginx error page or an empty body */
  }
  const detail =
    payload && typeof payload === 'object' && !Array.isArray(payload) && 'detail' in payload
      ? payload.detail
      : payload
  const issues = issuesFromDetail(detail)
  if (!issues.length) {
    issues.push({ field: '', message: res.statusText || `HTTP ${res.status}` })
  }
  return new ApiError(res.status, issues)
}

export async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) }
  let body = options.body
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(body)
  }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let res
  try {
    res = await fetch(`/api${path}`, { ...options, headers, body })
  } catch {
    throw new ApiError(0, [{ field: '', message: 'Network request failed' }])
  }
  if (!res.ok) throw await errorFromResponse(res)

  const ct = res.headers.get('content-type') || ''
  if (ct.includes('application/json')) return res.json()
  return res
}
