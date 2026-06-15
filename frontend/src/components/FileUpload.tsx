import { useState, useRef } from 'react'

interface FileUploadProps {
  onAiReport: (file: File) => void
  onDictFile: (file: File) => void
  onSubmit: () => void
  submitting: boolean
}

export default function FileUpload({ onAiReport, onDictFile, onSubmit, submitting }: FileUploadProps) {
  const [dragOver, setDragOver] = useState<string | null>(null)
  const aiInputRef = useRef<HTMLInputElement>(null)
  const dictInputRef = useRef<HTMLInputElement>(null)

  const boxStyle = (active: boolean): React.CSSProperties => ({
    border: `2px dashed ${active ? '#3182ce' : '#cbd5e0'}`,
    borderRadius: '8px',
    padding: '2rem',
    textAlign: 'center',
    cursor: 'pointer',
    backgroundColor: active ? '#ebf8ff' : '#f7fafc',
    transition: 'all 0.2s',
  })

  const handleDrop = (e: React.DragEvent, type: 'ai' | 'dict') => {
    e.preventDefault()
    setDragOver(null)
    const file = e.dataTransfer.files[0]
    if (file) {
      type === 'ai' ? onAiReport(file) : onDictFile(file)
    }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
      <div
        style={boxStyle(dragOver === 'ai')}
        onDragOver={(e) => { e.preventDefault(); setDragOver('ai') }}
        onDragLeave={() => setDragOver(null)}
        onDrop={(e) => handleDrop(e, 'ai')}
        onClick={() => aiInputRef.current?.click()}
      >
        <input ref={aiInputRef} type="file" accept=".json,.txt,.pdf" style={{ display: 'none' }} onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) onAiReport(f)
        }} />
        <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>📄</div>
        <div style={{ fontWeight: 600, marginBottom: '0.25rem' }}>上传AI报告</div>
        <div style={{ fontSize: '0.85rem', color: '#718096' }}>支持 JSON / TXT / PDF</div>
      </div>
      <div
        style={boxStyle(dragOver === 'dict')}
        onDragOver={(e) => { e.preventDefault(); setDragOver('dict') }}
        onDragLeave={() => setDragOver(null)}
        onDrop={(e) => handleDrop(e, 'dict')}
        onClick={() => dictInputRef.current?.click()}
      >
        <input ref={dictInputRef} type="file" accept=".csv" style={{ display: 'none' }} onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) onDictFile(f)
        }} />
        <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>📋</div>
        <div style={{ fontWeight: 600, marginBottom: '0.25rem' }}>上传院内字典</div>
        <div style={{ fontSize: '0.85rem', color: '#718096' }}>支持 CSV 格式</div>
      </div>
      <div style={{ gridColumn: '1 / -1', textAlign: 'center' }}>
        <button
          onClick={onSubmit}
          disabled={submitting}
          style={{
            backgroundColor: submitting ? '#a0aec0' : '#3182ce',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            padding: '0.75rem 2rem',
            fontSize: '1rem',
            cursor: submitting ? 'not-allowed' : 'pointer',
            fontWeight: 600,
          }}
        >
          {submitting ? '验证中...' : '开始验证'}
        </button>
      </div>
    </div>
  )
}