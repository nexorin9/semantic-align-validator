import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import ReportTable from '../../components/ReportTable'
import type { RunSummary } from '../../components/ReportTable'

describe('ReportTable 排序功能验证', () => {
  const mockRuns: RunSummary[] = [
    {
      run_id: 'run-1',
      timestamp: '2026-06-10T10:00:00',
      ai_product_name: 'AI-Diag-A',
      ai_version: '1.0',
      dict_version: 'v2025',
      status: 'ok',
      discrepancy_count: 5,
      top_impact: 'high',
    },
    {
      run_id: 'run-2',
      timestamp: '2026-06-12T10:00:00',
      ai_product_name: 'AI-Diag-B',
      ai_version: '2.0',
      dict_version: 'v2025',
      status: 'ok',
      discrepancy_count: 2,
      top_impact: 'low',
    },
    {
      run_id: 'run-3',
      timestamp: '2026-06-11T10:00:00',
      ai_product_name: 'AI-Diag-C',
      ai_version: '1.5',
      dict_version: 'v2025',
      status: 'ok',
      discrepancy_count: 8,
      top_impact: 'medium',
    },
  ]

  it('默认按时间倒序显示', () => {
    render(<ReportTable runs={mockRuns} sortField="timestamp" sortDir="desc" onSort={vi.fn()} />, { wrapper: MemoryRouter })
    const rows = screen.getAllByRole('row')
    // rows[0] is header, rows[1..3] are data
    expect(rows.length).toBe(4)
  })

  it('点击时间列头触发排序回调', () => {
    const onSort = vi.fn()
    render(<ReportTable runs={mockRuns} sortField="timestamp" sortDir="desc" onSort={onSort} />, { wrapper: MemoryRouter })
    const timestampHeader = screen.getByText(/验证时间/)
    timestampHeader.click()
    expect(onSort).toHaveBeenCalledWith('timestamp')
  })

  it('点击差异数列头触发排序回调', () => {
    const onSort = vi.fn()
    render(<ReportTable runs={mockRuns} sortField="timestamp" sortDir="desc" onSort={onSort} />, { wrapper: MemoryRouter })
    const countHeader = screen.getByText(/差异数/)
    countHeader.click()
    expect(onSort).toHaveBeenCalledWith('discrepancy_count')
  })

  it('点击影响级别列头触发排序回调', () => {
    const onSort = vi.fn()
    render(<ReportTable runs={mockRuns} sortField="timestamp" sortDir="desc" onSort={onSort} />, { wrapper: MemoryRouter })
    const impactHeader = screen.getByText(/最高影响/)
    impactHeader.click()
    expect(onSort).toHaveBeenCalledWith('top_impact')
  })

  it('按时间升序排序', () => {
    render(<ReportTable runs={mockRuns} sortField="timestamp" sortDir="asc" onSort={vi.fn()} />, { wrapper: MemoryRouter })
    const cells = screen.getAllByRole('cell')
    expect(cells[0].textContent).toBe('2026-06-10T10:00:00')
  })

  it('按时间倒序排序', () => {
    render(<ReportTable runs={mockRuns} sortField="timestamp" sortDir="desc" onSort={vi.fn()} />, { wrapper: MemoryRouter })
    const cells = screen.getAllByRole('cell')
    expect(cells[0].textContent).toBe('2026-06-12T10:00:00')
  })

  it('空列表显示"暂无验证记录"', () => {
    render(<ReportTable runs={[]} sortField="timestamp" sortDir="desc" onSort={vi.fn()} />, { wrapper: MemoryRouter })
    expect(screen.getByText('暂无验证记录')).toBeInTheDocument()
  })
})