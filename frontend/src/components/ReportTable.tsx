import { Link } from 'react-router-dom'
import ImpactBadge from './ImpactBadge'

export interface RunSummary {
  run_id: string
  timestamp: string
  ai_product_name: string
  ai_version: string
  dict_version: string
  status: string
  discrepancy_count: number
  top_impact: 'high' | 'medium' | 'low' | 'none'
}

interface ReportTableProps {
  runs: RunSummary[]
  sortField: 'timestamp' | 'discrepancy_count' | 'top_impact'
  sortDir: 'asc' | 'desc'
  onSort: (field: 'timestamp' | 'discrepancy_count' | 'top_impact') => void
}

const impactOrder = { high: 0, medium: 1, low: 2, none: 3 }

export default function ReportTable({ runs, sortField, sortDir, onSort }: ReportTableProps) {
  const sorted = [...runs].sort((a, b) => {
    let cmp = 0
    if (sortField === 'timestamp') {
      cmp = a.timestamp.localeCompare(b.timestamp)
    } else if (sortField === 'discrepancy_count') {
      cmp = a.discrepancy_count - b.discrepancy_count
    } else {
      cmp = impactOrder[a.top_impact] - impactOrder[b.top_impact]
    }
    return sortDir === 'asc' ? cmp : -cmp
  })

  const thStyle: React.CSSProperties = {
    padding: '0.75rem 1rem',
    textAlign: 'left',
    borderBottom: '2px solid #e2e8f0',
    cursor: 'pointer',
    userSelect: 'none',
    backgroundColor: '#f7fafc',
    fontWeight: 600,
    fontSize: '0.875rem',
    color: '#4a5568',
  }

  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.9rem' }}>
        <thead>
          <tr>
            <th style={thStyle} onClick={() => onSort('timestamp')}>
              验证时间 {sortField === 'timestamp' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th style={thStyle}>AI产品</th>
            <th style={thStyle}>版本</th>
            <th style={thStyle}>字典版本</th>
            <th style={thStyle} onClick={() => onSort('discrepancy_count')}>
              差异数 {sortField === 'discrepancy_count' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th style={thStyle} onClick={() => onSort('top_impact')}>
              最高影响 {sortField === 'top_impact' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th style={thStyle}>操作</th>
          </tr>
        </thead>
        <tbody>
          {sorted.length === 0 ? (
            <tr>
              <td colSpan={7} style={{ textAlign: 'center', padding: '2rem', color: '#a0aec0' }}>
                暂无验证记录
              </td>
            </tr>
          ) : sorted.map((run) => (
            <tr key={run.run_id} style={{ borderBottom: '1px solid #edf2f7' }}>
              <td style={{ padding: '0.75rem 1rem' }}>{run.timestamp}</td>
              <td style={{ padding: '0.75rem 1rem' }}>{run.ai_product_name}</td>
              <td style={{ padding: '0.75rem 1rem' }}>{run.ai_version}</td>
              <td style={{ padding: '0.75rem 1rem' }}>{run.dict_version}</td>
              <td style={{ padding: '0.75rem 1rem', textAlign: 'center' }}>{run.discrepancy_count}</td>
              <td style={{ padding: '0.75rem 1rem' }}>
                <ImpactBadge level={run.top_impact} />
              </td>
              <td style={{ padding: '0.75rem 1rem' }}>
                <Link to={`/report/${run.run_id}`} style={{ color: '#3182ce', textDecoration: 'none', fontWeight: 500 }}>
                  查看详情 →
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}