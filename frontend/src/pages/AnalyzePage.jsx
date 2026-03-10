import { useState, useCallback, useRef, useEffect } from 'react'
import { useDropzone } from 'react-dropzone'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send, Paperclip, X, FileSpreadsheet, Loader2,
  CheckCircle, AlertTriangle, Download, ChevronDown,
  Shield, RefreshCw
} from 'lucide-react'
import toast from 'react-hot-toast'
import { analyzeApi } from '../utils/api'

// ── Severity config ────────────────────────────────────────────────────────
const SEV = {
  critical: { color: '#DC2626', bg: 'rgba(220,38,38,0.08)',  border: 'rgba(220,38,38,0.20)',  dot: '#DC2626' },
  high:     { color: '#D97706', bg: 'rgba(217,119,6,0.08)',  border: 'rgba(217,119,6,0.20)',  dot: '#D97706' },
  medium:   { color: '#B45309', bg: 'rgba(180,83,9,0.07)',   border: 'rgba(180,83,9,0.18)',   dot: '#B45309' },
  low:      { color: '#2563EB', bg: 'rgba(37,99,235,0.07)',  border: 'rgba(37,99,235,0.18)',  dot: '#2563EB' },
}

// ── Violation row ──────────────────────────────────────────────────────────
function ViolationRow({ v, expanded, onToggle }) {
  const s = SEV[v.severity] || SEV.low
  return (
    <>
      <tr
        onClick={onToggle}
        style={{ borderTop: '1px solid var(--border-subtle)', cursor: 'pointer' }}
        onMouseEnter={e => e.currentTarget.style.background = '#F8F9FB'}
        onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
      >
        <td style={{ padding: '11px 16px', fontFamily: 'DM Mono, monospace', fontSize: 11, color: 'var(--text-tertiary)', whiteSpace: 'nowrap' }}>
          {v.row_index >= 0 ? `#${v.row_index + 2}` : '—'}
        </td>
        <td style={{ padding: '11px 16px', whiteSpace: 'nowrap' }}>
          <span style={{
            display: 'inline-flex', alignItems: 'center', gap: 5,
            padding: '3px 9px', borderRadius: 20,
            fontSize: 10, fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase',
            color: s.color, background: s.bg, border: `1px solid ${s.border}`,
          }}>
            <span style={{ width: 5, height: 5, borderRadius: '50%', background: s.dot, flexShrink: 0 }} />
            {v.severity}
          </span>
        </td>
        <td style={{ padding: '11px 16px', maxWidth: 200 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Shield size={12} style={{ color: 'var(--text-tertiary)', flexShrink: 0 }} />
            <span style={{
              fontSize: 13, fontWeight: 500, color: 'var(--text-primary)',
              overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            }}>{v.rule_name}</span>
          </div>
        </td>
        <td style={{ padding: '11px 16px', maxWidth: 300 }}>
          <span style={{
            display: 'block', fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5,
            overflow: 'hidden', textOverflow: 'ellipsis',
            whiteSpace: expanded ? 'normal' : 'nowrap',
          }}>{v.message}</span>
        </td>
        <td style={{ padding: '11px 16px' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {v.affected_columns?.slice(0, 3).map(c => (
              <span key={c} style={{
                padding: '2px 7px', borderRadius: 4, fontSize: 10,
                fontFamily: 'DM Mono, monospace',
                background: '#F0F2F7', border: '1px solid var(--border-light)',
                color: 'var(--text-tertiary)',
              }}>{c}</span>
            ))}
            {v.affected_columns?.length > 3 && (
              <span style={{ fontSize: 10, color: 'var(--text-disabled)' }}>
                +{v.affected_columns.length - 3}
              </span>
            )}
          </div>
        </td>
        <td style={{ padding: '11px 16px', textAlign: 'right', width: 32 }}>
          <ChevronDown size={13} style={{
            color: 'var(--text-tertiary)',
            display: 'inline-block',
            transform: expanded ? 'rotate(180deg)' : 'rotate(0deg)',
            transition: 'transform 0.2s ease',
          }} />
        </td>
      </tr>
      {expanded && v.actual_values && Object.keys(v.actual_values).length > 0 && (
        <tr style={{ background: '#F8F9FB', borderTop: '1px solid var(--border-subtle)' }}>
          <td colSpan={6} style={{ padding: '10px 16px 12px 44px' }}>
            <p style={{ fontSize: 10, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-tertiary)', marginBottom: 6 }}>
              Actual Values
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
              {Object.entries(v.actual_values).map(([k, val]) => (
                <div key={k} style={{ fontSize: 11 }}>
                  <span style={{ color: 'var(--text-tertiary)' }}>{k}: </span>
                  <code style={{
                    fontFamily: 'DM Mono, monospace', fontSize: 10,
                    padding: '2px 7px', borderRadius: 4,
                    background: '#FFFFFF', border: '1px solid var(--border-light)',
                    color: '#0891B2',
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

// ── Results panel ──────────────────────────────────────────────────────────
function ResultsPanel({ job, onDownload }) {
  const [expanded, setExpanded] = useState(null)
  const [sevFilter, setSevFilter] = useState('all')

  const result     = job?.result || job || {}
  const summary    = result.summary || {}
  const violations = result.violations || []
  const filtered   = sevFilter === 'all'
    ? violations
    : violations.filter(v => v.severity === sevFilter)

  const sevCounts = ['critical', 'high', 'medium', 'low']
    .map(s => ({ s, count: violations.filter(v => v.severity === s).length }))
    .filter(x => x.count > 0)

  const hasExcel     = !!(result.output_excel_b64 || job?.output_excel_b64)
  const healthScore  = summary.health_score
  const healthColor  = healthScore >= 85 ? '#16A34A' : healthScore >= 65 ? '#D97706' : '#DC2626'

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
      style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>

      {/* 3 metrics */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 10 }}>
        {[
          {
            label: 'Health Score',
            value: healthScore != null ? `${Math.round(healthScore)}%` : '—',
            color: healthColor,
            sub: healthScore >= 85 ? 'Passing' : 'Needs attention',
          },
          {
            label: 'Violations',
            value: (summary.total_violations ?? violations.length).toLocaleString(),
            color: (summary.total_violations || violations.length) > 0 ? '#DC2626' : '#16A34A',
            sub: `${summary.critical_count ?? 0} critical`,
          },
          {
            label: 'Rows Scanned',
            value: (summary.total_rows ?? result.total_rows ?? '—').toLocaleString?.() ?? '—',
            color: 'var(--text-primary)',
            sub: `${(summary.clean_rows ?? 0).toLocaleString()} clean`,
          },
        ].map(({ label, value, color, sub }) => (
          <div key={label} style={{
            background: '#FFFFFF', border: '1px solid var(--border-light)',
            borderRadius: 10, padding: '14px 16px',
            boxShadow: '0 1px 4px rgba(0,0,0,0.05)',
          }}>
            <p style={{ fontSize: 10, fontWeight: 600, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'var(--text-tertiary)', margin: '0 0 6px' }}>
              {label}
            </p>
            <p style={{ fontSize: 24, fontWeight: 700, color, letterSpacing: '-0.02em', lineHeight: 1, margin: '0 0 4px' }}>
              {value}
            </p>
            <p style={{ fontSize: 11, color: 'var(--text-tertiary)', margin: 0 }}>{sub}</p>
          </div>
        ))}
      </div>

      {/* AI summary + download */}
      {(summary.ai_summary || hasExcel) && (
        <div style={{
          background: '#FFFFFF', border: '1px solid var(--border-light)',
          borderRadius: 10, padding: '14px 16px',
          display: 'flex', alignItems: 'flex-start', gap: 14,
          boxShadow: '0 1px 4px rgba(0,0,0,0.05)',
        }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            {summary.ai_summary && (
              <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.65, margin: 0 }}>
                {summary.ai_summary}
              </p>
            )}
          </div>
          {hasExcel && (
            <button onClick={onDownload} style={{
              flexShrink: 0, display: 'flex', alignItems: 'center', gap: 7,
              padding: '8px 14px', borderRadius: 8, border: 'none',
              background: 'linear-gradient(135deg, #2563EB, #7C3AED)',
              color: '#FFFFFF', fontSize: 12, fontWeight: 600, cursor: 'pointer',
              boxShadow: '0 3px 10px -2px rgba(37,99,235,0.4)', whiteSpace: 'nowrap',
            }}>
              <Download size={13} /> Download Report
            </button>
          )}
        </div>
      )}

      {/* Violations table */}
      {violations.length > 0 && (
        <div style={{
          background: '#FFFFFF', border: '1px solid var(--border-light)',
          borderRadius: 10, overflow: 'hidden',
          boxShadow: '0 1px 4px rgba(0,0,0,0.05)',
        }}>
          {/* Toolbar */}
          <div style={{
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            padding: '10px 14px', background: '#F5F7FA',
            borderBottom: '1px solid var(--border-subtle)',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <AlertTriangle size={13} style={{ color: '#D97706' }} />
              <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>Violations</span>
              <span style={{
                fontSize: 11, padding: '1px 7px', borderRadius: 10,
                background: '#FFFFFF', border: '1px solid var(--border-medium)',
                color: 'var(--text-tertiary)',
              }}>{filtered.length}</span>
            </div>
            <div style={{ display: 'flex', gap: 3 }}>
              {[
                { key: 'all', label: 'All', count: violations.length },
                ...sevCounts.map(({ s, count }) => ({ key: s, label: s, count })),
              ].map(({ key, label, count }) => {
                const active = sevFilter === key
                const cfg    = SEV[key]
                return (
                  <button key={key} onClick={() => setSevFilter(key)} style={{
                    padding: '3px 9px', borderRadius: 5, fontSize: 11, fontWeight: 500,
                    cursor: 'pointer', textTransform: 'capitalize', transition: 'all 0.15s',
                    background: active ? (cfg ? cfg.bg : 'rgba(37,99,235,0.08)') : 'transparent',
                    color:      active ? (cfg ? cfg.color : '#2563EB') : 'var(--text-tertiary)',
                    border:     active ? `1px solid ${cfg ? cfg.border : 'rgba(37,99,235,0.2)'}` : '1px solid transparent',
                  }}>
                    {label} · {count}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Table */}
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#F5F7FA' }}>
                  {['Row', 'Severity', 'Rule', 'Message', 'Columns', ''].map((h, i) => (
                    <th key={i} style={{
                      padding: '9px 16px', textAlign: 'left',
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

          {/* Footer */}
          <div style={{
            padding: '9px 14px', borderTop: '1px solid var(--border-subtle)',
            background: '#F5F7FA',
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          }}>
            <span style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
              {filtered.length} of {violations.length} violations
            </span>
            {sevFilter !== 'all' && (
              <button onClick={() => setSevFilter('all')} style={{
                background: 'none', border: 'none', cursor: 'pointer', padding: 0,
                fontSize: 11, color: 'var(--accent-primary)',
                display: 'flex', alignItems: 'center', gap: 4,
              }}>
                <RefreshCw size={10} /> Clear filter
              </button>
            )}
          </div>
        </div>
      )}

      {/* All clear */}
      {violations.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0' }}>
          <div style={{
            display: 'inline-flex', padding: 14, borderRadius: 14, marginBottom: 10,
            background: 'rgba(22,163,74,0.08)', border: '1px solid rgba(22,163,74,0.2)',
          }}>
            <CheckCircle size={26} style={{ color: '#16A34A' }} />
          </div>
          <p style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)', marginBottom: 3 }}>All checks passed</p>
          <p style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>No violations found in this dataset.</p>
        </div>
      )}
    </motion.div>
  )
}

// ── Main page ──────────────────────────────────────────────────────────────
export default function AnalyzePage() {
  const [messages, setMessages]         = useState([])
  const [input, setInput]               = useState('')
  const [attachedFile, setAttachedFile] = useState(null)
  const [job, setJob]                   = useState(null)
  const [polling, setPolling]           = useState(false)
  const [composerFocused, setComposerFocused] = useState(false)

  const pollRef   = useRef(null)
  const bottomRef = useRef(null)
  const shownRef  = useRef(new Set())
  const textareaRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, job])

  const stopPolling = () => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
    setPolling(false)
  }

  useEffect(() => () => stopPolling(), [])

  const addMessage = (role, text, extra = {}) =>
    setMessages(m => [...m, { role, text, id: Date.now() + Math.random(), ...extra }])

  const startPolling = (jobId) => {
    setPolling(true)
    pollRef.current = setInterval(async () => {
      try {
        const data = await analyzeApi.jobStatus(jobId)
        setJob(data)
        if (data.status === 'completed' || data.status === 'failed') {
          stopPolling()
          if (!shownRef.current.has(jobId)) {
            shownRef.current.add(jobId)
            const vcount = data?.result?.summary?.total_violations ?? 0
            if (data.status === 'completed') {
              addMessage('assistant',
                `Analysis complete — found ${vcount} violation${vcount !== 1 ? 's' : ''} across ${data?.result?.summary?.total_rows ?? '?'} rows.`)
            } else {
              addMessage('assistant', `Analysis failed: ${data.error || 'Unknown error.'}`)
            }
          }
        }
      } catch {
        stopPolling()
        toast.error('Connection lost.')
      }
    }, 1800)
  }

  const submitPrompt = async (text, file) => {
    if (!text.trim() && !file) return
    addMessage('user', text || `Uploading ${file.name}…`, { file: file?.name || null })
    setInput('')
    setAttachedFile(null)
    setJob(null)
    // reset textarea height
    if (textareaRef.current) { textareaRef.current.style.height = 'auto' }

    addMessage('assistant', '', { loading: true, id: 'loading' })

    try {
      const res = file ? await analyzeApi.upload(file) : await analyzeApi.byPrompt(text)
      setMessages(m => m.filter(x => x.id !== 'loading'))
      addMessage('assistant', `Job ${res.job_id.slice(0, 8)} started — running validation rules…`)
      setJob({ job_id: res.job_id, status: 'pending', progress: 0, message: 'Initializing…' })
      startPolling(res.job_id)
    } catch (e) {
      setMessages(m => m.filter(x => x.id !== 'loading'))
      addMessage('assistant', `Failed to start: ${e.message || 'Unknown error.'}`)
    }
  }

  const handleSend = () => submitPrompt(input, attachedFile)

  const onDrop = useCallback((files) => {
    if (files[0]) setAttachedFile(files[0])
  }, [])

  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    onDrop, noClick: true, noKeyboard: true,
    accept: {
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
      'application/vnd.ms-excel': ['.xls'],
      'text/csv': ['.csv'],
    },
    multiple: false,
  })

  const downloadExcel = () => {
    const result = job?.result || job || {}
    const b64 = result.output_excel_b64 || job?.output_excel_b64
    if (!b64) return toast.error('No report available')
    const a = document.createElement('a')
    a.href = `data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,${b64}`
    a.download = `dq_report_${job.job_id.slice(0, 8)}.xlsx`
    a.click()
    toast.success('Downloaded')
  }

  const isRunning = job && (job.status === 'pending' || job.status === 'running')
  const isDone    = job?.status === 'completed'

  return (
    <div
      {...getRootProps()}
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: 'calc(100vh - 60px)',
        overflow: 'hidden',
        position: 'relative',
        outline: 'none',
        background: 'var(--bg-primary)',
      }}
    >
      <input {...getInputProps()} />

      {/* ── Drag overlay ───────────────────────────────────────────────── */}
      <AnimatePresence>
        {isDragActive && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            style={{
              position: 'absolute', inset: 0, zIndex: 50,
              background: 'rgba(37,99,235,0.04)',
              border: '2px dashed rgba(37,99,235,0.4)',
              borderRadius: 12, margin: 8,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              pointerEvents: 'none',
            }}
          >
            <div style={{ textAlign: 'center' }}>
              <FileSpreadsheet size={32} style={{ color: 'var(--accent-primary)', marginBottom: 10 }} />
              <p style={{ fontSize: 14, fontWeight: 600, color: 'var(--accent-primary)', margin: 0 }}>
                Drop to analyze
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Message thread ─────────────────────────────────────────────── */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '24px 0 12px' }}>
        <div style={{
          maxWidth: 720, margin: '0 auto', padding: '0 24px',
          display: 'flex', flexDirection: 'column', gap: 18,
        }}>

          {/* Empty state */}
          {messages.length === 0 && (
            <motion.div
              initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
              style={{ textAlign: 'center', paddingTop: 64, paddingBottom: 32 }}
            >
              <div style={{
                width: 48, height: 48, borderRadius: 12, margin: '0 auto 16px',
                background: 'linear-gradient(135deg, rgba(37,99,235,0.12), rgba(124,58,237,0.12))',
                border: '1px solid rgba(37,99,235,0.2)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}>
                <FileSpreadsheet size={22} style={{ color: 'var(--accent-primary)' }} />
              </div>
              <h2 style={{
                fontSize: 19, fontWeight: 700, color: 'var(--text-primary)',
                letterSpacing: '-0.02em', margin: '0 0 8px',
              }}>
                LogiDQ Analysis
              </h2>
              <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: '0 auto 24px', maxWidth: 340, lineHeight: 1.6 }}>
                Upload a spreadsheet or describe the dataset you want to validate.
              </p>
              <div style={{ display: 'flex', gap: 8, justifyContent: 'center', flexWrap: 'wrap' }}>
                {[
                  'Validate ETD and CRD gap issues',
                  'Check CLR submission status',
                  'Find missing SCAC codes',
                ].map(q => (
                  <button
                    key={q}
                    onClick={() => { setInput(q); textareaRef.current?.focus() }}
                    style={{
                      padding: '6px 13px', borderRadius: 20, fontSize: 12, fontWeight: 500,
                      background: '#FFFFFF', border: '1px solid var(--border-medium)',
                      color: 'var(--text-secondary)', cursor: 'pointer',
                      transition: 'all 0.15s', boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
                    }}
                    onMouseEnter={e => {
                      e.currentTarget.style.borderColor = 'var(--accent-primary)'
                      e.currentTarget.style.color = 'var(--accent-primary)'
                    }}
                    onMouseLeave={e => {
                      e.currentTarget.style.borderColor = 'var(--border-medium)'
                      e.currentTarget.style.color = 'var(--text-secondary)'
                    }}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </motion.div>
          )}

          {/* Message bubbles */}
          {messages.map((msg) => (
            <motion.div
              key={msg.id}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2 }}
              style={{ display: 'flex', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start', alignItems: 'flex-start', gap: 10 }}
            >
              {/* Assistant avatar */}
              {msg.role === 'assistant' && (
                <div style={{
                  width: 28, height: 28, borderRadius: 8, flexShrink: 0, marginTop: 2,
                  background: 'linear-gradient(135deg, #2563EB, #7C3AED)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  boxShadow: '0 2px 8px rgba(37,99,235,0.25)',
                }}>
                  <span style={{ fontSize: 12, color: '#fff' }}>✦</span>
                </div>
              )}

              {/* Bubble */}
              <div style={{
                maxWidth: msg.role === 'user' ? '70%' : '88%',
                background: msg.role === 'user' ? 'linear-gradient(135deg, rgba(37,99,235,0.1), rgba(124,58,237,0.08))' : '#FFFFFF',
                border: `1px solid ${msg.role === 'user' ? 'rgba(37,99,235,0.18)' : 'var(--border-light)'}`,
                borderRadius: msg.role === 'user' ? '14px 14px 4px 14px' : '4px 14px 14px 14px',
                padding: '10px 14px',
                boxShadow: '0 1px 4px rgba(0,0,0,0.05)',
              }}>
                {msg.loading ? (
                  // Typing dots
                  <div style={{ display: 'flex', gap: 4, alignItems: 'center', height: 18 }}>
                    {[0, 1, 2].map(i => (
                      <span key={i} style={{
                        width: 6, height: 6, borderRadius: '50%',
                        background: 'var(--accent-primary)', display: 'inline-block',
                        animation: `tdot 1.2s ease-in-out ${i * 0.18}s infinite`,
                      }} />
                    ))}
                    <style>{`@keyframes tdot{0%,80%,100%{transform:translateY(0);opacity:.4}40%{transform:translateY(-5px);opacity:1}}`}</style>
                  </div>
                ) : (
                  <>
                    {msg.file && (
                      <div style={{
                        display: 'inline-flex', alignItems: 'center', gap: 6,
                        padding: '4px 9px', borderRadius: 6, marginBottom: 6,
                        background: 'rgba(37,99,235,0.07)', border: '1px solid rgba(37,99,235,0.14)',
                      }}>
                        <FileSpreadsheet size={11} style={{ color: 'var(--accent-primary)' }} />
                        <span style={{ fontSize: 11, fontFamily: 'DM Mono, monospace', color: 'var(--accent-primary)' }}>
                          {msg.file}
                        </span>
                      </div>
                    )}
                    <p style={{
                      fontSize: 13, lineHeight: 1.65, margin: 0,
                      color: msg.role === 'user' ? 'var(--text-primary)' : 'var(--text-secondary)',
                    }}>
                      {msg.text}
                    </p>
                  </>
                )}
              </div>
            </motion.div>
          ))}

          {/* Progress card */}
          <AnimatePresence>
            {isRunning && (
              <motion.div
                initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                style={{ display: 'flex', paddingLeft: 38 }}
              >
                <div style={{
                  background: '#FFFFFF', border: '1px solid var(--border-light)',
                  borderRadius: '4px 14px 14px 14px', padding: '12px 16px',
                  minWidth: 220, boxShadow: '0 1px 4px rgba(0,0,0,0.05)',
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                      <Loader2 size={12} style={{ color: 'var(--accent-primary)', animation: 'spin 1s linear infinite' }} />
                      <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{job?.message || 'Validating…'}</span>
                    </div>
                    <span style={{ fontSize: 11, fontFamily: 'DM Mono, monospace', color: 'var(--accent-primary)', fontWeight: 600 }}>
                      {job?.progress || 0}%
                    </span>
                  </div>
                  <div style={{ height: 3, background: '#F0F2F7', borderRadius: 2, overflow: 'hidden' }}>
                    <motion.div
                      animate={{ width: `${job?.progress || 0}%` }}
                      transition={{ duration: 0.5 }}
                      style={{ height: '100%', borderRadius: 2, background: 'linear-gradient(135deg,#2563EB,#7C3AED)' }}
                    />
                  </div>
                  <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Results inline */}
          <AnimatePresence>
            {isDone && (
              <motion.div
                initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                style={{ paddingLeft: 38 }}
              >
                <ResultsPanel job={job} onDownload={downloadExcel} />
              </motion.div>
            )}
          </AnimatePresence>

          {/* Error inline */}
          <AnimatePresence>
            {job?.status === 'failed' && (
              <motion.div
                initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                style={{ paddingLeft: 38 }}
              >
                <div style={{
                  padding: '11px 14px', borderRadius: 10,
                  background: 'rgba(220,38,38,0.06)', border: '1px solid rgba(220,38,38,0.16)',
                  display: 'flex', alignItems: 'center', gap: 10,
                }}>
                  <span style={{ fontSize: 13, color: '#DC2626', flex: 1 }}>
                    {job.error || 'Analysis failed.'}
                  </span>
                  <button onClick={() => setJob(null)} style={{
                    background: 'none', border: '1px solid rgba(220,38,38,0.22)',
                    borderRadius: 6, padding: '3px 9px', fontSize: 11, color: '#DC2626', cursor: 'pointer',
                  }}>
                    Dismiss
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <div ref={bottomRef} />
        </div>
      </div>

      {/* ── Composer bar — always pinned to bottom ─────────────────────── */}
      <div style={{
        flexShrink: 0,
        borderTop: '1px solid var(--border-light)',
        background: '#FFFFFF',
        padding: '12px 24px 16px',
        boxShadow: '0 -2px 12px rgba(0,0,0,0.05)',
      }}>
        <div style={{ maxWidth: 720, margin: '0 auto' }}>

          {/* Attached file chip */}
          <AnimatePresence>
            {attachedFile && (
              <motion.div
                initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 4 }}
                style={{ marginBottom: 8 }}
              >
                <div style={{
                  display: 'inline-flex', alignItems: 'center', gap: 6,
                  padding: '5px 10px 5px 9px', borderRadius: 8,
                  background: 'rgba(37,99,235,0.07)', border: '1px solid rgba(37,99,235,0.18)',
                }}>
                  <FileSpreadsheet size={12} style={{ color: 'var(--accent-primary)' }} />
                  <span style={{ fontSize: 11, fontFamily: 'DM Mono, monospace', color: 'var(--accent-primary)' }}>
                    {attachedFile.name}
                  </span>
                  <button
                    onClick={() => setAttachedFile(null)}
                    style={{ background: 'none', border: 'none', cursor: 'pointer', padding: '0 0 0 4px', lineHeight: 1, color: 'rgba(37,99,235,0.5)', display: 'flex' }}
                  >
                    <X size={11} />
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Input row */}
          <div style={{
            display: 'flex',
            alignItems: 'flex-end',
            gap: 8,
            background: '#F5F7FA',
            border: `1.5px solid ${composerFocused ? 'var(--accent-primary)' : 'var(--border-medium)'}`,
            borderRadius: 12,
            padding: '8px 10px 8px 14px',
            transition: 'border-color 0.2s',
            boxShadow: composerFocused ? '0 0 0 3px rgba(37,99,235,0.10)' : 'none',
          }}>

            {/* Textarea */}
            <textarea
              ref={textareaRef}
              value={input}
              onChange={e => setInput(e.target.value)}
              onFocus={() => setComposerFocused(true)}
              onBlur={() => setComposerFocused(false)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend() }
              }}
              onInput={e => {
                e.target.style.height = 'auto'
                e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`
              }}
              placeholder="Describe the report to validate, or attach a file…"
              rows={1}
              style={{
                flex: 1,
                background: 'transparent',
                border: 'none',
                outline: 'none',
                boxShadow: 'none',
                padding: '3px 0',
                fontSize: 13,
                color: 'var(--text-primary)',
                fontFamily: 'DM Sans, sans-serif',
                resize: 'none',
                lineHeight: 1.6,
                maxHeight: 120,
                overflowY: 'auto',
                width: '100%',
              }}
            />

            {/* Upload Excel button */}
            <button
              onClick={open}
              style={{
                flexShrink: 0,
                display: 'flex', alignItems: 'center', gap: 5,
                height: 34, padding: '0 11px',
                borderRadius: 8,
                background: '#FFFFFF',
                border: '1.5px solid var(--border-medium)',
                color: '#374151',
                fontSize: 12, fontWeight: 500,
                cursor: 'pointer',
                whiteSpace: 'nowrap',
                transition: 'border-color 0.15s, color 0.15s',
              }}
              onMouseEnter={e => {
                e.currentTarget.style.borderColor = 'var(--accent-primary)'
                e.currentTarget.style.color = 'var(--accent-primary)'
              }}
              onMouseLeave={e => {
                e.currentTarget.style.borderColor = 'var(--border-medium)'
                e.currentTarget.style.color = '#374151'
              }}
            >
              <FileSpreadsheet size={13} />
              Upload Excel
            </button>

            {/* Send button */}
            <button
              onClick={handleSend}
              disabled={polling || (!input.trim() && !attachedFile)}
              style={{
                flexShrink: 0,
                width: 34, height: 34,
                borderRadius: 8,
                border: 'none',
                background: (polling || (!input.trim() && !attachedFile))
                  ? '#E2E5EB'
                  : 'linear-gradient(135deg, #2563EB, #7C3AED)',
                color: (polling || (!input.trim() && !attachedFile)) ? '#9CA3AF' : '#FFFFFF',
                cursor: (polling || (!input.trim() && !attachedFile)) ? 'not-allowed' : 'pointer',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                transition: 'all 0.2s',
                boxShadow: (polling || (!input.trim() && !attachedFile))
                  ? 'none'
                  : '0 3px 10px -2px rgba(37,99,235,0.45)',
              }}
            >
              {polling
                ? <Loader2 size={14} style={{ animation: 'spin 1s linear infinite' }} />
                : <Send size={14} />}
            </button>
          </div>

          {/* Hint */}
          <p style={{ fontSize: 10, color: 'var(--text-disabled)', textAlign: 'center', marginTop: 7, marginBottom: 0 }}>
            Press Enter to send · Shift+Enter for new line · Drag & drop .xlsx or .csv onto the page
          </p>
        </div>
      </div>
    </div>
  )
}