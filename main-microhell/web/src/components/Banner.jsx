import { CircleAlert, CircleCheck, RefreshCw } from 'lucide-react'
import { Icon } from './Icon'

// What the status code means, in our voice. Backend text is shown verbatim below it.
function statusLine(status) {
  if (status === 0) return 'cant reach the servr. is it even runing'
  if (status === 422) return 'pyhton didnt like what you sent. it says:'
  if (status >= 500) return 'somthing broke on the servr idk man'
  return null
}

function issuesOf(error) {
  if (typeof error === 'string') return [{ field: '', message: error }]
  if (Array.isArray(error.issues)) return error.issues
  return error.message ? [{ field: '', message: error.message }] : []
}

/**
 * `error` is an ApiError, a plain Error, or a string.
 * `title` says what the page was trying to do ("couldnt load events").
 */
export function ErrorBanner({ error, title, onRetry }) {
  if (!error) return null

  const status = typeof error === 'object' ? error.status : undefined
  const reason = statusLine(status)
  const heading = title || reason || (status ? 'the servr said no' : 'taht didnt work')
  // with no network there is no backend text worth showing
  const issues = status === 0 ? [] : issuesOf(error)

  return (
    <div className="banner error" role="alert">
      <Icon as={CircleAlert} />
      <div className="banner-body">
        <p className="banner-title">{heading}</p>
        {title && reason && <p>{reason}</p>}
        {issues.length > 0 && (
          <ul className="banner-list mono">
            {issues.map((issue, i) => (
              <li key={i}>
                {issue.field && <span className="banner-field">{issue.field} </span>}
                {issue.message}
              </li>
            ))}
          </ul>
        )}
        {onRetry && (
          <button type="button" className="btn secondary sm" onClick={onRetry}>
            <Icon as={RefreshCw} />
            try agian
          </button>
        )}
      </div>
    </div>
  )
}

export function Notice({ children }) {
  if (!children) return null
  return (
    <div className="banner" role="status">
      <Icon as={CircleCheck} />
      <div className="banner-body">
        <p className="banner-title">{children}</p>
      </div>
    </div>
  )
}
