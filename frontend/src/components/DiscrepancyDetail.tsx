import { useState } from 'react'
import ImpactBadge from './ImpactBadge'

export interface Discrepancy {
  item_name: string
  affected_systems: string[]
  discrepancy_type: string
  clinical_impact: 'high' | 'medium' | 'low'
  attribution: string
  remediation: string
}

interface DiscrepancyDetailProps {
  discrepancy: Discrepancy
}

export default function DiscrepancyDetail({ discrepancy: d }: DiscrepancyDetailProps) {
  const [expanded, setExpanded] = useState(false)

  return (
    <>
      <tr
        onClick={() => setExpanded(e => !e)}
        style={{ borderBottom: '1px solid #edf2f7', cursor: 'pointer', backgroundColor: expanded ? '#f0fff4' : undefined }}
      >
        <td style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>
          <span style={{ marginRight: '0.5rem', color: '#3182ce' }}>{expanded ? '▼' : '▶'}</span>
          {d.item_name}
        </td>
        <td style={{ padding: '0.75rem 1rem' }}>{d.affected_systems.join(', ')}</td>
        <td style={{ padding: '0.75rem 1rem' }}>{d.discrepancy_type}</td>
        <td style={{ padding: '0.75rem 1rem' }}><ImpactBadge level={d.clinical_impact} /></td>
        <td style={{ padding: '0.75rem 1rem', color: '#4a5568' }}>{d.attribution}</td>
        <td style={{ padding: '0.75rem 1rem', color: '#2b6cb0' }}>{d.remediation}</td>
      </tr>
      {expanded && (
        <tr>
          <td colSpan={6} style={{ padding: '1rem 1rem 1rem 3rem', backgroundColor: '#f0fff4', borderBottom: '1px solid #c6f6d5' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem', fontSize: '0.875rem' }}>
              <div>
                <div style={{ fontWeight: 600, color: '#2d3748', marginBottom: '0.5rem' }}>检验项目</div>
                <div style={{ color: '#4a5568' }}>{d.item_name}</div>
              </div>
              <div>
                <div style={{ fontWeight: 600, color: '#2d3748', marginBottom: '0.5rem' }}>影响系统</div>
                <div style={{ color: '#4a5568' }}>{d.affected_systems.join(', ')}</div>
              </div>
              <div>
                <div style={{ fontWeight: 600, color: '#2d3748', marginBottom: '0.5rem' }}>差异类型</div>
                <div style={{ color: '#4a5568' }}>{d.discrepancy_type}</div>
              </div>
              <div>
                <div style={{ fontWeight: 600, color: '#2d3748', marginBottom: '0.5rem' }}>临床影响</div>
                <ImpactBadge level={d.clinical_impact} />
              </div>
              <div style={{ gridColumn: '1 / -1' }}>
                <div style={{ fontWeight: 600, color: '#2d3748', marginBottom: '0.5rem' }}>归因分析</div>
                <div style={{ color: '#4a5568' }}>{d.attribution}</div>
              </div>
              <div style={{ gridColumn: '1 / -1' }}>
                <div style={{ fontWeight: 600, color: '#2d3748', marginBottom: '0.5rem' }}>修复建议</div>
                <div style={{ color: '#2b6cb0' }}>{d.remediation}</div>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}