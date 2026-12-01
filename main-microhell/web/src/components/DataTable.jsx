import { LoadingLabel, Skeleton } from './Skeleton'

const SKELETON_WIDTHS = [128, 96, 160, 72]

function cellClass(col) {
  return [
    col.primary && 'primary',
    col.numeric && 'num mono',
    col.mono && 'mono',
    col.shrink && 'shrink',
    col.hideOnMobile && 'hide-sm',
  ]
    .filter(Boolean)
    .join(' ')
}

/**
 * columns: [{ key, header, render?, primary?, numeric?, mono?, shrink?, hideOnMobile? }]
 *   header is the visible column title; pass '' plus `label` for icon/action columns.
 * Below 640px each row folds into label / value lines (see App.css).
 */
export function DataTable({
  columns,
  rows,
  rowKey = 'id',
  onRowClick,
  loading = false,
  loadingLabel,
  skeletonRows = 4,
}) {
  function handleRowClick(event, row) {
    // links and buttons inside the row handle themselves
    if (event.target.closest('a, button')) return
    onRowClick(row)
  }

  return (
    <div className="table-frame" aria-busy={loading || undefined}>
      <table className="table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col" className={col.numeric ? 'num' : undefined}>
                {col.header || <span className="sr-only">{col.label}</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading
            ? Array.from({ length: skeletonRows }, (_, r) => (
                <tr key={r}>
                  {columns.map((col, c) => (
                    <td key={col.key} data-label={col.header} className={cellClass(col)}>
                      {col.header && (
                        <Skeleton width={SKELETON_WIDTHS[(r + c) % SKELETON_WIDTHS.length]} />
                      )}
                    </td>
                  ))}
                </tr>
              ))
            : rows.map((row) => (
                <tr
                  key={row[rowKey]}
                  className={onRowClick ? 'clickable' : undefined}
                  onClick={onRowClick ? (event) => handleRowClick(event, row) : undefined}
                >
                  {columns.map((col) => (
                    <td key={col.key} data-label={col.header} className={cellClass(col)}>
                      {col.render ? col.render(row) : row[col.key]}
                    </td>
                  ))}
                </tr>
              ))}
        </tbody>
      </table>
      {loading && loadingLabel && <LoadingLabel>{loadingLabel}</LoadingLabel>}
    </div>
  )
}
