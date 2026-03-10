import { useState, useEffect } from 'react'
import { BarChart3, Clock, CheckCircle2, XCircle, Loader2, RefreshCw, Download, Activity } from 'lucide-react'
import toast from 'react-hot-toast'
import { analyzeApi } from '../utils/api'
import { formatDistanceToNow } from 'date-fns'

const STATUS_CONFIG = {
  completed: { icon: CheckCircle2, color: '#22C55E', bg: 'rgba(34,197,94,0.07)',  border: 'rgba(34,197,94,0.18)',  label: 'Completed' },
  failed:    { icon: XCircle,      color: '#F43F5E', bg: 'rgba(244,63,94,0.07)',  border: 'rgba(244,63,94,0.18)',  label: 'Failed'    },
  running:   { icon: Loader2,      color: '#4F7FFF', bg: 'rgba(79,127,255,0.07)', border: 'rgba(79,127,255,0.18)', label: 'Running'   },
  pending:   { icon: Clock,        color: '#FBBF24', bg: 'rgba(251,191,36,0.07)', border: 'rgba(251,191,36,0.18)', label: 'Pending'   },
}

export default function JobsPage() {
  const [jobs, setJobs]       = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    try { setJobs(await analyzeApi.jobs()) }
    catch (e) { toast.error(e.message) }
    finally { setLoading(false) }
  }

  useEffect(() => {
    load()
  }, [])

  const downloadExcel = (job) => {
    const b64 = job?.result?.output_excel_b64 || job?.output_excel_b64
    if (!b64) return
    const a = document.createElement('a')
    a.href = `data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,${b64}`
    a.download = `logidq_${job.job_id.slice(0, 8)}.xlsx`
    a.click()
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

      {/* Page header */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 16 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
            <div style={{
              width: 36, height: 36, borderRadius: 'var(--radius-md)',
              background: 'rgba(79,127,255,0.12)', border: '1px solid rgba(79,127,255,0.2)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}>
              <BarChart3 size={18} style={{ color: 'var(--accent-primary)' }} />
            </div>
            <h2 style={{ fontSize: 22, fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '-0.02em', margin: 0 }}>
              Analysis Jobs
            </h2>
          </div>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: 0 }}>
            Recent DQ analysis runs · use refresh button to reload
          </p>
        </div>
        <button
          onClick={() => { setLoading(true); load() }}
          style={{
            background: 'var(--bg-elevated)', border: '1px solid var(--border-medium)',
            borderRadius: 'var(--radius-md)', width: 36, height: 36,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            cursor: 'pointer', color: 'var(--text-secondary)', flexShrink: 0,
          }}
        >
          <RefreshCw size={16} className={loading ? 'animate-spin-slow' : ''} />
        </button>
      </div>

      {/* Stat chips */}
      {jobs.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
          {['completed', 'running', 'pending', 'failed'].map(s => {
            const cfg = STATUS_CONFIG[s]
            const count = jobs.filter(j => j.status === s).length
            return (
              <div key={s} style={{
                background: cfg.bg,
                border: `1px solid ${cfg.border}`,
                borderRadius: 'var(--radius-lg)',
                padding: '16px 18px',
              }}>
                <p style={{ fontSize: 26, fontWeight: 700, color: cfg.color, margin: '0 0 4px 0', lineHeight: 1 }}>
                  {count}
                </p>
                <p style={{ fontSize: 11, fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase', color: cfg.color, opacity: 0.7, margin: 0 }}>
                  {cfg.label}
                </p>
              </div>
            )
          })}
        </div>
      )}

      {/* Content */}
      {loading && jobs.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '80px 0', color: 'var(--text-tertiary)', fontSize: 14 }}>
          Loading jobs…
        </div>
      ) : jobs.length === 0 ? (
        <div style={{
          background: 'var(--bg-card)', border: '1px solid var(--border-light)',
          borderRadius: 'var(--radius-xl)', padding: '64px 24px', textAlign: 'center',
        }}>
          <Activity size={32} style={{ color: 'var(--text-disabled)', margin: '0 auto 12px' }} />
          <p style={{ color: 'var(--text-tertiary)', fontSize: 14, margin: 0 }}>
            No jobs yet. Run an analysis from the Analyze page.
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {jobs.map(job => {
            const cfg = STATUS_CONFIG[job.status] || STATUS_CONFIG.pending
            const Icon = cfg.icon
            const result = job.result || {}
            const s = result.summary

            return (
              <div key={job.job_id} style={{
                background: 'var(--bg-card)',
                border: `1px solid ${cfg.border}`,
                borderRadius: 'var(--radius-lg)',
                padding: '16px 18px',
                transition: 'border-color 0.2s',
              }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 14 }}>
                  {/* Status icon */}
                  <div style={{
                    width: 34, height: 34, borderRadius: 'var(--radius-md)', flexShrink: 0,
                    background: cfg.bg, border: `1px solid ${cfg.border}`,
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                  }}>
                    <Icon size={16} style={{ color: cfg.color }}
                      className={job.status === 'running' ? 'animate-spin-slow' : ''} />
                  </div>

                  {/* Body */}
                  <div style={{ flex: 1, minWidth: 0 }}>
                    {/* Top row */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 4 }}>
                      <span style={{
                        fontFamily: 'DM Mono, monospace', fontSize: 12,
                        fontWeight: 500, color: 'var(--text-primary)',
                      }}>
                        {job.job_id.slice(0, 8)}…
                      </span>
                      <span style={{
                        fontSize: 10, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase',
                        padding: '2px 8px', borderRadius: 'var(--radius-full)',
                        color: cfg.color, background: cfg.bg, border: `1px solid ${cfg.border}`,
                      }}>
                        {job.status}
                      </span>
                      {job.source && (
                        <span style={{ fontSize: 12, color: 'var(--text-tertiary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 200 }}>
                          {job.source}
                        </span>
                      )}
                      {job.created_at && (
                        <span style={{ fontSize: 11, color: 'var(--text-disabled)', marginLeft: 'auto' }}>
                          {formatDistanceToNow(new Date(job.created_at), { addSuffix: true })}
                        </span>
                      )}
                    </div>

                    {/* Message */}
                    <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: '0 0 8px 0' }}>
                      {job.message}
                    </p>

                    {/* Running progress bar */}
                    {job.status === 'running' && (
                      <div style={{
                        height: 3, background: 'var(--bg-elevated)',
                        borderRadius: 'var(--radius-full)', overflow: 'hidden', marginBottom: 8,
                      }}>
                        <div style={{
                          height: '100%',
                          width: `${job.progress || 0}%`,
                          background: 'var(--accent-gradient)',
                          borderRadius: 'var(--radius-full)',
                          transition: 'width 0.5s ease',
                          boxShadow: '0 0 10px rgba(79,127,255,0.5)',
                        }} />
                      </div>
                    )}

                    {/* Completed summary */}
                    {job.status === 'completed' && s && (
                      <div style={{ display: 'flex', gap: 18, flexWrap: 'wrap' }}>
                        {[
                          { label: 'Rows',       value: s.total_rows,      color: 'var(--text-primary)' },
                          { label: 'Violations', value: s.total_violations, color: '#F43F5E' },
                          { label: 'Health',     value: `${s.health_score}/100`, color: '#22C55E' },
                          { label: 'Critical',   value: s.critical_count,  color: '#F43F5E' },
                        ].map(({ label, value, color }) => (
                          <div key={label} style={{ display: 'flex', alignItems: 'baseline', gap: 5 }}>
                            <span style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>{label}</span>
                            <span style={{ fontSize: 13, fontWeight: 700, color }}>{value}</span>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Failed error */}
                    {job.status === 'failed' && job.error && (
                      <p style={{
                        fontSize: 11, color: '#F43F5E', fontFamily: 'DM Mono, monospace',
                        margin: 0, opacity: 0.8,
                      }}>
                        {job.error}
                      </p>
                    )}
                  </div>

                  {/* Download */}
                  {job.status === 'completed' && (result.output_excel_b64 || job.output_excel_b64) && (
                    <button
                      onClick={() => downloadExcel(job)}
                      style={{
                        flexShrink: 0, width: 34, height: 34,
                        background: 'rgba(34,197,94,0.08)',
                        border: '1px solid rgba(34,197,94,0.2)',
                        borderRadius: 'var(--radius-md)',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        cursor: 'pointer', color: '#22C55E',
                        transition: 'background 0.15s',
                      }}
                    >
                      <Download size={15} />
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}