/** A grey bar standing in for content that is still loading. */
export function Skeleton({ width = '100%', height = 16 }) {
  return <span className="skeleton" style={{ width, height }} aria-hidden="true" />
}

/** Screen-reader text for a region that only shows skeletons. */
export function LoadingLabel({ children }) {
  return (
    <span className="sr-only" role="status">
      {children}
    </span>
  )
}
