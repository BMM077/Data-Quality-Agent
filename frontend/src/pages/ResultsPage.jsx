import { useEffect, useState, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { analyzeApi } from '../utils/api.js'
import { motion, AnimatePresence } from 'framer-motion'
import {
  CheckCircle2, XCircle, Loader2, ArrowLeft,
  Download, AlertTriangle, Shield, ChevronDown, RefreshCw
} from 'lucide-react'

const SEV_ORDER = { critical: 0, high: 1, medium: 2, low: 3 }

function AISummary({ text }) {
  if (!text) return null

  // Split on newlines, numbered lines (1. 2. 3.), bullet chars (• - *), or sentences ending with period
  const raw = text
    .split(/\n|(?<=\.)\s+(?=[A-Z•\-\*\d])|(?:^|\n)\s*[-•*]\s*/m)
    .map(s => s.replace(/^[\d]+[.)]\s*/, '').replace(/^[-•*]\s*/, '').trim())
    .filter(s => s.length > 8)   // drop empty / too-short fragments

  // If we only got 1 chunk (AI returned a solid paragraph), split on ". " boundaries
  const points = raw.length > 1
    ? raw
    : text.match(/[^.!?]+[.!?]+/g)?.map(s => s.trim()).filter(s => s.length > 10) ?? [text]

  // Classify each point for a subtle left-border colour
  const classify = (s) => {
    const l = s.toLowerCase()
    if (/critical|urgent|immediate|severe/.test(l))  return { color: '#DC2626', bg: 'rgba(220,38,38,0.05)'  }
    if (/high|significant|major/.test(l))            return { color: '#D97706', bg: 'rgba(217,119,6,0.05)'  }
    if (/recommend|suggest|should|action/.test(l))   return { color: '#2563EB', bg: 'rgba(37,99,235,0.05)'  }
    if (/clean|pass|no violation|good/.test(l))      return { color: '#16A34A', bg: 'rgba(22,163,74,0.05)'  }
    return { color: '#6B7585', bg: 'rgba(107,117,133,0.04)' }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <p style={{
        fontSize: 10, fontWeight: 600, letterSpacing: '0.08em',
        textTransform: 'uppercase', color: 'var(--text-tertiary)',
        margin: '0 0 4px',
      }}>
        AI Summary
      </p>
      {points.map((point, i) => {
        const { color, bg } = classify(point)
        return (
          <div key={i} style={{
            display: 'flex', alignItems: 'flex-start', gap: 10,
            padding: '8px 12px', borderRadius: 8,
            background: bg, borderLeft: `3px solid ${color}`,
          }}>
            <span style={{
              flexShrink: 0, marginTop: 3,
              width: 5, height: 5, borderRadius: '50%',
              background: color, display: 'inline-block',
            }} />
            <p style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0 }}>
              {point}
            </p>
          </div>
        )
      })}
    </div>
  )
}
const SEV = {
  critical: { color: '#F43F5E', bg: 'rgba(244,63,94,0.08)', border: 'rgba(244,63,94,0.18)', dot: '#F43F5E' },
  high:     { color: '#FB923C', bg: 'rgba(251,146,60,0.08)', border: 'rgba(251,146,60,0.18)', dot: '#FB923C' },
  medium:   { color: '#FBBF24', bg: 'rgba(251,191,36,0.08)', border: 'rgba(251,191,36,0.18)', dot: '#FBBF24' },
  low:      { color: '#60A5FA', bg: 'rgba(96,165,250,0.08)', border: 'rgba(96,165,250,0.18)', dot: '#60A5FA' },
}

