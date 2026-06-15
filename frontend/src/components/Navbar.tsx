import { Link, useLocation } from 'react-router-dom'

export default function Navbar() {
  const location = useLocation()
  const navStyle: React.CSSProperties = {
    backgroundColor: '#1a365d',
    color: 'white',
    padding: '0 1.5rem',
    height: '56px',
    display: 'flex',
    alignItems: 'center',
    gap: '2rem',
    fontFamily: 'system-ui, sans-serif',
  }
  const linkStyle = (active: boolean): React.CSSProperties => ({
    color: active ? '#63b3ed' : 'white',
    textDecoration: 'none',
    fontSize: '0.95rem',
    fontWeight: active ? 600 : 400,
    borderBottom: active ? '2px solid #63b3ed' : '2px solid transparent',
    paddingBottom: '2px',
  })

  return (
    <nav style={navStyle}>
      <span style={{ fontWeight: 700, fontSize: '1.1rem', marginRight: 'auto' }}>
        医技AI语义对齐验证平台
      </span>
      <Link to="/" style={linkStyle(location.pathname === '/')}>上传验证</Link>
      <Link to="/reports" style={linkStyle(location.pathname === '/reports' || location.pathname.startsWith('/report/'))}>报告列表</Link>
    </nav>
  )
}