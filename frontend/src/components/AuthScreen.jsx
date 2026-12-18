import { useState } from 'react'
import { Compass, Globe2, LogIn, MapPinned, ShieldCheck, UserPlus } from 'lucide-react'
import { api } from '../api'

export default function AuthScreen({ onAuthSuccess }) {
  const [mode, setMode] = useState('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    if (!username.trim() || !password) {
      setError('Please enter your username and password.')
      return
    }
    if (mode === 'register' && password !== confirm) {
      setError('Passwords do not match.')
      return
    }

    setLoading(true)
    try {
      const res =
        mode === 'login'
          ? await api.login(username.trim(), password)
          : await api.register(username.trim(), password)
      onAuthSuccess(res.token, res.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleDemo = async () => {
    setError('')
    setLoading(true)
    try {
      const res = await api.demoLogin()
      onAuthSuccess(res.token, res.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-hero">
        <span
          style={{
            display: 'inline-block',
            padding: '5px 12px',
            borderRadius: 999,
            background: 'rgba(255,255,255,0.2)',
            backdropFilter: 'blur(6px)',
            fontSize: '0.78rem',
            fontWeight: 700,
            letterSpacing: '0.04em',
            textTransform: 'uppercase',
            width: 'fit-content',
          }}
        >
          RoamCraft Travel Studio
        </span>
        <h1 className="auth-title">Thoughtful itineraries built around real places.</h1>
        <p style={{ color: 'rgba(255,255,255,0.9)', fontSize: '1rem', lineHeight: 1.6, maxWidth: 520, margin: 0 }}>
          Plan day-by-day routes with verified landmarks, live 7-day weather forecasts, interactive maps,
          and curated neighborhood stays—all in one clean workspace.
        </p>

        <div className="feature-grid">
          <div className="feature-tile">
            <MapPinned size={18} color="#fff" />
            <div style={{ fontWeight: 700, marginTop: 6, fontSize: '0.94rem' }}>Interactive Route Map</div>
            <p style={{ fontSize: '0.8rem', color: 'rgba(255,255,255,0.85)', margin: '3px 0 0' }}>
              Every stop pinned with real coordinates and route lines.
            </p>
          </div>
          <div className="feature-tile">
            <Globe2 size={18} color="#fff" />
            <div style={{ fontWeight: 700, marginTop: 6, fontSize: '0.94rem' }}>Verified Landmarks</div>
            <p style={{ fontSize: '0.8rem', color: 'rgba(255,255,255,0.85)', margin: '3px 0 0' }}>
              Real photos, summaries, and attraction guides worldwide.
            </p>
          </div>
          <div className="feature-tile">
            <Compass size={18} color="#fff" />
            <div style={{ fontWeight: 700, marginTop: 6, fontSize: '0.94rem' }}>Weather & Packing</div>
            <p style={{ fontSize: '0.8rem', color: 'rgba(255,255,255,0.85)', margin: '3px 0 0' }}>
              Live forecasts paired with an editable packing checklist.
            </p>
          </div>
          <div className="feature-tile">
            <ShieldCheck size={18} color="#fff" />
            <div style={{ fontWeight: 700, marginTop: 6, fontSize: '0.94rem' }}>Save & Print Trips</div>
            <p style={{ fontSize: '0.8rem', color: 'rgba(255,255,255,0.85)', margin: '3px 0 0' }}>
              Keep your full trip library and export clean PDFs.
            </p>
          </div>
        </div>
      </div>

      <div className="surface" style={{ padding: 32 }}>
        <div style={{ display: 'flex', gap: 8, marginBottom: 22 }}>
          <button
            type="button"
            className={`btn ${mode === 'login' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode('login')
              setError('')
            }}
          >
            <LogIn size={16} /> Sign In
          </button>
          <button
            type="button"
            className={`btn ${mode === 'register' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode('register')
              setError('')
            }}
          >
            <UserPlus size={16} /> Create Account
          </button>
        </div>

        <h2 style={{ marginBottom: 6 }}>
          {mode === 'login' ? 'Welcome back' : 'Create your account'}
        </h2>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: 20 }}>
          {mode === 'login'
            ? 'Sign in to plan new journeys and view saved trips.'
            : 'Set up your travel workspace in seconds.'}
        </p>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 14 }}>
          <div>
            <label className="label">Username</label>
            <input
              className="input"
              placeholder="Enter username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>
          <div>
            <label className="label">Password</label>
            <input
              className="input"
              type="password"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {mode === 'register' && (
            <div>
              <label className="label">Confirm Password</label>
              <input
                className="input"
                type="password"
                placeholder="Re-enter password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
              />
            </div>
          )}

          <button type="submit" className="btn btn-primary" disabled={loading} style={{ marginTop: 4 }}>
            {loading ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div style={{ margin: '18px 0', display: 'flex', alignItems: 'center', gap: 10, color: 'var(--text-muted)', fontSize: '0.82rem' }}>
          <div style={{ flex: 1, height: 1, background: 'var(--border)' }} />
          OR
          <div style={{ flex: 1, height: 1, background: 'var(--border)' }} />
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          style={{ width: '100%' }}
          onClick={handleDemo}
          disabled={loading}
        >
          <Compass size={16} color="var(--brand)" /> Continue as Demo Traveler
        </button>
      </div>
    </div>
  )
}