function ViolationRow({ v, expanded, onToggle }) {
  const s = SEV[v.severity] || SEV.low
  return (
    <>
      <tr
        onClick={onToggle}
        style={{ borderTop: '1px solid var(--border-subtle)', cursor: 'pointer', transition: 'background 0.12s' }}
        onMouseEnter={e => e.currentTarget.style.background = 'rgba(255,255,255,0.02)'}
        onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
      >
        <td style={{ padding: '11px 16px', fontFamily: 'DM Mono, monospace', fontSize: 11, color: 'var(--text-tertiary)' }}>
          {v.row_index >= 0 ? v.row_index + 2 : '—'}
        </td>
        <td style={{ padding: '11px 16px' }}>
          <span style={{
            display: 'inline-flex', alignItems: 'center', gap: 5,
            padding: '3px 9px', borderRadius: 20,
            fontSize: 10, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase',
            color: s.color, background: s.bg, border: `1px solid ${s.border}`,
          }}>
            <span style={{ width: 5, height: 5, borderRadius: '50%', background: s.dot, display: 'inline-block' }} />
            {v.severity}
          </span>
        </td>
        <td style={{ padding: '11px 16px', maxWidth: 180 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Shield size={12} style={{ color: 'var(--text-tertiary)', flexShrink: 0 }} />
            <span style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {v.rule_name}
            </span>
          </div>
        </td>
        <td style={{ padding: '11px 16px', fontSize: 12, color: 'var(--text-secondary)', maxWidth: 340 }}>
          <span style={{ display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: expanded ? 'normal' : 'nowrap', lineHeight: 1.5 }}>
            {v.message}
          </span>
        </td>
        <td style={{ padding: '11px 16px' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {v.affected_columns?.slice(0, 3).map(c => (
              <span key={c} style={{
                padding: '2px 7px', borderRadius: 4, fontSize: 10,
                fontFamily: 'DM Mono, monospace',
                background: 'var(--bg-elevated)', border: '1px solid var(--border-subtle)',
                color: 'var(--text-tertiary)',
              }}>{c}</span>
            ))}
            {v.affected_columns?.length > 3 && (
              <span style={{ fontSize: 10, color: 'var(--text-disabled)' }}>+{v.affected_columns.length - 3}</span>
            )}
          </div>
        </td>
        <td style={{ padding: '11px 16px', textAlign: 'right' }}>
          <ChevronDown size={13} style={{
            color: 'var(--text-tertiary)',
            transform: expanded ? 'rotate(180deg)' : 'rotate(0)',
            transition: 'transform 0.2s', display: 'inline-block',
          }} />
        </td>
      </tr>
      {expanded && v.actual_values && Object.keys(v.actual_values).length > 0 && (
        <tr style={{ background: 'var(--bg-elevated)' }}>
          <td colSpan={6} style={{ padding: '10px 16px 12px 40px' }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
              {Object.entries(v.actual_values).map(([k, val]) => (
                <div key={k} style={{ fontSize: 11 }}>
                  <span style={{ color: 'var(--text-tertiary)' }}>{k}: </span>
                  <code style={{
                    fontFamily: 'DM Mono, monospace', fontSize: 10,
                    padding: '2px 6px', borderRadius: 4,
                    background: 'var(--bg-primary)', border: '1px solid var(--border-subtle)',
                    color: '#38BDF8',
                  }}>{String(val)}</code>
                </div>
              ))}
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

export default function ResultsPage() {
  const { jobId }  = useParams()
  const nav        = useNavigate()
  const [job, setJob]       = useState(null)
  const [filter, setFilter] = useState('all')
  const [expanded, setExpanded] = useState(null)
  const intervalRef = useRef(null)

  useEffect(() => {
    let alive = true
    const poll = async () => {
      try {
        const data = await analyzeApi.jobStatus(jobId)
        if (!alive) return
        setJob(data)
        if (data.status === 'completed' || data.status === 'failed') {
          clearInterval(intervalRef.current)
          intervalRef.current = null
        }
      } catch {
        clearInterval(intervalRef.current)
        intervalRef.current = null
      }
    }
    poll()
    intervalRef.current = setInterval(poll, 2000)
    return () => { alive = false; clearInterval(intervalRef.current) }
  }, [jobId])

  const downloadExcel = () => {
    const b64 = job?.result?.output_excel_b64 || job?.output_excel_b64
    if (!b64) return
    const bytes = atob(b64)
    const arr   = new Uint8Array(bytes.length)
    for (let i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i)
    const url = URL.createObjectURL(new Blob([arr], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
    const a = document.createElement('a')
    a.href = url; a.download = `logidq_${jobId.slice(0, 8)}.xlsx`
    a.click(); URL.revokeObjectURL(url)
  }

  if (!job) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '60vh', gap: 10, color: 'var(--text-tertiary)', fontSize: 14 }}>
      <Loader2 size={18} style={{ animation: 'spin 1s linear infinite' }} /> Loading…
      <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
    </div>
  )

  const result     = job.result || {}
  const summary    = result.summary || {}
  const violations = result.violations || []
  const bySev      = result.violations_by_severity || {}

  const filtered = [...(filter === 'all' ? violations : violations.filter(v => v.severity === filter))]
    .sort((a, b) => (SEV_ORDER[a.severity] ?? 9) - (SEV_ORDER[b.severity] ?? 9))

  const sevCounts = ['critical','high','medium','low']
    .map(s => ({ s, count: violations.filter(v => v.severity === s).length }))
    .filter(x => x.count > 0)

  const healthScore  = summary.health_score
  const healthColor  = healthScore >= 85 ? '#22C55E' : healthScore >= 65 ? '#FBBF24' : '#F43F5E'
  const hasExcel     = !!(result.output_excel_b64 || job?.output_excel_b64)

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto', padding: '32px 24px' }}>

      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 28 }}>
        <button onClick={() => nav('/')} style={{
          display: 'flex', alignItems: 'center', gap: 6,
          padding: '7px 12px', borderRadius: 8, cursor: 'pointer',
          background: 'var(--bg-tertiary)', border: '1px solid var(--border-light)',
          color: 'var(--text-secondary)', fontSize: 12, fontWeight: 500,
          transition: 'border-color 0.15s',
        }}
          onMouseEnter={e => e.currentTarget.style.borderColor = 'var(--border-medium)'}
          onMouseLeave={e => e.currentTarget.style.borderColor = 'var(--border-light)'}
        >
          <ArrowLeft size={13} /> Back
        </button>
        <div>
          <h1 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '-0.02em', margin: 0 }}>
            Analysis Results
          </h1>
          <p style={{ fontSize: 11, fontFamily: 'DM Mono, monospace', color: 'var(--text-tertiary)', marginTop: 2 }}>
            {jobId.slice(0, 16).toUpperCase()}
          </p>
        </div>
      </div>

      {/* Running / failed banner */}
      <AnimatePresence>
        {job.status !== 'completed' && (
          <motion.div
            initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
            style={{
              background: 'var(--bg-tertiary)', border: `1px solid ${job.status === 'failed' ? 'rgba(244,63,94,0.25)' : 'var(--border-light)'}`,
              borderRadius: 12, padding: '16px 20px', marginBottom: 24,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              {job.status === 'failed'
                ? <XCircle size={16} style={{ color: '#F43F5E' }} />
                : <Loader2 size={16} style={{ color: 'var(--accent-primary)', animation: 'spin 1s linear infinite' }} />
              }
              <span style={{ fontSize: 13, fontWeight: 600, color: job.status === 'failed' ? '#F43F5E' : 'var(--text-primary)' }}>
                {job.status === 'failed' ? 'Analysis Failed' : job.message || 'Processing…'}
              </span>
              <span style={{ marginLeft: 'auto', fontSize: 11, fontFamily: 'DM Mono, monospace', color: 'var(--accent-primary)' }}>
                {job.status !== 'failed' && `${job.progress || 0}%`}
              </span>
            </div>
            {job.status !== 'failed' && (
              <div style={{ marginTop: 10, height: 3, background: 'var(--bg-elevated)', borderRadius: 2, overflow: 'hidden' }}>
                <motion.div
                  animate={{ width: `${job.progress || 0}%` }}
                  transition={{ duration: 0.5 }}
                  style={{ height: '100%', background: 'var(--accent-gradient)', borderRadius: 2 }}
                />
              </div>
            )}
            {job.status === 'failed' && job.error && (
              <p style={{ fontSize: 12, color: 'rgba(244,63,94,0.7)', marginTop: 6 }}>{job.error}</p>
            )}
            <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Completed results */}
      <AnimatePresence>
        {job.status === 'completed' && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>

            {/* 3 metrics */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 12 }}>
              {[
                {
                  label: 'Health Score',
                  value: healthScore != null ? `${Math.round(healthScore)}%` : '—',
                  color: healthColor,
                  sub: healthScore >= 85 ? 'Passing threshold' : 'Below threshold',
                },
                {
                  label: 'Violations',
                  value: (summary.total_violations ?? violations.length).toLocaleString(),
                  color: (summary.total_violations || violations.length) > 0 ? '#F43F5E' : '#22C55E',
                  sub: `${summary.critical_count ?? bySev.critical ?? 0} critical`,
                },
                {
                  label: 'Rows Scanned',
                  value: (summary.total_rows ?? result.total_rows ?? '—').toLocaleString?.() ?? '—',
                  color: 'var(--text-primary)',
                  sub: `${(summary.clean_rows ?? 0).toLocaleString()} clean`,
                },
              ].map(({ label, value, color, sub }) => (
                <div key={label} style={{
                  background: 'var(--bg-tertiary)', border: '1px solid var(--border-light)',
                  borderRadius: 12, padding: '16px 18px',
                }}>
                  <p style={{ fontSize: 10, fontWeight: 600, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'var(--text-tertiary)', margin: '0 0 6px' }}>{label}</p>
                  <p style={{ fontSize: 28, fontWeight: 700, color, letterSpacing: '-0.02em', lineHeight: 1, margin: '0 0 4px' }}>{value}</p>
                  <p style={{ fontSize: 11, color: 'var(--text-tertiary)', margin: 0 }}>{sub}</p>
                </div>
              ))}
            </div>

            {/* Summary + download */}
            {(summary.ai_summary || summary.executive || hasExcel) && (
              <div style={{
                background: 'var(--bg-tertiary)', border: '1px solid var(--border-light)',
                borderRadius: 12, padding: '16px 18px',
                display: 'flex', alignItems: 'flex-start', gap: 14,
              }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                  {(summary.executive || summary.ai_summary) && (
                    <AISummary text={summary.executive || summary.ai_summary} />
                  )}
                </div>
                {hasExcel && (
                  <button onClick={downloadExcel} style={{
                    flexShrink: 0, display: 'flex', alignItems: 'center', gap: 7,
                    padding: '8px 14px', borderRadius: 8, border: 'none',
                    background: 'var(--accent-gradient)', color: 'white',
                    fontSize: 12, fontWeight: 600, cursor: 'pointer',
                    boxShadow: '0 4px 12px -4px rgba(79,127,255,0.5)',
                    whiteSpace: 'nowrap',
                  }}>
                    <Download size={13} /> Download Report
                  </button>
                )}
              </div>
            )}

            {/* Violations */}
            {violations.length > 0 ? (
              <div style={{
                background: 'var(--bg-tertiary)', border: '1px solid var(--border-light)',
                borderRadius: 12, overflow: 'hidden',
              }}>
                {/* Toolbar */}
                <div style={{
                  display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                  padding: '12px 16px', background: 'var(--bg-elevated)',
                  borderBottom: '1px solid var(--border-subtle)',
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <AlertTriangle size={13} style={{ color: 'var(--warning)' }} />
                    <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>Violations</span>
                    <span style={{
                      fontSize: 11, padding: '2px 7px', borderRadius: 10,
                      background: 'var(--bg-primary)', border: '1px solid var(--border-medium)',
                      color: 'var(--text-tertiary)',
                    }}>{filtered.length}</span>
                  </div>
                  <div style={{ display: 'flex', gap: 4 }}>
                    {[
                      { key: 'all', label: 'All', count: violations.length },
                      ...sevCounts.map(({ s, count }) => ({ key: s, label: s, count })),
                    ].map(({ key, label, count }) => {
                      const active = filter === key
                      const cfg    = SEV[key]
                      return (
                        <button key={key} onClick={() => setFilter(key)} style={{
                          padding: '3px 10px', borderRadius: 6, fontSize: 11, fontWeight: 500,
                          cursor: 'pointer', textTransform: 'capitalize',
                          background: active ? (cfg ? cfg.bg : 'rgba(79,127,255,0.1)') : 'transparent',
                          color: active ? (cfg ? cfg.color : '#4F7FFF') : 'var(--text-tertiary)',
                          border: active ? `1px solid ${cfg ? cfg.border : 'rgba(79,127,255,0.2)'}` : '1px solid transparent',
                          transition: 'all 0.15s',
                        }}>
                          {label} · {count}
                        </button>
                      )
                    })}
                  </div>
                </div>

                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr style={{ background: 'var(--bg-primary)' }}>
                        {['Row', 'Severity', 'Rule', 'Message', 'Columns', ''].map((h, i) => (
                          <th key={i} style={{
                            padding: '10px 16px', textAlign: 'left',
                            fontSize: 10, fontWeight: 600, letterSpacing: '0.08em',
                            textTransform: 'uppercase', color: 'var(--text-tertiary)',
                            borderBottom: '1px solid var(--border-subtle)', whiteSpace: 'nowrap',
                          }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.map((v, i) => (
                        <ViolationRow
                          key={i} v={v}
                          expanded={expanded === i}
                          onToggle={() => setExpanded(expanded === i ? null : i)}
                        />
                      ))}
                    </tbody>
                  </table>
                </div>

                <div style={{
                  padding: '10px 16px', borderTop: '1px solid var(--border-subtle)',
                  background: 'var(--bg-elevated)',
                  display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                }}>
                  <span style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
                    {filtered.length} of {violations.length} violations
                  </span>
                  {filter !== 'all' && (
                    <button onClick={() => setFilter('all')} style={{
                      background: 'none', border: 'none', cursor: 'pointer',
                      fontSize: 11, color: 'var(--accent-primary)',
                      display: 'flex', alignItems: 'center', gap: 4,
                    }}>
                      <RefreshCw size={10} /> Clear filter
                    </button>
                  )}
                </div>
              </div>
            ) : (
              <div style={{ textAlign: 'center', padding: '48px 0' }}>
                <div style={{
                  display: 'inline-flex', padding: 16, borderRadius: 14, marginBottom: 12,
                  background: 'rgba(34,197,94,0.08)', border: '1px solid rgba(34,197,94,0.2)',
                }}>
                  <CheckCircle2 size={28} style={{ color: '#22C55E' }} />
                </div>
                <p style={{ fontWeight: 600, fontSize: 15, color: 'var(--text-primary)', marginBottom: 4 }}>All Clear</p>
                <p style={{ fontSize: 13, color: 'var(--text-tertiary)' }}>No violations found across all active rules.</p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}