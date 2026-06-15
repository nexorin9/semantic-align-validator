interface ImpactBadgeProps {
  level: 'high' | 'medium' | 'low' | 'none'
}

const config = {
  high:   { label: '高', bg: '#fed7d7', color: '#c53030', border: '#fc8181' },
  medium: { label: '中', bg: '#feebc8', color: '#c05621', border: '#f6ad55' },
  low:    { label: '低', bg: '#c6f6d5', color: '#276749', border: '#68d391' },
  none:   { label: '无', bg: '#edf2f7', color: '#718096', border: '#cbd5e0' },
}

export default function ImpactBadge({ level }: ImpactBadgeProps) {
  const c = config[level]
  return (
    <span style={{
      display: 'inline-block',
      padding: '0.15rem 0.6rem',
      borderRadius: '9999px',
      fontSize: '0.8rem',
      fontWeight: 600,
      backgroundColor: c.bg,
      color: c.color,
      border: `1px solid ${c.border}`,
    }}>
      {c.label}
    </span>
  )
}