import { useState, useEffect } from 'react'
import { Plus, Edit3, Trash2, ToggleLeft, ToggleRight, BookOpen, Search, X, Save, Shield } from 'lucide-react'
import toast from 'react-hot-toast'
import { rulesApi } from '../utils/api'

const CATS = ['date_validation','document_compliance','data_matching','missing_data','booking_integrity']
const SEVS = ['critical','high','medium','low']

const SEV_STYLES = {
  critical: { color: '#F43F5E', bg: 'rgba(244,63,94,0.08)',  border: 'rgba(244,63,94,0.22)' },
  high:     { color: '#FB923C', bg: 'rgba(251,146,60,0.08)', border: 'rgba(251,146,60,0.22)' },
  medium:   { color: '#FBBF24', bg: 'rgba(251,191,36,0.08)', border: 'rgba(251,191,36,0.22)' },
  low:      { color: '#60A5FA', bg: 'rgba(96,165,250,0.08)', border: 'rgba(96,165,250,0.22)' },
}

const CAT_STYLES = {
  date_validation:    { color: '#C084FC', bg: 'rgba(192,132,252,0.1)' },
  document_compliance:{ color: '#2DD4BF', bg: 'rgba(45,212,191,0.1)'  },
  data_matching:      { color: '#38BDF8', bg: 'rgba(56,189,248,0.1)'  },
  missing_data:       { color: '#F472B6', bg: 'rgba(244,114,182,0.1)' },
  booking_integrity:  { color: '#FCD34D', bg: 'rgba(252,211,77,0.1)'  },
}

const EMPTY_FORM = { name:'', description:'', category:'date_validation', severity:'medium', logic_description:'', keywords:'' }

