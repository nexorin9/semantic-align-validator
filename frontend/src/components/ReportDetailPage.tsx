import { useParams, Link } from 'react-router-dom'
import { useEffect, useState } from 'react'
import DiscrepancyDetail, { Discrepancy } from './DiscrepancyDetail'

interface ReportDetail {
  run_id: string
  timestamp: string
  ai_product_name: string
  ai_version: string
  dict_version: string
  summary: { total: number; high: number; medium: number; low: number }
  discrepancies: Discrepancy[]
}

export default function ReportDetailPage() {
  const { runId } = useParams<{ runId: string }>()
  const [report, setReport] = useState<ReportDetail | null>(null)

  useEffect(() => {
    if (runId) {
      fetch(`/api/v1/report/${runId}`, { headers: { 'X-API-Key': 'dev-key' } })
        .then(r => r.json())
        .then(data => setReport(data))
        .catch(() => setReport(null))
    }
  }, [runId])

  if (!report) {
    return <div style={{ textAlign: 'center', padding: '2rem', color: '#718096' }}>加载中...</div>
  }

  return (
    <div>
      <div style={{ marginBottom: '1.5rem' }}>
        <Link to="/reports" style={{ color: '#3182ce', textDecoration: 'none', fontSize: '0.9rem' }}>← 返回报告列表</Link>
      </div>
      <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem' }}>差异报告详情</h1>
      <div style={{ fontSize: '0.85rem', color: '#718096', marginBottom: '1.5rem' }}>
        验证时间：{report.timestamp} &nbsp;|&nbsp; AI产品：{report.ai_product_name} v{report.ai_version} &nbsp;|&nbsp; 字典版本：{report.dict_version}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', marginBottom: '2rem' }}>
        {[
          { label: '总差异', value: report.summary.total, color: '#2d3748' },
          { label: '高影响', value: report.summary.high, color: '#c53030' },
          { label: '中影响', value: report.summary.medium, color: '#c05621' },
          { label: '低影响', value: report.summary.low, color: '#276749' },
        ].map(s => (
          <div key={s.label} style={{ backgroundColor: '#f7fafc', borderRadius: '8px', padding: '1rem', textAlign: 'center' }}>
            <div style={{ fontSize: '1.75rem', fontWeight: 700, color: s.color }}>{s.value}</div>
            <div style={{ fontSize: '0.8rem', color: '#718096', marginTop: '0.25rem' }}>{s.label}</div>
          </div>
        ))}
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
          <thead>
            <tr style={{ backgroundColor: '#f7fafc' }}>
              {['检验项目', '影响系统', '差异类型', '临床影响', '归因', '修复建议'].map(h => (
                <th key={h} style={{ padding: '0.75rem 1rem', textAlign: 'left', borderBottom: '2px solid #e2e8f0', fontWeight: 600, color: '#4a5568' }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {report.discrepancies.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: '#a0aec0' }}>无差异项</td>
              </tr>
            ) : report.discrepancies.map((d, i) => (
              <DiscrepancyDetail key={i} discrepancy={d} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}