import { Link } from 'react-router-dom'
import { Lock } from 'lucide-react'
import { EmptyState } from './EmptyState'

/** Shown in place of organiser pages when the visitor is not an organiser. */
export function OrganiserOnly({ user }) {
  return (
    <EmptyState
      icon={Lock}
      title="organisers only"
      action={
        user ? (
          <Link className="btn secondary" to="/">
            back to events
          </Link>
        ) : (
          <Link className="btn" to="/login">
            log in
          </Link>
        )
      }
    >
      {user
        ? 'this page is for poeple runing events. your acount isnt one of them.'
        : 'this page is for poeple runing events. log in with an organiser acount.'}
    </EmptyState>
  )
}
