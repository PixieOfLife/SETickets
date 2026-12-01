import { LoaderCircle } from 'lucide-react'

/**
 * The one way icons get rendered: Lucide, 16px inline or 20px standalone,
 * always the same stroke.
 */
export function Icon({ as: Glyph, size = 16, className }) {
  return (
    <Glyph
      size={size}
      strokeWidth={1.75}
      className={className}
      aria-hidden="true"
      focusable="false"
    />
  )
}

export function Spinner() {
  return <Icon as={LoaderCircle} className="spin" />
}
