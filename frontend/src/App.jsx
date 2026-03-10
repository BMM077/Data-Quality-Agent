import { Routes, Route, NavLink } from 'react-router-dom'
import { BarChart3, BookOpen, Activity, Ship, Cpu } from 'lucide-react'
import AnalyzePage from './pages/AnalyzePage'
import RulesPage from './pages/RulesPage'
import JobsPage from './pages/JobsPage'

const nav = [
  { to: '/',      icon: Activity,  label: 'Analyze' },
  { to: '/rules', icon: BookOpen,  label: 'Rules'   },
  { to: '/jobs',  icon: BarChart3, label: 'Jobs'    },
]

export default function App() {
  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: 'var(--bg-primary)' }}>

      {/* ── Header ────────────────────────────────────────────────── */}
      <header style={{
        position: 'sticky',
        top: 0,
        zIndex: 50,
        borderBottom: '1px solid var(--border-subtle)',
        background: 'rgba(245,247,250,0.92)',
        backdropFilter: 'blur(16px)',
        WebkitBackdropFilter: 'blur(16px)',
      }}>
        <div style={{
          maxWidth: 1400,
          margin: '0 auto',
          padding: '0 24px',
          height: 60,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 24,
        }}>

          {/* Logo */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
            <div style={{
              width: 34, height: 34, borderRadius: 10,
              background: 'var(--accent-gradient)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 20px rgba(79,127,255,0.3)',
            }}>
              <Ship size={17} color="white" />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: 16, letterSpacing: '-0.02em', color: 'var(--text-primary)', lineHeight: 1 }}>
                Logi<span style={{ color: 'var(--accent-primary)' }}>DQ</span>
              </div>
              <div style={{ fontSize: 9, color: 'var(--text-tertiary)', letterSpacing: '0.08em', marginTop: 2 }}>
                DATA QUALITY
              </div>
            </div>
          </div>

          {/* Nav */}
          <nav style={{
            display: 'flex', gap: 4,
            background: 'var(--bg-elevated)',
            border: '1px solid var(--border-light)',
            borderRadius: 'var(--radius-full)',
            padding: '4px',
          }}>
            {nav.map(({ to, icon: Icon, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                style={{ textDecoration: 'none' }}
              >
                {({ isActive }) => (
                  <div style={{
                    display: 'flex', alignItems: 'center', gap: 7,
                    padding: '7px 16px',
                    borderRadius: 'var(--radius-full)',
                    fontSize: 13, fontWeight: isActive ? 600 : 400,
                    color: isActive ? 'white' : 'var(--text-tertiary)',
                    background: isActive ? 'var(--accent-gradient)' : 'transparent',
                    boxShadow: isActive ? '0 2px 12px -4px rgba(79,127,255,0.6)' : 'none',
                    transition: 'all 0.2s ease',
                    cursor: 'pointer',
                    whiteSpace: 'nowrap',
                  }}>
                    <Icon size={14} />
                    {label}
                  </div>
                )}
              </NavLink>
            ))}
          </nav>

          {/* Status */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <Cpu size={13} style={{ color: 'var(--accent-primary)' }} />
              <span style={{ fontSize: 11, color: 'var(--text-tertiary)', fontFamily: 'DM Mono, monospace' }}>
                arcee-ai/trinity
              </span>
            </div>
            <div style={{
              display: 'flex', alignItems: 'center', gap: 6,
              padding: '5px 10px', borderRadius: 'var(--radius-full)',
              background: 'rgba(34,197,94,0.08)',
              border: '1px solid rgba(34,197,94,0.18)',
            }}>
              <div style={{
                width: 6, height: 6, borderRadius: '50%',
                background: 'var(--success)',
                boxShadow: '0 0 8px var(--success)',
                animation: 'pulse 2s infinite',
              }} />
              <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--success)' }}>Live</span>
            </div>
          </div>

        </div>
      </header>

      {/* ── Main ──────────────────────────────────────────────────── */}
      <main style={{ flex: 1, minWidth: 0 }}>
        <div style={{ maxWidth: 1400, margin: '0 auto', padding: '28px 24px' }}>
          <Routes>
            <Route path="/"      element={<AnalyzePage />} />
            <Route path="/rules" element={<RulesPage />}   />
            <Route path="/jobs"  element={<JobsPage />}    />
          </Routes>
        </div>
      </main>

      {/* ── Footer ────────────────────────────────────────────────── */}
      <footer style={{
        textAlign: 'center',
        padding: '16px 24px',
        borderTop: '1px solid var(--border-subtle)',
        fontSize: 11,
        color: 'var(--text-tertiary)',
        letterSpacing: '0.02em',
      }}>
        LogiDQ v1.0 · OpenRouter · ChromaDB RAG · FastAPI
      </footer>

    </div>
  )
}