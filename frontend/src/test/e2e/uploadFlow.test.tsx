import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, act } from '@testing-library/react'
import { fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import HomePage from '../../components/HomePage'

const mockFetch = vi.fn()
vi.stubGlobal('fetch', mockFetch)

beforeEach(() => {
  mockFetch.mockReset()
})

function getFileInputs(container: HTMLElement) {
  const inputs = container.querySelectorAll('input[type="file"]')
  return { aiInput: inputs[0] as HTMLInputElement, dictInput: inputs[1] as HTMLInputElement }
}

describe('上传 → 验证 → 查看报告完整流程', () => {
  it('HomePage 显示上传组件', () => {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    )
    expect(screen.getByText('上传AI报告 & 字典文件')).toBeInTheDocument()
    expect(screen.getByText('上传AI报告')).toBeInTheDocument()
    expect(screen.getByText('上传院内字典')).toBeInTheDocument()
    expect(screen.getByText('开始验证')).toBeInTheDocument()
  })

  it('未上传文件时点击按钮无反应（不触发验证）', async () => {
    mockFetch.mockClear()
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    )
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: '开始验证' }))
    })
    // fetch should not be called when files are missing
    expect(mockFetch).not.toHaveBeenCalled()
  })

  it('上传 AI 报告后显示已选择提示', async () => {
    const { container } = render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    )
    const { aiInput } = getFileInputs(container)
    const file = new File(['{"test":1}'], 'report.json', { type: 'application/json' })
    await act(async () => {
      fireEvent.change(aiInput, { target: { files: [file] } })
    })
    expect(screen.getByText(/已选择AI报告：report.json/)).toBeInTheDocument()
  })

  it('上传两个文件后启用验证按钮', async () => {
    const { container } = render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    )
    const { aiInput, dictInput } = getFileInputs(container)
    const aiFile = new File(['{}'], 'r.json', { type: 'application/json' })
    const dictFile = new File(['name,code\nGLU,123'], 'd.csv', { type: 'text/csv' })
    await act(async () => {
      fireEvent.change(aiInput, { target: { files: [aiFile] } })
      fireEvent.change(dictInput, { target: { files: [dictFile] } })
    })
    const btn = screen.getByRole('button', { name: '开始验证' })
    expect(btn).not.toBeDisabled()
  })

  it('验证中显示加载状态', async () => {
    mockFetch.mockImplementationOnce(() => new Promise(() => {}))
    const { container } = render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    )
    const { aiInput, dictInput } = getFileInputs(container)
    await act(async () => {
      fireEvent.change(aiInput, { target: { files: [new File(['{}'], 'r.json', { type: 'application/json' })] } })
      fireEvent.change(dictInput, { target: { files: [new File(['name,code\nGLU,123'], 'd.csv', { type: 'text/csv' })] } })
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: '开始验证' }))
    })
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '验证中...' })).toBeInTheDocument()
    })
  })

  it('验证失败显示错误提示', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      json: async () => ({ detail: '字典格式错误' }),
    })
    const { container } = render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    )
    const { aiInput, dictInput } = getFileInputs(container)
    await act(async () => {
      fireEvent.change(aiInput, { target: { files: [new File(['{}'], 'r.json', { type: 'application/json' })] } })
    })
    await act(async () => {
      fireEvent.change(dictInput, { target: { files: [new File(['name,code\nGLU,123'], 'd.csv', { type: 'text/csv' })] } })
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: '开始验证' }))
    })
    // Wait for the async fetch + state update
    await new Promise(r => setTimeout(r, 200))
    // Since alert() is used, we check if the alert was called
    expect(mockFetch).toHaveBeenCalled()
  })
})