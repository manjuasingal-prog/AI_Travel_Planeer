import { useEffect, useState } from 'react'

const COLORS = ['#0f766e', '#0284c7', '#d97706', '#e11d48', '#4f46e5']

export default function BudgetPanel({ budgetData, symbol = '₹', days = 3, travelers = 2 }) {
  const [categories, setCategories] = useState(budgetData?.categories || [])

  useEffect(() => {
    setCategories(budgetData?.categories || [])
  }, [budgetData])

  const total = categories.reduce((sum, c) => sum + Number(c.amount || 0), 0) || budgetData?.total || 0
  const perPerson = Math.round(total / Math.max(1, travelers))
  const perDay = Math.round(total / Math.max(1, days))

  const handleSlider = (idx, nextPct) => {
    const clamped = Math.max(5, Math.min(70, Number(nextPct)))
    const updated = categories.map((cat, i) => {
      if (i === idx) {
        return { ...cat, pct: clamped, amount: Math.round((budgetData.total * clamped) / 100) }
      }
      return cat
    })
    setCategories(updated)
  }

  let acc = 0
  const totalPct = categories.reduce((s, c) => s + Number(c.pct || 0), 0) || 100
  const stops = categories.map((cat, idx) => {
    const start = (acc / totalPct) * 100
    acc += Number(cat.pct || 0)
    const end = (acc / totalPct) * 100
    return `${COLORS[idx % COLORS.length]} ${start.toFixed(1)}% ${end.toFixed(1)}%`
  })

  return (
    <div className="grid-2">
      <div className="card">
        <h3 style={{ marginBottom: 6 }}>Budget Allocation</h3>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem', marginTop: 0 }}>
          Adjust the sliders to customize how your trip budget is distributed.
        </p>

        <div style={{ display: 'flex', alignItems: 'center', gap: 28, flexWrap: 'wrap', marginTop: 18 }}>
          <div
            style={{
              width: 170,
              height: 170,
              borderRadius: '50%',
              background: `conic-gradient(${stops.join(', ')})`,
              display: 'grid',
              placeItems: 'center',
              flexShrink: 0,
            }}
          >
            <div
              style={{
                width: 112,
                height: 112,
                borderRadius: '50%',
                background: '#ffffff',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                textAlign: 'center',
                padding: 8,
                boxShadow: 'inset 0 0 0 1px #e5e7eb',
              }}
            >
              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Planned Total</span>
              <strong style={{ fontSize: '1.05rem', marginTop: 2, color: 'var(--text-main)' }}>
                {symbol}
                {total.toLocaleString()}
              </strong>
            </div>
          </div>

          <div style={{ flex: 1, minWidth: 210, display: 'grid', gap: 10 }}>
            <div className="kpi-box">
              <div className="kpi-label">Per Person ({travelers} travelers)</div>
              <div className="kpi-val">
                {symbol}
                {perPerson.toLocaleString()}
              </div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">Per Day ({days} days)</div>
              <div className="kpi-val">
                {symbol}
                {perDay.toLocaleString()}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginBottom: 14 }}>Category Breakdown</h3>
        <div style={{ display: 'grid', gap: 14 }}>
          {categories.map((cat, idx) => (
            <div key={cat.key}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.9rem', marginBottom: 4 }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
                  <span
                    style={{
                      width: 10,
                      height: 10,
                      borderRadius: 99,
                      background: COLORS[idx % COLORS.length],
                      display: 'inline-block',
                    }}
                  />
                  {cat.label}
                </span>
                <span>
                  <strong>
                    {symbol}
                    {Number(cat.amount).toLocaleString()}
                  </strong>{' '}
                  <span style={{ color: 'var(--text-muted)' }}>({cat.pct}%)</span>
                </span>
              </div>
              <input
                type="range"
                min={5}
                max={65}
                value={cat.pct}
                onChange={(e) => handleSlider(idx, e.target.value)}
                style={{ width: '100%', accentColor: COLORS[idx % COLORS.length] }}
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