function RuleModal({ rule, onSave, onClose }) {
  const [form, setForm] = useState(rule ? { ...rule, keywords: rule.keywords?.join(', ') ?? '' } : EMPTY_FORM)
  const [saving, setSaving] = useState(false)

  const handle = async () => {
    if (!form.name || !form.description) return toast.error('Name and description are required')
    setSaving(true)
    try {
      const payload = { ...form, keywords: form.keywords.split(',').map(k => k.trim()).filter(Boolean) }
      await onSave(payload)
      onClose()
    } catch (e) { toast.error(e.message) } finally { setSaving(false) }
  }

  const inputStyle = {
    width: '100%',
    background: 'var(--bg-primary)',
    border: '1px solid var(--border-medium)',
    borderRadius: 'var(--radius-md)',
    padding: '10px 13px',
    color: 'var(--text-primary)',
    fontSize: 13,
    outline: 'none',
    fontFamily: 'inherit',
    resize: 'none',
    boxSizing: 'border-box',
  }

  const labelStyle = {
    fontSize: 11,
    fontWeight: 600,
    letterSpacing: '0.06em',
    textTransform: 'uppercase',
    color: 'var(--text-tertiary)',
    display: 'block',
    marginBottom: 6,
  }

  return (
    <div style={{
      position: 'fixed', inset: 0,
      background: 'rgba(0,0,0,0.75)',
      backdropFilter: 'blur(8px)',
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      zIndex: 50, padding: 16,
    }}>
      <div style={{
        background: 'var(--bg-secondary)',
        border: '1px solid var(--border-medium)',
        borderRadius: 'var(--radius-2xl)',
        width: '100%', maxWidth: 560,
        boxShadow: 'var(--shadow-xl)',
        animation: 'slideUp 0.25s ease',
      }}>
        {/* Header */}
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '18px 24px',
          borderBottom: '1px solid var(--border-subtle)',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{
              width: 32, height: 32, borderRadius: 'var(--radius-md)',
              background: 'rgba(79,127,255,0.12)',
              border: '1px solid rgba(79,127,255,0.2)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}>
              <Shield size={15} style={{ color: 'var(--accent-primary)' }} />
            </div>
            <span style={{ fontWeight: 600, fontSize: 15, color: 'var(--text-primary)' }}>
              {rule ? 'Edit Rule' : 'New Rule'}
            </span>
          </div>
          <button onClick={onClose} style={{
            background: 'var(--bg-elevated)', border: '1px solid var(--border-light)',
            borderRadius: 'var(--radius-md)', width: 30, height: 30,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            cursor: 'pointer', color: 'var(--text-tertiary)',
          }}>
            <X size={15} />
          </button>
        </div>

        {/* Body */}
        <div style={{ padding: '20px 24px', display: 'flex', flexDirection: 'column', gap: 16, maxHeight: '65vh', overflowY: 'auto' }}>
          {[
            { label: 'Rule Name', key: 'name', type: 'text', placeholder: 'e.g. CRD vs ETD Gap Check' },
            { label: 'Description', key: 'description', type: 'textarea', placeholder: 'What does this rule check?' },
            { label: 'Logic Description (for RAG)', key: 'logic_description', type: 'textarea', placeholder: 'Step-by-step logic for the AI agent…' },
            { label: 'Keywords (comma separated)', key: 'keywords', type: 'text', placeholder: 'ETD, CRD, Cargo Ready Date' },
          ].map(({ label, key, type, placeholder }) => (
            <div key={key}>
              <label style={labelStyle}>{label}</label>
              {type === 'textarea'
                ? <textarea value={form[key]} onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
                    rows={3} placeholder={placeholder} style={inputStyle} />
                : <input value={form[key]} onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
                    placeholder={placeholder} style={inputStyle} />
              }
            </div>
          ))}

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {[
              { label: 'Category', key: 'category', opts: CATS },
              { label: 'Severity', key: 'severity', opts: SEVS },
            ].map(({ label, key, opts }) => (
              <div key={key}>
                <label style={labelStyle}>{label}</label>
                <select value={form[key]} onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
                  style={{ ...inputStyle, cursor: 'pointer' }}>
                  {opts.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}
                </select>
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div style={{
          display: 'flex', justifyContent: 'flex-end', gap: 10,
          padding: '16px 24px',
          borderTop: '1px solid var(--border-subtle)',
        }}>
          <button onClick={onClose} style={{
            background: 'transparent', border: '1px solid var(--border-medium)',
            borderRadius: 'var(--radius-md)', padding: '8px 16px',
            fontSize: 13, color: 'var(--text-secondary)', cursor: 'pointer',
          }}>
            Cancel
          </button>
          <button onClick={handle} disabled={saving} style={{
            background: 'var(--accent-gradient)',
            border: 'none', borderRadius: 'var(--radius-md)',
            padding: '8px 18px', fontSize: 13, fontWeight: 600,
            color: 'white', cursor: saving ? 'not-allowed' : 'pointer',
            opacity: saving ? 0.6 : 1,
            display: 'flex', alignItems: 'center', gap: 7,
            boxShadow: '0 4px 14px -4px rgba(79,127,255,0.5)',
          }}>
            <Save size={13} />
            {saving ? 'Saving…' : 'Save Rule'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default function RulesPage() {
  const [rules, setRules]   = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch]   = useState('')
  const [modal, setModal]     = useState(null)

  const load = async () => {
    try { setRules(await rulesApi.list()) }
    catch (e) { toast.error(e.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])

  const filtered = rules.filter(r =>
    r.name.toLowerCase().includes(search.toLowerCase()) ||
    r.description.toLowerCase().includes(search.toLowerCase())
  )

  const handleSave = async (data) => {
    if (modal === 'new') { await rulesApi.create(data); toast.success('Rule created') }
    else { await rulesApi.update(modal.id, data); toast.success('Rule updated') }
    load()
  }

  const handleDelete = async (id, name) => {
    if (!confirm(`Delete rule: ${name}?`)) return
    try { await rulesApi.delete(id); toast.success('Rule deleted'); load() }
    catch (e) { toast.error(e.message) }
  }

  const handleToggle = async (id) => {
    try { await rulesApi.toggle(id); load() }
    catch (e) { toast.error(e.message) }
  }

  const activeCount = rules.filter(r => r.is_active).length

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
              <Shield size={18} style={{ color: 'var(--accent-primary)' }} />
            </div>
            <h2 style={{ fontSize: 22, fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '-0.02em', margin: 0 }}>
              Validation Rules
            </h2>
          </div>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: 0 }}>
            {activeCount} of {rules.length} rules active · stored in ChromaDB vector index
          </p>
        </div>
        <button
          onClick={() => setModal('new')}
          style={{
            background: 'var(--accent-gradient)',
            border: 'none', borderRadius: 'var(--radius-md)',
            padding: '9px 16px', fontSize: 13, fontWeight: 600,
            color: 'white', cursor: 'pointer',
            display: 'flex', alignItems: 'center', gap: 7,
            boxShadow: '0 4px 14px -4px rgba(79,127,255,0.5)',
            flexShrink: 0,
          }}
        >
          <Plus size={15} /> New Rule
        </button>
      </div>

      {/* Search */}
      <div style={{ position: 'relative' }}>
        <Search size={14} style={{
          position: 'absolute', left: 14, top: '50%', transform: 'translateY(-50%)',
          color: 'var(--text-tertiary)', pointerEvents: 'none',
        }} />
        <input
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="Search rules by name or description…"
          style={{
            width: '100%', boxSizing: 'border-box',
            background: 'var(--bg-tertiary)',
            border: '1px solid var(--border-medium)',
            borderRadius: 'var(--radius-md)',
            padding: '11px 14px 11px 40px',
            color: 'var(--text-primary)', fontSize: 13,
            outline: 'none', fontFamily: 'inherit',
          }}
        />
      </div>

      {/* Rules list */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '80px 0', color: 'var(--text-tertiary)', fontSize: 14 }}>
          Loading rules…
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {filtered.map(rule => {
            const sev = SEV_STYLES[rule.severity] || SEV_STYLES.low
            const cat = CAT_STYLES[rule.category] || CAT_STYLES.date_validation
            return (
              <div key={rule.id} style={{
                background: 'var(--bg-card)',
                border: `1px solid ${rule.is_active ? 'var(--border-medium)' : 'var(--border-subtle)'}`,
                borderRadius: 'var(--radius-lg)',
                padding: '16px 18px',
                opacity: rule.is_active ? 1 : 0.45,
                transition: 'all 0.2s ease',
                display: 'flex', alignItems: 'flex-start', gap: 14,
              }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                  {/* Title row */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 6 }}>
                    <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)' }}>
                      {rule.name}
                    </span>
                    {/* Severity badge */}
                    <span style={{
                      fontSize: 10, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase',
                      padding: '2px 8px', borderRadius: 'var(--radius-full)',
                      color: sev.color, background: sev.bg, border: `1px solid ${sev.border}`,
                    }}>
                      {rule.severity}
                    </span>
                    {/* Category badge */}
                    <span style={{
                      fontSize: 10, fontWeight: 500,
                      padding: '2px 8px', borderRadius: 'var(--radius-full)',
                      color: cat.color, background: cat.bg,
                    }}>
                      {rule.category?.replace(/_/g, ' ')}
                    </span>
                    <span style={{
                      fontSize: 10, fontFamily: 'DM Mono, monospace',
                      color: 'var(--text-disabled)',
                    }}>
                      {rule.id}
                    </span>
                  </div>

                  {/* Description */}
                  <p style={{
                    fontSize: 12, color: 'var(--text-secondary)', margin: '0 0 8px 0',
                    lineHeight: 1.6,
                    display: '-webkit-box', WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical', overflow: 'hidden',
                  }}>
                    {rule.description}
                  </p>

                  {/* Keywords */}
                  {rule.keywords?.length > 0 && (
                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                      {rule.keywords.slice(0, 6).map(k => (
                        <span key={k} style={{
                          fontSize: 10, fontFamily: 'DM Mono, monospace',
                          padding: '2px 8px', borderRadius: 'var(--radius-sm)',
                          background: 'var(--bg-elevated)',
                          border: '1px solid var(--border-subtle)',
                          color: 'var(--text-tertiary)',
                        }}>
                          {k}
                        </span>
                      ))}
                      {rule.keywords.length > 6 && (
                        <span style={{ fontSize: 11, color: 'var(--text-disabled)' }}>
                          +{rule.keywords.length - 6} more
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {/* Actions */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 4, flexShrink: 0 }}>
                  <button onClick={() => handleToggle(rule.id)} style={{
                    background: 'none', border: 'none', cursor: 'pointer', padding: 6, borderRadius: 'var(--radius-sm)',
                    color: rule.is_active ? 'var(--success)' : 'var(--text-tertiary)',
                    transition: 'color 0.15s',
                  }}>
                    {rule.is_active
                      ? <ToggleRight size={22} />
                      : <ToggleLeft size={22} />}
                  </button>
                  <button onClick={() => setModal(rule)} style={{
                    background: 'none', border: 'none', cursor: 'pointer', padding: 6,
                    borderRadius: 'var(--radius-sm)', color: 'var(--text-tertiary)',
                    transition: 'color 0.15s',
                  }}
                    onMouseEnter={e => e.currentTarget.style.color = 'var(--text-primary)'}
                    onMouseLeave={e => e.currentTarget.style.color = 'var(--text-tertiary)'}
                  >
                    <Edit3 size={15} />
                  </button>
                  <button onClick={() => handleDelete(rule.id, rule.name)} style={{
                    background: 'none', border: 'none', cursor: 'pointer', padding: 6,
                    borderRadius: 'var(--radius-sm)', color: 'var(--text-tertiary)',
                    transition: 'color 0.15s',
                  }}
                    onMouseEnter={e => e.currentTarget.style.color = 'var(--error)'}
                    onMouseLeave={e => e.currentTarget.style.color = 'var(--text-tertiary)'}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>
            )
          })}

          {filtered.length === 0 && (
            <div style={{ textAlign: 'center', padding: '64px 0' }}>
              <BookOpen size={32} style={{ color: 'var(--text-disabled)', margin: '0 auto 12px' }} />
              <p style={{ color: 'var(--text-tertiary)', fontSize: 14, margin: 0 }}>
                {search ? 'No rules match your search.' : 'No rules yet. Create one to get started.'}
              </p>
            </div>
          )}
        </div>
      )}

      {modal && (
        <RuleModal
          rule={modal === 'new' ? null : modal}
          onSave={handleSave}
          onClose={() => setModal(null)}
        />
      )}
    </div>
  )
}