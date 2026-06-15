import { useEffect, useState } from 'react'
import ReportTable, { RunSummary } from './ReportTable'

export default function ReportsPage() {
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [sortField, setSortField] = useState<'timestamp' | 'discrepancy_count' | 'top_impact'>('timestamp')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')

  useEffect(() => {
    fetch('/api/v1/runs', { headers: { 'X-API-Key': 'dev-key' } })
      .then(r => r.json())
      .then(data => setRuns(data.runs || []))
      .catch(() => setRuns([]))
  }, [])

  const handleSort = (field: 'timestamp' | 'discrepancy_count' | 'top_impact') => {
    if (sortField === field) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    } else {
      setSortField(field)
      setSortDir('desc')
    }
  }

  return (
    <div>
      <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '1.5rem' }}>验证报告列表</h1>
      <ReportTable runs={runs} sortField={sortField} sortDir={sortDir} onSort={handleSort} />
    </div>
  )
}