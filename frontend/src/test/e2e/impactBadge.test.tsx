import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import ImpactBadge from '../../components/ImpactBadge'

describe('ImpactBadge 颜色验证', () => {
  it('high 级别显示红色标签', () => {
    render(<ImpactBadge level="high" />)
    const badge = screen.getByText('高')
    expect(badge).toBeInTheDocument()
    expect(badge.style.backgroundColor).toBe('rgb(254, 215, 215)')
    expect(badge.style.color).toBe('rgb(197, 48, 48)')
  })

  it('medium 级别显示橙色标签', () => {
    render(<ImpactBadge level="medium" />)
    const badge = screen.getByText('中')
    expect(badge).toBeInTheDocument()
    expect(badge.style.backgroundColor).toBe('rgb(254, 235, 200)')
    expect(badge.style.color).toBe('rgb(192, 86, 33)')
  })

  it('low 级别显示绿色标签', () => {
    render(<ImpactBadge level="low" />)
    const badge = screen.getByText('低')
    expect(badge).toBeInTheDocument()
    expect(badge.style.backgroundColor).toBe('rgb(198, 246, 213)')
    expect(badge.style.color).toBe('rgb(39, 103, 73)')
  })

  it('none 级别显示灰色标签', () => {
    render(<ImpactBadge level="none" />)
    const badge = screen.getByText('无')
    expect(badge).toBeInTheDocument()
    expect(badge.style.backgroundColor).toBe('rgb(237, 242, 247)')
    expect(badge.style.color).toBe('rgb(113, 128, 150)')
  })
})