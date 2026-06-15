import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import FileUpload from './FileUpload'

export default function HomePage() {
  const navigate = useNavigate()
  const [aiFile, setAiFile] = useState<File | null>(null)
  const [dictFile, setDictFile] = useState<File | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async () => {
    if (!aiFile || !dictFile) return
    setSubmitting(true)
    const formData = new FormData()
    formData.append('ai_report', aiFile)
    formData.append('dict_file', dictFile)
    try {
      const res = await fetch('/api/v1/validate', {
        method: 'POST',
        headers: { 'X-API-Key': 'dev-key' },
        body: formData
      })
      const data = await res.json()
      if (res.ok) {
        navigate(`/report/${data.run_id}`)
      } else {
        alert('验证失败: ' + (data.detail || '未知错误'))
      }
    } catch {
      alert('网络错误，请检查服务是否启动')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div>
      <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem' }}>上传AI报告 &amp; 字典文件</h1>
      <p style={{ color: '#718096', marginBottom: '2rem', fontSize: '0.9rem' }}>
        上传AI产品的输出结论与院内检验项目字典，自动识别语义不一致项
      </p>
      <FileUpload
        onAiReport={setAiFile}
        onDictFile={setDictFile}
        onSubmit={handleSubmit}
        submitting={submitting}
      />
      {aiFile && (
        <p style={{ marginTop: '1rem', fontSize: '0.85rem', color: '#48bb78' }}>
          ✅ 已选择AI报告：{aiFile.name}
        </p>
      )}
      {dictFile && (
        <p style={{ marginTop: '0.5rem', fontSize: '0.85rem', color: '#48bb78' }}>
          ✅ 已选择字典文件：{dictFile.name}
        </p>
      )}
    </div>
  )
}