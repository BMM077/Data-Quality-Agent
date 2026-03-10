import { NavLink, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Ship, Search, BookOpen, Settings, HelpCircle,
  ChevronRight, Cpu
} from 'lucide-react'
import { useState, useEffect } from 'react'

const NAV = [
  { to: '/analyze', icon: Search,   label: 'Analyze',      description: 'Run DQ checks' },
  { to: '/rules',   icon: BookOpen, label: 'Rules Engine',  description: 'Manage validation rules' },
]

const BOTTOM_NAV = [
  { to: '/settings', icon: Settings,   label: 'Settings' },
  { to: '/help',     icon: HelpCircle, label: 'Help' },
]

export default function Layout({ children }) {
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)

  useEffect(() => {
    const check = () => setCollapsed(window.innerWidth < 768)
    check()
    window.addEventListener('resize', check)
    return () => window.removeEventListener('resize', check)
  }, [])

  const W = collapsed ? 72 : 256

  return (
    <div style={{ display: 'flex', minHeight: '100vh', background: 'var(--bg-primary)' }}>

      {/* ── Sidebar ───────────────────────────────────────────────── */}
      <motion.aside
        animate={{ width: W }}
        transition={{ duration: 0.28, ease: [0.4, 0, 0.2, 1] }}
        style={{
          flexShrink: 0,
          width: W,
          background: 'var(--bg-secondary)',
          borderRight: '1px solid var(--border-light)',
          display: 'flex',
          flexDirection: 'column',
          position: 'sticky',
          top: 0,
          height: '100vh',
          overflow: 'hidden',
          zIndex: 50,
        }}
      >

        {/* Toggle button */}
        <motion.button
          onClick={() => setCollapsed(!collapsed)}
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.92 }}
          style={{
            position: 'absolute',
            right: -11,
            top: 28,
            width: 22,
            height: 22,
            borderRadius: '50%',
            background: 'var(--accent-gradient)',
            border: '2px solid var(--bg-primary)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            cursor: 'pointer',
            boxShadow: '0 4px 12px rgba(79,127,255,0.4)',
            zIndex: 60,
          }}
        >
          <motion.div animate={{ rotate: collapsed ? 0 : 180 }} transition={{ duration: 0.25 }}>
            <ChevronRight size={12} color="white" />
          </motion.div>
        </motion.button>

        {/* Logo */}
        <div style={{
          padding: collapsed ? '20px 0' : '20px',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          justifyContent: collapsed ? 'center' : 'flex-start',
          alignItems: 'center',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{
              width: 36, height: 36, borderRadius: 10, flexShrink: 0,
              background: 'var(--accent-gradient)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 20px rgba(79,127,255,0.25)',
            }}>
              <Ship size={18} color="white" />
            </div>
            <AnimatePresence>
              {!collapsed && (
                <motion.div
                  initial={{ opacity: 0, width: 0 }}
                  animate={{ opacity: 1, width: 'auto' }}
                  exit={{ opacity: 0, width: 0 }}
                  transition={{ duration: 0.2 }}
                  style={{ overflow: 'hidden', whiteSpace: 'nowrap' }}
                >
                  <div style={{ fontWeight: 700, fontSize: 17, letterSpacing: '-0.02em', color: 'var(--text-primary)', lineHeight: 1 }}>
                    Logi<span style={{ color: 'var(--accent-primary)' }}>DQ</span>
                  </div>
                  <div style={{ fontSize: 9, color: 'var(--text-tertiary)', letterSpacing: '0.1em', marginTop: 3 }}>
                    VALIDATION ENGINE
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>

        {/* Nav items */}
        <nav style={{ padding: collapsed ? '16px 8px' : '16px 12px', flex: 1, display: 'flex', flexDirection: 'column', gap: 2 }}>
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink key={to} to={to} style={{ textDecoration: 'none' }}>
              {({ isActive }) => (
                <motion.div
                  whileHover={{ x: collapsed ? 0 : 3 }}
                  whileTap={{ scale: 0.97 }}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 10,
                    padding: collapsed ? '11px' : '11px 14px',
                    borderRadius: 'var(--radius-md)',
                    justifyContent: collapsed ? 'center' : 'flex-start',
                    background: isActive ? 'rgba(79,127,255,0.1)' : 'transparent',
                    borderLeft: collapsed ? 'none' : `3px solid ${isActive ? 'var(--accent-primary)' : 'transparent'}`,
                    color: isActive ? 'var(--accent-primary)' : 'var(--text-tertiary)',
                    cursor: 'pointer',
                    transition: 'background 0.15s ease, color 0.15s ease',
                  }}
                >
                  <Icon size={17} style={{ flexShrink: 0 }} />
                  <AnimatePresence>
                    {!collapsed && (
                      <motion.span
                        initial={{ opacity: 0, width: 0 }}
                        animate={{ opacity: 1, width: 'auto' }}
                        exit={{ opacity: 0, width: 0 }}
                        transition={{ duration: 0.18 }}
                        style={{
                          fontSize: 13, fontWeight: isActive ? 600 : 400,
                          whiteSpace: 'nowrap', overflow: 'hidden',
                        }}
                      >
                        {label}
                      </motion.span>
                    )}
                  </AnimatePresence>
                  {isActive && !collapsed && (
                    <motion.div
                      initial={{ scale: 0 }} animate={{ scale: 1 }}
                      style={{
                        marginLeft: 'auto', width: 5, height: 5, borderRadius: '50%',
                        background: 'var(--accent-primary)',
                        boxShadow: '0 0 8px var(--accent-primary)',
                        flexShrink: 0,
                      }}
                    />
                  )}
                </motion.div>
              )}
            </NavLink>
          ))}

          {/* Divider */}
          {!collapsed && (
            <div style={{ margin: '12px 4px', height: 1, background: 'var(--border-subtle)' }} />
          )}

          {/* Bottom nav items */}
          {BOTTOM_NAV.map(({ to, icon: Icon, label }) => (
            <NavLink key={to} to={to} style={{ textDecoration: 'none' }}>
              {({ isActive }) => (
                <motion.div
                  whileHover={{ x: collapsed ? 0 : 3 }}
                  whileTap={{ scale: 0.97 }}
                  style={{
                    display: 'flex', alignItems: 'center', gap: 10,
                    padding: collapsed ? '11px' : '11px 14px',
                    borderRadius: 'var(--radius-md)',
                    justifyContent: collapsed ? 'center' : 'flex-start',
                    color: isActive ? 'var(--accent-primary)' : 'var(--text-tertiary)',
                    background: isActive ? 'rgba(79,127,255,0.08)' : 'transparent',
                    cursor: 'pointer',
                    transition: 'background 0.15s ease, color 0.15s ease',
                  }}
                >
                  <Icon size={16} style={{ flexShrink: 0 }} />
                  <AnimatePresence>
                    {!collapsed && (
                      <motion.span
                        initial={{ opacity: 0, width: 0 }}
                        animate={{ opacity: 1, width: 'auto' }}
                        exit={{ opacity: 0, width: 0 }}
                        transition={{ duration: 0.18 }}
                        style={{ fontSize: 13, fontWeight: 400, whiteSpace: 'nowrap', overflow: 'hidden' }}
                      >
                        {label}
                      </motion.span>
                    )}
                  </AnimatePresence>
                </motion.div>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Footer */}
        <div style={{
          padding: collapsed ? '14px 8px' : '14px',
          borderTop: '1px solid var(--border-subtle)',
          background: 'var(--bg-tertiary)',
          display: 'flex', flexDirection: 'column', gap: 6,
        }}>
          {/* Status */}
          <div style={{
            display: 'flex', alignItems: 'center',
            justifyContent: collapsed ? 'center' : 'flex-start',
            gap: 7, padding: collapsed ? '7px' : '7px 10px',
            background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-subtle)',
          }}>
            <div style={{
              width: 7, height: 7, borderRadius: '50%',
              background: 'var(--success)',
              boxShadow: '0 0 8px var(--success)',
              flexShrink: 0,
            }} />
            <AnimatePresence>
              {!collapsed && (
                <motion.span
                  initial={{ opacity: 0, width: 0 }}
                  animate={{ opacity: 1, width: 'auto' }}
                  exit={{ opacity: 0, width: 0 }}
                  style={{ fontSize: 11, color: 'var(--text-secondary)', whiteSpace: 'nowrap', overflow: 'hidden' }}
                >
                  System Online
                </motion.span>
              )}
            </AnimatePresence>
          </div>

          {/* Model */}
          <div style={{
            display: 'flex', alignItems: 'center',
            justifyContent: collapsed ? 'center' : 'flex-start',
            gap: 7, padding: collapsed ? '7px' : '7px 10px',
          }}>
            <Cpu size={13} style={{ color: 'var(--accent-primary)', flexShrink: 0 }} />
            <AnimatePresence>
              {!collapsed && (
                <motion.div
                  initial={{ opacity: 0, width: 0 }}
                  animate={{ opacity: 1, width: 'auto' }}
                  exit={{ opacity: 0, width: 0 }}
                  style={{ overflow: 'hidden', whiteSpace: 'nowrap' }}
                >
                  <div style={{ fontSize: 10, color: 'var(--text-secondary)', fontFamily: 'DM Mono, monospace' }}>
                    arcee-ai/trinity-large
                  </div>
                  <div style={{ fontSize: 9, color: 'var(--text-tertiary)', marginTop: 1 }}>
                    <span style={{ color: 'var(--success)' }}>●</span> OpenRouter
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </motion.aside>

      {/* ── Main content ──────────────────────────────────────────── */}
      <main style={{ flex: 1, minWidth: 0, overflowY: 'auto', background: 'var(--bg-primary)' }}>
        <AnimatePresence mode="wait">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -14 }}
            transition={{ duration: 0.25, ease: [0.4, 0, 0.2, 1] }}
          >
            <div style={{ maxWidth: 1400, margin: '0 auto', padding: '28px 24px' }}>
              {children}
            </div>
          </motion.div>
        </AnimatePresence>
      </main>

    </div>
  )
}