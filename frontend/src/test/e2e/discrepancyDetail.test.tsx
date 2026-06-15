import { describe, it, expect } from 'vitest'
import { render, screen, act } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import DiscrepancyDetail from '../../components/DiscrepancyDetail'
import type { Discrepancy } from '../../components/DiscrepancyDetail'

describe('DiscrepancyDetail 下钻展开验证', () => {
  const mockDiscrepancy: Discrepancy = {
    item_name: '空腹血糖',
    affected_systems: ['HIS', 'LIS'],
    discrepancy_type: '编码不一致',
    clinical_impact: 'high',
    attribution: 'LIS 字典版本过旧',
    remediation: '更新 LIS 字典至 v2025',
  }

  function renderWithRouter(ui: React.ReactElement) {
    return render(ui, { wrapper: MemoryRouter })
  }

  it('默认收起状态显示 ▶ 箭头', () => {
    renderWithRouter(<DiscrepancyDetail discrepancy={mockDiscrepancy} />)
    expect(screen.getByText('▶')).toBeInTheDocument()
  })

  it('点击行展开详情显示 ▼ 箭头', async () => {
    renderWithRouter(<DiscrepancyDetail discrepancy={mockDiscrepancy} />)
    const row = screen.getByText('空腹血糖').closest('tr')!
    await act(async () => { row.click() })
    expect(screen.getByText('▼')).toBeInTheDocument()
  })

  it('展开后显示完整详情字段', async () => {
    renderWithRouter(<DiscrepancyDetail discrepancy={mockDiscrepancy} />)
    const row = screen.getByText('空腹血糖').closest('tr')!
    await act(async () => { row.click() })
    expect(screen.getByText('检验项目')).toBeInTheDocument()
    expect(screen.getByText('影响系统')).toBeInTheDocument()
    expect(screen.getByText('差异类型')).toBeInTheDocument()
    expect(screen.getByText('临床影响')).toBeInTheDocument()
    expect(screen.getByText('归因分析')).toBeInTheDocument()
    expect(screen.getByText('修复建议')).toBeInTheDocument()
  })

  it('再次点击收起详情', async () => {
    renderWithRouter(<DiscrepancyDetail discrepancy={mockDiscrepancy} />)
    const row = screen.getByText('空腹血糖').closest('tr')!
    await act(async () => { row.click() })
    await act(async () => { row.click() })
    expect(screen.getByText('▶')).toBeInTheDocument()
    expect(screen.queryByText('归因分析')).not.toBeInTheDocument()
  })
})