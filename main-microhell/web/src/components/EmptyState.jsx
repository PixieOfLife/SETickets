import { Icon } from './Icon'

/** Nothing to show yet: say why, and give exactly one way forward in `action`. */
export function EmptyState({ icon, title, children, action }) {
  return (
    <div className="empty">
      {icon && <Icon as={icon} size={20} />}
      <h2>{title}</h2>
      {children && <p>{children}</p>}
      {action && <div className="actions">{action}</div>}
    </div>
  )
}
