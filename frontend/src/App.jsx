import { useEffect, useState } from 'react'
import {
  Bookmark,
  Calendar,
  CheckSquare,
  CloudSun,
  Compass,
  DollarSign,
  ExternalLink,
  FolderHeart,
  Hotel,
  Loader2,
  LogOut,
  MapPin,
  MessageSquare,
  Plus,
  Printer,
  Send,
  Shield,
  Square,
  Trash2,
  Train,
  Utensils,
} from 'lucide-react'
import { api, setToken } from './api'
import AuthScreen from './components/AuthScreen'
import BudgetPanel from './components/BudgetPanel'
import TravelMap from './components/TravelMap'

const INTEREST_OPTIONS = [
  'Beach',
  'Adventure',
  'Food',
  'History',
  'Nature',
  'Culture',
  'Shopping',
  'Nightlife',
]

const QUICK_DESTINATIONS = [
  {
    name: 'Goa, India',
    label: 'Goa',
    img: 'https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=700&q=80',
  },
  {
    name: 'Paris, France',
    label: 'Paris',
    img: 'https://images.unsplash.com/photo-1502602898657-3e91760cbb34?auto=format&fit=crop&w=700&q=80',
  },
  {
    name: 'Tokyo, Japan',
    label: 'Tokyo',
    img: 'https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?auto=format&fit=crop&w=700&q=80',
  },
  {
    name: 'Bali, Indonesia',
    label: 'Bali',
    img: 'https://images.unsplash.com/photo-1537996194471-e657df975ab4?auto=format&fit=crop&w=700&q=80',
  },
  {
    name: 'Dubai, UAE',
    label: 'Dubai',
    img: 'https://images.unsplash.com/photo-1512453979798-5ea266f8880c?auto=format&fit=crop&w=700&q=80',
  },
  {
    name: 'Manali, India',
    label: 'Manali',
    img: 'https://images.unsplash.com/photo-1626621341517-bbf3d9990a23?auto=format&fit=crop&w=700&q=80',
  },
]

const CATEGORY_FALLBACK_PHOTOS = [
  'https://images.unsplash.com/photo-1469854523086-cc02fe5d8800?auto=format&fit=crop&w=800&q=80',
  'https://images.unsplash.com/photo-1476514525535-07fb3b4ae5f1?auto=format&fit=crop&w=800&q=80',
  'https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=800&q=80',
  'https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=800&q=80',
  'https://images.unsplash.com/photo-1527631746610-bca00a040d60?auto=format&fit=crop&w=800&q=80',
]

function SafeImage({ src, alt, fallbackIndex = 0, className = '', style = {} }) {
  const fallback = CATEGORY_FALLBACK_PHOTOS[fallbackIndex % CATEGORY_FALLBACK_PHOTOS.length]
  const [imgSrc, setImgSrc] = useState(src || fallback)

  useEffect(() => {
    setImgSrc(src || fallback)
  }, [src, fallback])

  return (
    <img
      src={imgSrc}
      alt={alt}
      className={className}
      style={style}
      onError={() => {
        if (imgSrc !== fallback) {
          setImgSrc(fallback)
        }
      }}
    />
  )
}

const STYLE_OPTIONS = ['Balanced', 'Relaxed', 'Adventure-Packed', 'Budget', 'Luxury']

function todayISO() {
  return new Date().toISOString().split('T')[0]
}

export default function App() {
  const [user, setUser] = useState(null)
  const [authChecking, setAuthChecking] = useState(true)
  const [health, setHealth] = useState(null)
  const [mainView, setMainView] = useState('studio')

  // Trip form state
  const [origin, setOrigin] = useState('Bengaluru')
  const [destination, setDestination] = useState('Goa, India')
  const [startDate, setStartDate] = useState(todayISO())
  const [days, setDays] = useState(3)
  const [travelers, setTravelers] = useState(2)
  const [budget, setBudget] = useState(45000)
  const [currency, setCurrency] = useState('INR')
  const [travelStyle, setTravelStyle] = useState('Balanced')
  const [interests, setInterests] = useState(['Beach', 'Food', 'Culture'])

  // Active plan state
  const [plan, setPlan] = useState(null)
  const [generating, setGenerating] = useState(false)
  const [planError, setPlanError] = useState('')
  const [saveNotice, setSaveNotice] = useState('')
  const [activeTab, setActiveTab] = useState('itinerary')
  const [selectedDay, setSelectedDay] = useState('all')
  const [focusStop, setFocusStop] = useState(null)
  const [packingItems, setPackingItems] = useState([])
  const [newPackItem, setNewPackItem] = useState('')

  // Saved trips state
  const [savedTrips, setSavedTrips] = useState([])
  const [loadingTrips, setLoadingTrips] = useState(false)

  // Tour guide state
  const [guideQuery, setGuideQuery] = useState('')
  const [guideResult, setGuideResult] = useState(null)
  const [guideLoading, setGuideLoading] = useState(false)

  // Chat state
  const [chatInput, setChatInput] = useState('')
  const [chatHistory, setChatHistory] = useState([])
  const [chatLoading, setChatLoading] = useState(false)

  useEffect(() => {
    api.health().then(setHealth).catch(() => {})
    const token = localStorage.getItem('ai_travel_planner_token')
    if (!token) {
      setAuthChecking(false)
      return
    }
    api
      .me()
      .then((res) => setUser(res.user))
      .catch(() => setToken(''))
      .finally(() => setAuthChecking(false))
  }, [])

  const loadTrips = async () => {
    setLoadingTrips(true)
    try {
      const res = await api.listTrips()
      setSavedTrips(res.trips || [])
    } catch {
      setSavedTrips([])
    } finally {
      setLoadingTrips(false)
    }
  }

  useEffect(() => {
    if (user && mainView === 'saved') {
      loadTrips()
    }
  }, [user, mainView])

  const handleAuthSuccess = (token, userObj) => {
    setToken(token)
    setUser(userObj)
  }

  const handleLogout = () => {
    setToken('')
    setUser(null)
    setPlan(null)
    setSavedTrips([])
  }

  const toggleInterest = (item) => {
    setInterests((prev) =>
      prev.includes(item) ? (prev.length > 1 ? prev.filter((i) => i !== item) : prev) : [...prev, item]
    )
  }

  const handleGenerate = async (e) => {
    if (e) e.preventDefault()
    if (!destination.trim()) {
      setPlanError('Please enter a destination.')
      return
    }
    setPlanError('')
    setSaveNotice('')
    setGenerating(true)
    try {
      const res = await api.generatePlan({
        origin: origin.trim(),
        destination: destination.trim(),
        start_date: startDate,
        days: Number(days),
        travelers: Number(travelers),
        budget: Number(budget),
        currency,
        travel_style: travelStyle,
        interests,
      })
      setPlan(res.plan)
      setPackingItems(res.plan.packing_list || [])
      setSelectedDay('all')
      setActiveTab('itinerary')
      setFocusStop(null)
    } catch (err) {
      setPlanError(err.message)
    } finally {
      setGenerating(false)
    }
  }

  const handleSaveTrip = async () => {
    if (!plan) return
    setSaveNotice('')
    try {
      await api.saveTrip({
        origin: plan.meta.origin,
        destination: plan.meta.verified_location?.display_name || plan.meta.destination,
        start_date: plan.meta.start_date,
        days: plan.meta.days,
        travelers: plan.meta.travelers,
        budget: plan.meta.budget,
        currency: plan.meta.currency,
        travel_style: plan.meta.travel_style,
        interests: plan.meta.interests,
        plan: { ...plan, packing_list: packingItems },
      })
      setSaveNotice('Trip saved to your library!')
    } catch (err) {
      setPlanError(err.message)
    }
  }

  const handleOpenSavedTrip = (trip) => {
    setOrigin(trip.origin || '')
    setDestination(trip.destination || '')
    if (trip.start_date) setStartDate(trip.start_date)
    setDays(trip.days || 3)
    setTravelers(trip.travelers || 2)
    setBudget(trip.budget || 45000)
    setCurrency(trip.currency || 'INR')
    setTravelStyle(trip.travel_style || 'Balanced')
    if (trip.interest) {
      setInterests(trip.interest.split(',').map((s) => s.trim()).filter(Boolean))
    }
    if (trip.plan) {
      setPlan(trip.plan)
      setPackingItems(trip.plan.packing_list || [])
      setSelectedDay('all')
      setActiveTab('itinerary')
    }
    setMainView('studio')
  }

  const handleDeleteTrip = async (tripId) => {
    try {
      await api.deleteTrip(tripId)
      setSavedTrips((prev) => prev.filter((t) => t.id !== tripId))
    } catch {
      // ignore
    }
  }

  const openTourGuideFor = async (placeName) => {
    setGuideQuery(placeName)
    setMainView('guide')
    setGuideLoading(true)
    try {
      const res = await api.getGuide(placeName, plan?.meta?.destination || destination, interests)
      setGuideResult(res.guide)
    } catch {
      setGuideResult(null)
    } finally {
      setGuideLoading(false)
    }
  }

  const handleGuideSearch = async (e) => {
    e.preventDefault()
    if (!guideQuery.trim()) return
    await openTourGuideFor(guideQuery.trim())
  }

  const handleSendChat = async (textOverride) => {
    const q = (textOverride ?? chatInput).trim()
    if (!q) return
    const nextHistory = [...chatHistory, { role: 'user', content: q }]
    setChatHistory(nextHistory)
    if (!textOverride) setChatInput('')
    setChatLoading(true)
    try {
      const res = await api.chat(
        q,
        {
          destination: plan?.meta?.verified_location?.display_name || destination,
          days: plan?.meta?.days || days,
          budget: plan?.meta?.budget || budget,
          currency: plan?.meta?.currency || currency,
          interests,
        },
        nextHistory
      )
      setChatHistory((prev) => [...prev, { role: 'assistant', content: res.answer, provider: res.provider_used }])
    } catch (err) {
      setChatHistory((prev) => [...prev, { role: 'assistant', content: `Error: ${err.message}` }])
    } finally {
      setChatLoading(false)
    }
  }

  const togglePack = (idx) => {
    setPackingItems((prev) => prev.map((it, i) => (i === idx ? { ...it, packed: !it.packed } : it)))
  }

  const addPackItem = (e) => {
    e.preventDefault()
    if (!newPackItem.trim()) return
    setPackingItems((prev) => [...prev, { item: newPackItem.trim(), category: 'Custom', packed: false }])
    setNewPackItem('')
  }

  if (authChecking) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center' }}>
        <Loader2 className="spin" size={32} color="var(--brand)" />
      </div>
    )
  }

  if (!user) {
    return <AuthScreen onAuthSuccess={handleAuthSuccess} />
  }

  const symbol = plan?.meta?.currency_symbol || (currency === 'USD' ? '$' : '₹')
  const matchedQuickDest = QUICK_DESTINATIONS.find(
    (q) =>
      destination.toLowerCase().includes(q.label.toLowerCase()) ||
      (plan?.meta?.destination || '').toLowerCase().includes(q.label.toLowerCase())
  )
  const heroPhotoSrc = plan?.meta?.hero_image || matchedQuickDest?.img || CATEGORY_FALLBACK_PHOTOS[0]

  return (
    <div>
      {/* Top Navbar */}
      <header className="navbar">
        <div className="navbar-inner">
          <div className="brand" style={{ cursor: 'pointer' }} onClick={() => setMainView('studio')}>
            <div className="brand-badge">
              <Compass size={19} color="#fff" />
            </div>
            <span>AI Travel Planner</span>
          </div>

          <nav className="nav-pills">
            <button
              className={`nav-pill ${mainView === 'studio' ? 'active' : ''}`}
              onClick={() => setMainView('studio')}
            >
              <Compass size={16} /> Trip Planner
            </button>
            <button
              className={`nav-pill ${mainView === 'saved' ? 'active' : ''}`}
              onClick={() => setMainView('saved')}
            >
              <FolderHeart size={16} /> Saved Trips
            </button>
            <button
              className={`nav-pill ${mainView === 'guide' ? 'active' : ''}`}
              onClick={() => setMainView('guide')}
            >
              <MapPin size={16} /> Place Guide
            </button>
            <button
              className={`nav-pill ${mainView === 'chat' ? 'active' : ''}`}
              onClick={() => setMainView('chat')}
            >
              <MessageSquare size={16} /> Travel Assistant
            </button>
          </nav>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {health && <span className="status-chip">{health.provider_hint}</span>}
            <span style={{ fontSize: '0.88rem', color: 'var(--text-body)', fontWeight: 600 }}>
              @{user.username}
            </span>
            <button className="btn btn-ghost" style={{ padding: '7px 10px' }} onClick={handleLogout} title="Sign out">
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </header>

      <main className="container">
        {/* ==================== TRIP PLANNER ==================== */}
        {mainView === 'studio' && (
          <>
            <section className="surface planner-hero">
              <div style={{ marginBottom: 14 }}>
                <h2 style={{ fontSize: '1.45rem' }}>Plan Your Next Trip</h2>
                <p style={{ color: 'var(--text-muted)', margin: '4px 0 0', fontSize: '0.92rem' }}>
                  Pick a destination or search anywhere worldwide for a day-by-day itinerary, interactive map, and live weather.
                </p>
              </div>

              {/* Real Photo Destination Picker */}
              <div className="dest-strip">
                {QUICK_DESTINATIONS.map((d) => (
                  <button
                    type="button"
                    key={d.name}
                    className={`dest-tile ${destination === d.name ? 'selected' : ''}`}
                    onClick={() => setDestination(d.name)}
                  >
                    <SafeImage src={d.img} alt={d.label} />
                    <span className="dest-tile-label">{d.label}</span>
                  </button>
                ))}
              </div>

              <form onSubmit={handleGenerate}>
                <div className="planner-grid">
                  <div className="span-2">
                    <label className="label">Origin City</label>
                    <input
                      className="input"
                      placeholder="e.g. Bengaluru, Mumbai, London"
                      value={origin}
                      onChange={(e) => setOrigin(e.target.value)}
                    />
                  </div>
                  <div className="span-2">
                    <label className="label">Destination</label>
                    <input
                      className="input"
                      placeholder="Any city or region worldwide..."
                      value={destination}
                      onChange={(e) => setDestination(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Start Date</label>
                    <input
                      className="input"
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Days (1-14)</label>
                    <input
                      className="input"
                      type="number"
                      min={1}
                      max={14}
                      value={days}
                      onChange={(e) => setDays(e.target.value)}
                    />
                  </div>

                  <div>
                    <label className="label">Travelers</label>
                    <input
                      className="input"
                      type="number"
                      min={1}
                      max={20}
                      value={travelers}
                      onChange={(e) => setTravelers(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Currency</label>
                    <select className="select" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                      <option value="INR">INR (₹)</option>
                      <option value="USD">USD ($)</option>
                    </select>
                  </div>
                  <div className="span-2">
                    <label className="label">Total Budget ({currency === 'USD' ? '$' : '₹'})</label>
                    <input
                      className="input"
                      type="number"
                      min={500}
                      step={500}
                      value={budget}
                      onChange={(e) => setBudget(e.target.value)}
                    />
                  </div>
                  <div className="span-2">
                    <label className="label">Travel Pace & Style</label>
                    <select className="select" value={travelStyle} onChange={(e) => setTravelStyle(e.target.value)}>
                      {STYLE_OPTIONS.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div style={{ marginTop: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 14 }}>
                  <div>
                    <span className="label" style={{ marginBottom: 4 }}>Interests</span>
                    <div className="chip-row" style={{ marginTop: 0 }}>
                      {INTEREST_OPTIONS.map((item) => (
                        <button
                          type="button"
                          key={item}
                          className={`chip ${interests.includes(item) ? 'selected' : ''}`}
                          onClick={() => toggleInterest(item)}
                        >
                          {item}
                        </button>
                      ))}
                    </div>
                  </div>

                  <button type="submit" className="btn btn-primary" disabled={generating} style={{ minWidth: 230, height: 46 }}>
                    {generating ? (
                      <>
                        <Loader2 size={18} className="spin" /> Creating Your Itinerary...
                      </>
                    ) : (
                      <>
                        <Compass size={18} /> Build Travel Plan
                      </>
                    )}
                  </button>
                </div>
              </form>
            </section>

            {planError && <div className="alert alert-error">{planError}</div>}
            {saveNotice && <div className="alert alert-success">{saveNotice}</div>}

            {!plan && !generating && (
              <div className="card" style={{ textAlign: 'center', padding: 48 }}>
                <Compass size={40} color="var(--brand)" style={{ marginBottom: 10 }} />
                <h3>Ready when you are</h3>
                <p style={{ color: 'var(--text-muted)', maxWidth: 520, margin: '8px auto 0' }}>
                  Select a destination above and click <strong>Build Travel Plan</strong> to generate a complete
                  day-by-day itinerary with photos, route map, weather forecast, and stay guides.
                </p>
              </div>
            )}

            {plan && (
              <>
                {/* Photographic Trip Banner */}
                <section className="trip-banner">
                  <div className="trip-banner-photo">
                    <SafeImage src={heroPhotoSrc} alt={plan.meta.verified_location.display_name} />
                    <div className="trip-banner-scrim" />
                    <div className="trip-banner-content">
                      <div style={{ maxWidth: 740 }}>
                        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>
                          <span
                            style={{
                              padding: '4px 10px',
                              borderRadius: 999,
                              background: 'rgba(255,255,255,0.2)',
                              backdropFilter: 'blur(6px)',
                              fontSize: '0.76rem',
                              fontWeight: 600,
                            }}
                          >
                            {plan.meta.provider_used}
                          </span>
                          {plan.meta.distance_km && (
                            <span
                              style={{
                                padding: '4px 10px',
                                borderRadius: 999,
                                background: 'rgba(255,255,255,0.2)',
                                backdropFilter: 'blur(6px)',
                                fontSize: '0.76rem',
                                fontWeight: 600,
                              }}
                            >
                              {plan.meta.origin} → {plan.meta.verified_location.name} ({plan.meta.distance_km} km)
                            </span>
                          )}
                        </div>
                        <h1 style={{ fontSize: 'clamp(1.8rem, 3.2vw, 2.5rem)', color: '#ffffff' }}>
                          {plan.meta.verified_location.display_name}
                        </h1>
                        <p style={{ color: 'rgba(255,255,255,0.92)', lineHeight: 1.55, margin: '8px 0 0' }}>
                          {plan.overview}
                        </p>
                      </div>

                      <div className="no-print" style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                        <button className="btn btn-primary" onClick={handleSaveTrip}>
                          <Bookmark size={16} /> Save Trip
                        </button>
                        <button className="btn btn-secondary" onClick={() => window.print()}>
                          <Printer size={16} /> Print / PDF
                        </button>
                        <button className="btn btn-secondary" onClick={() => setMainView('chat')}>
                          <MessageSquare size={16} /> Ask Assistant
                        </button>
                      </div>
                    </div>
                  </div>

                  <div className="kpi-grid">
                    <div className="kpi-box">
                      <div className="kpi-label">Start Date</div>
                      <div className="kpi-val">{plan.meta.start_date}</div>
                    </div>
                    <div className="kpi-box">
                      <div className="kpi-label">Duration</div>
                      <div className="kpi-val">{plan.meta.days} Days</div>
                    </div>
                    <div className="kpi-box">
                      <div className="kpi-label">Travelers</div>
                      <div className="kpi-val">{plan.meta.travelers} Guest(s)</div>
                    </div>
                    <div className="kpi-box">
                      <div className="kpi-label">Total Budget</div>
                      <div className="kpi-val">
                        {symbol}
                        {Number(plan.meta.budget).toLocaleString()}
                      </div>
                    </div>
                    <div className="kpi-box">
                      <div className="kpi-label">Current Weather</div>
                      <div className="kpi-val">
                        {plan.weather?.current?.temperature != null
                          ? `${plan.weather.current.temperature}°C • ${plan.weather.current.condition}`
                          : 'See Forecast'}
                      </div>
                    </div>
                  </div>
                </section>

                {/* Subtabs */}
                <div className="subtabs no-print">
                  <button
                    className={`subtab ${activeTab === 'itinerary' ? 'active' : ''}`}
                    onClick={() => setActiveTab('itinerary')}
                  >
                    <Calendar size={16} /> Itinerary & Map
                  </button>
                  <button
                    className={`subtab ${activeTab === 'weather' ? 'active' : ''}`}
                    onClick={() => setActiveTab('weather')}
                  >
                    <CloudSun size={16} /> Weather & Packing
                  </button>
                  <button
                    className={`subtab ${activeTab === 'stays' ? 'active' : ''}`}
                    onClick={() => setActiveTab('stays')}
                  >
                    <Hotel size={16} /> Stays & Transport
                  </button>
                  <button
                    className={`subtab ${activeTab === 'culture' ? 'active' : ''}`}
                    onClick={() => setActiveTab('culture')}
                  >
                    <Utensils size={16} /> Food, Safety & Tips
                  </button>
                  <button
                    className={`subtab ${activeTab === 'budget' ? 'active' : ''}`}
                    onClick={() => setActiveTab('budget')}
                  >
                    <DollarSign size={16} /> Budget Planner
                  </button>
                </div>

                {/* TAB 1: ITINERARY & MAP */}
                {activeTab === 'itinerary' && (
                  <>
                    <div className="chip-row no-print" style={{ marginBottom: 16 }}>
                      <button
                        className={`chip ${selectedDay === 'all' ? 'selected' : ''}`}
                        onClick={() => setSelectedDay('all')}
                      >
                        All Days ({plan.days.length})
                      </button>
                      {plan.days.map((d) => (
                        <button
                          key={d.day_number}
                          className={`chip ${selectedDay === d.day_number ? 'selected' : ''}`}
                          onClick={() => setSelectedDay(d.day_number)}
                        >
                          Day {d.day_number}
                        </button>
                      ))}
                    </div>

                    <div className="split-itinerary">
                      <div>
                        {plan.days
                          .filter((d) => selectedDay === 'all' || d.day_number === selectedDay)
                          .map((day) => (
                            <div key={day.day_number} className="day-card">
                              <div style={{ marginBottom: 4 }}>
                                <span style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--brand)', textTransform: 'uppercase' }}>
                                  {day.date}
                                </span>
                                <h3 style={{ fontSize: '1.22rem', marginTop: 2 }}>
                                  Day {day.day_number}: {day.theme}
                                </h3>
                              </div>

                              {(day.activities || []).map((act, idx) => {
                                const periodLower = (act.period || 'morning').toLowerCase()
                                const badgeCls = periodLower.includes('evening')
                                  ? 'period-evening'
                                  : periodLower.includes('afternoon')
                                  ? 'period-afternoon'
                                  : 'period-morning'

                                return (
                                  <div
                                    key={idx}
                                    className="activity-card"
                                    onClick={() => setFocusStop({ lat: act.lat, lon: act.lon })}
                                    style={{ cursor: 'pointer' }}
                                  >
                                    <div>
                                      <SafeImage
                                        src={act.image}
                                        alt={act.place}
                                        fallbackIndex={day.day_number * 3 + idx}
                                        className="activity-thumb"
                                      />
                                      <div style={{ marginTop: 8, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                        <span className={`period-badge ${badgeCls}`}>{act.period}</span>
                                      </div>
                                      <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginTop: 4 }}>
                                        {act.time} • {act.duration}
                                      </div>
                                    </div>

                                    <div>
                                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
                                        <h4 style={{ fontSize: '1.02rem' }}>{act.title}</h4>
                                        <span style={{ fontSize: '0.8rem', color: 'var(--brand)', fontWeight: 700 }}>
                                          {act.estimated_cost}
                                        </span>
                                      </div>
                                      <div style={{ fontSize: '0.84rem', color: 'var(--coral)', margin: '4px 0 6px', fontWeight: 600 }}>
                                        📍 {act.place} • {act.category}
                                      </div>
                                      <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-body)', lineHeight: 1.55 }}>
                                        {act.description}
                                      </p>
                                      {act.tip && (
                                        <div style={{ marginTop: 8, fontSize: '0.82rem', color: '#92400e', background: '#fef3c7', padding: '5px 10px', borderRadius: 8, display: 'inline-block' }}>
                                          Tip: {act.tip}
                                        </div>
                                      )}
                                      <div className="no-print" style={{ marginTop: 10, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                                        <button
                                          type="button"
                                          className="btn btn-secondary"
                                          style={{ padding: '6px 11px', fontSize: '0.78rem' }}
                                          onClick={(e) => {
                                            e.stopPropagation()
                                            openTourGuideFor(act.place)
                                          }}
                                        >
                                          <Compass size={13} /> Place Guide
                                        </button>
                                        {act.wiki_url && (
                                          <a
                                            href={act.wiki_url}
                                            target="_blank"
                                            rel="noreferrer"
                                            className="btn btn-ghost"
                                            style={{ padding: '6px 10px', fontSize: '0.78rem' }}
                                            onClick={(e) => e.stopPropagation()}
                                          >
                                            Wikipedia <ExternalLink size={12} />
                                          </a>
                                        )}
                                      </div>
                                    </div>
                                  </div>
                                )
                              })}
                            </div>
                          ))}
                      </div>

                      <div className="map-sticky">
                        <TravelMap
                          center={plan.meta.verified_location}
                          days={plan.days}
                          selectedDay={selectedDay}
                          focusStop={focusStop}
                        />

                        {plan.highlights?.length > 0 && (
                          <div className="card" style={{ marginTop: 16 }}>
                            <h4 style={{ marginBottom: 10 }}>Trip Highlights</h4>
                            <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--text-body)', display: 'grid', gap: 6, fontSize: '0.9rem' }}>
                              {plan.highlights.map((h, i) => (
                                <li key={i}>{h}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Nearby Verified Places */}
                    {plan.nearby_places?.length > 0 && (
                      <section style={{ marginTop: 28 }}>
                        <h3 style={{ marginBottom: 14 }}>Nearby Attractions & Landmarks</h3>
                        <div className="grid-4">
                          {plan.nearby_places.slice(0, 8).map((poi, i) => (
                            <div key={i} className="attraction-card">
                              <div>
                                <SafeImage
                                  src={poi.image}
                                  alt={poi.title}
                                  fallbackIndex={i}
                                  className="attraction-img"
                                />
                                <div style={{ padding: '14px 14px 0' }}>
                                  <div style={{ fontWeight: 700, fontSize: '0.96rem', color: 'var(--text-main)' }}>
                                    {poi.title}
                                  </div>
                                  <div style={{ fontSize: '0.76rem', color: 'var(--brand)', fontWeight: 600, margin: '3px 0 6px' }}>
                                    {poi.dist_km} km from center
                                  </div>
                                  <p style={{ fontSize: '0.83rem', color: 'var(--text-muted)', margin: 0, lineHeight: 1.45 }}>
                                    {poi.summary.slice(0, 105)}...
                                  </p>
                                </div>
                              </div>
                              <div style={{ padding: 14 }}>
                                <button
                                  className="btn btn-secondary"
                                  style={{ width: '100%', padding: '8px 10px', fontSize: '0.82rem' }}
                                  onClick={() => openTourGuideFor(poi.title)}
                                >
                                  View Place Guide
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </section>
                    )}
                  </>
                )}

                {/* TAB 2: WEATHER & PACKING */}
                {activeTab === 'weather' && (
                  <div style={{ display: 'grid', gap: 20 }}>
                    <div className="card">
                      <h3 style={{ marginBottom: 14 }}>Live Conditions & 7-Day Forecast</h3>
                      {plan.weather?.current && (
                        <div className="grid-4" style={{ marginBottom: 18 }}>
                          <div className="kpi-box">
                            <div className="kpi-label">Temperature</div>
                            <div className="kpi-val">{plan.weather.current.temperature} °C</div>
                          </div>
                          <div className="kpi-box">
                            <div className="kpi-label">Feels Like</div>
                            <div className="kpi-val">{plan.weather.current.feels_like} °C</div>
                          </div>
                          <div className="kpi-box">
                            <div className="kpi-label">Humidity</div>
                            <div className="kpi-val">{plan.weather.current.humidity}%</div>
                          </div>
                          <div className="kpi-box">
                            <div className="kpi-label">Wind Speed</div>
                            <div className="kpi-val">{plan.weather.current.wind_speed} km/h</div>
                          </div>
                        </div>
                      )}

                      {plan.weather?.forecast?.length > 0 ? (
                        <div className="forecast-grid">
                          {plan.weather.forecast.map((d) => (
                            <div key={d.date} className="forecast-day">
                              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 600 }}>
                                {d.date}
                              </div>
                              <div style={{ fontWeight: 700, margin: '8px 0 4px', fontSize: '0.9rem' }}>
                                {d.condition}
                              </div>
                              <div style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--brand)' }}>
                                {d.temp_max}° / {d.temp_min}°
                              </div>
                              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginTop: 4 }}>
                                Rain: {d.rain_prob}%
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p style={{ color: 'var(--text-muted)' }}>Live forecast unavailable right now.</p>
                      )}
                    </div>

                    <div className="card">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 14 }}>
                        <div>
                          <h3>Packing Checklist</h3>
                          <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem', margin: '4px 0 0' }}>
                            Tailored to forecast and activities ({packingItems.filter((i) => i.packed).length}/{packingItems.length} packed)
                          </p>
                        </div>
                        <form onSubmit={addPackItem} style={{ display: 'flex', gap: 8 }}>
                          <input
                            className="input"
                            style={{ width: 220, padding: '8px 12px' }}
                            placeholder="Add custom item..."
                            value={newPackItem}
                            onChange={(e) => setNewPackItem(e.target.value)}
                          />
                          <button type="submit" className="btn btn-secondary" style={{ padding: '8px 12px' }}>
                            <Plus size={16} /> Add
                          </button>
                        </form>
                      </div>

                      <div className="grid-2">
                        {packingItems.map((it, idx) => (
                          <div
                            key={idx}
                            onClick={() => togglePack(idx)}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'space-between',
                              padding: '11px 14px',
                              borderRadius: 10,
                              background: it.packed ? 'var(--bg-tint)' : 'var(--bg-page)',
                              border: `1px solid ${it.packed ? '#99f6e4' : 'var(--border)'}`,
                              cursor: 'pointer',
                            }}
                          >
                            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10, textDecoration: it.packed ? 'line-through' : 'none', opacity: it.packed ? 0.7 : 1 }}>
                              {it.packed ? <CheckSquare size={18} color="var(--brand)" /> : <Square size={18} color="#9ca3af" />}
                              {it.item}
                            </span>
                            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{it.category}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {/* TAB 3: STAYS & TRANSPORT */}
                {activeTab === 'stays' && (
                  <div style={{ display: 'grid', gap: 20 }}>
                    <div className="card">
                      <h3 style={{ marginBottom: 14 }}>Recommended Neighborhoods & Stay Tiers</h3>
                      <div className="grid-3">
                        {(plan.stay_areas || []).map((stay, idx) => (
                          <div key={idx} className="kpi-box" style={{ padding: 16 }}>
                            <span className="status-chip" style={{ marginBottom: 8 }}>{stay.tier}</span>
                            <h4 style={{ fontSize: '1.05rem', margin: '4px 0' }}>{stay.area}</h4>
                            <div style={{ color: 'var(--brand)', fontWeight: 700, fontSize: '0.92rem', marginBottom: 8 }}>
                              {stay.price_range}
                            </div>
                            <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--text-body)', lineHeight: 1.5 }}>
                              {stay.why}
                            </p>
                          </div>
                        ))}
                      </div>

                      <h4 style={{ margin: '20px 0 10px' }}>Check Live Rates (Dates & Guests Pre-filled)</h4>
                      <div className="grid-4">
                        {(plan.hotel_links || []).map((h, i) => (
                          <a key={i} href={h.url} target="_blank" rel="noreferrer" className="kpi-box" style={{ display: 'block' }}>
                            <div style={{ fontWeight: 700, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              {h.provider} <ExternalLink size={14} color="var(--brand)" />
                            </div>
                            <div style={{ fontSize: '0.76rem', color: 'var(--brand)', fontWeight: 600, margin: '4px 0' }}>{h.tag}</div>
                            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>{h.description}</div>
                          </a>
                        ))}
                      </div>
                    </div>

                    <div className="card">
                      <h3 style={{ marginBottom: 12 }}>
                        <Train size={18} style={{ verticalAlign: 'middle', marginRight: 8 }} />
                        Getting There & Local Transportation
                      </h3>
                      <div className="grid-2" style={{ marginBottom: 16 }}>
                        {(plan.transport_links || []).map((t, i) => (
                          <a key={i} href={t.url} target="_blank" rel="noreferrer" className="kpi-box" style={{ display: 'block' }}>
                            <div style={{ fontWeight: 700, display: 'flex', justifyContent: 'space-between' }}>
                              {t.mode} <ExternalLink size={14} color="var(--brand)" />
                            </div>
                            <div style={{ fontSize: '0.76rem', color: 'var(--brand)', fontWeight: 600, margin: '3px 0' }}>{t.badge}</div>
                            <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>{t.description}</div>
                          </a>
                        ))}
                      </div>

                      <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--text-body)', display: 'grid', gap: 6 }}>
                        {(plan.transport_tips || []).map((tip, i) => (
                          <li key={i}>{tip}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}

                {/* TAB 4: FOOD, SAFETY & TIPS */}
                {activeTab === 'culture' && (
                  <div className="grid-2">
                    <div className="card">
                      <h3 style={{ marginBottom: 14 }}>Must-Try Local Food & Dining</h3>
                      <div style={{ display: 'grid', gap: 12 }}>
                        {(plan.local_foods || []).map((f, i) => (
                          <div key={i} className="kpi-box">
                            <div style={{ fontWeight: 700, color: 'var(--coral)' }}>{f.name}</div>
                            <div style={{ fontSize: '0.88rem', color: 'var(--text-body)', marginTop: 4 }}>{f.note}</div>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="card">
                      <h3 style={{ marginBottom: 14 }}>
                        <Shield size={18} style={{ verticalAlign: 'middle', marginRight: 8 }} />
                        Safety, Etiquette & Seasonality
                      </h3>
                      <div className="kpi-box" style={{ marginBottom: 14 }}>
                        <div className="kpi-label">Best Time to Visit</div>
                        <p style={{ margin: '6px 0 0', fontSize: '0.9rem', color: 'var(--text-body)' }}>
                          {plan.best_time_to_visit}
                        </p>
                      </div>
                      <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--text-body)', display: 'grid', gap: 8 }}>
                        {(plan.safety_and_customs || []).map((s, i) => (
                          <li key={i}>{s}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}

                {/* TAB 5: BUDGET PLANNER */}
                {activeTab === 'budget' && (
                  <BudgetPanel
                    budgetData={plan.budget_breakdown}
                    symbol={symbol}
                    days={plan.meta.days}
                    travelers={plan.meta.travelers}
                  />
                )}
              </>
            )}
          </>
        )}

        {/* ==================== SAVED TRIPS ==================== */}
        {mainView === 'saved' && (
          <section>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18 }}>
              <div>
                <h2>Saved Trips Library</h2>
                <p style={{ color: 'var(--text-muted)', margin: '4px 0 0' }}>
                  Reload any saved itinerary, route map, and packing list anytime.
                </p>
              </div>
              <button className="btn btn-primary" onClick={() => setMainView('studio')}>
                + Plan New Trip
              </button>
            </div>

            {loadingTrips ? (
              <div className="card" style={{ textAlign: 'center', padding: 40 }}>
                <Loader2 className="spin" size={28} color="var(--brand)" />
              </div>
            ) : savedTrips.length === 0 ? (
              <div className="card" style={{ textAlign: 'center', padding: 48 }}>
                <FolderHeart size={38} color="var(--brand)" />
                <h3 style={{ marginTop: 10 }}>No saved trips yet</h3>
                <p style={{ color: 'var(--text-muted)' }}>
                  Generate a plan in Trip Planner and click Save Trip.
                </p>
              </div>
            ) : (
              <div className="grid-3">
                {savedTrips.map((trip, i) => (
                  <div key={trip.id} className="attraction-card">
                    <div>
                      <SafeImage
                        src={trip.plan?.meta?.hero_image}
                        alt={trip.destination}
                        fallbackIndex={i}
                        className="attraction-img"
                      />
                      <div style={{ padding: 18 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                          <span className="status-chip">{trip.days} Days</span>
                          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{trip.start_date}</span>
                        </div>
                        <h3 style={{ fontSize: '1.15rem' }}>{trip.destination}</h3>
                        {trip.origin && (
                          <div style={{ fontSize: '0.82rem', color: 'var(--brand)', fontWeight: 600, marginTop: 2 }}>
                            From {trip.origin}
                          </div>
                        )}
                        <div style={{ fontSize: '0.86rem', color: 'var(--text-body)', marginTop: 10, display: 'grid', gap: 4 }}>
                          <div>Travelers: {trip.travelers} • Style: {trip.travel_style}</div>
                          <div>
                            Budget: {trip.currency === 'USD' ? '$' : '₹'}
                            {Number(trip.budget).toLocaleString()}
                          </div>
                          <div>Interests: {trip.interest}</div>
                        </div>
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: 8, padding: '0 18px 18px' }}>
                      <button className="btn btn-primary" style={{ flex: 1 }} onClick={() => handleOpenSavedTrip(trip)}>
                        {trip.plan ? 'Open Full Plan' : 'Load Inputs'}
                      </button>
                      <button className="btn btn-danger" onClick={() => handleDeleteTrip(trip.id)}>
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {/* ==================== PLACE GUIDE ==================== */}
        {mainView === 'guide' && (
          <section style={{ maxWidth: 920, margin: '0 auto' }}>
            <div className="surface" style={{ padding: 24, marginBottom: 20 }}>
              <h2 style={{ marginBottom: 6 }}>Landmark & Place Guide</h2>
              <p style={{ color: 'var(--text-muted)', marginTop: 0, fontSize: '0.92rem' }}>
                Get verified background history, photography, visiting hours, highlights, and tips for any place.
              </p>
              <form onSubmit={handleGuideSearch} style={{ display: 'flex', gap: 10, marginTop: 14 }}>
                <input
                  className="input"
                  placeholder="Enter any attraction (e.g. Basilica of Bom Jesus, Fort Aguada, Eiffel Tower)"
                  value={guideQuery}
                  onChange={(e) => setGuideQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-primary" disabled={guideLoading} style={{ minWidth: 160 }}>
                  {guideLoading ? 'Loading...' : 'Explore Place'}
                </button>
              </form>
            </div>

            {guideResult && (
              <div className="card">
                <div style={{ display: 'grid', gridTemplateColumns: '280px 1fr', gap: 22 }}>
                  <SafeImage
                    src={guideResult.image}
                    alt={guideResult.name}
                    style={{ width: '100%', height: 240, objectFit: 'cover', borderRadius: 12 }}
                  />
                  <div>
                    <span className="status-chip">{guideResult.provider_used}</span>
                    <h2 style={{ margin: '10px 0 8px' }}>{guideResult.name}</h2>
                    <p style={{ color: 'var(--text-body)', lineHeight: 1.6 }}>{guideResult.about}</p>
                    <div className="grid-2" style={{ marginTop: 14 }}>
                      <div className="kpi-box">
                        <div className="kpi-label">Best Time to Visit</div>
                        <div style={{ fontSize: '0.88rem', marginTop: 4 }}>{guideResult.best_time}</div>
                      </div>
                      <div className="kpi-box">
                        <div className="kpi-label">Recommended Duration</div>
                        <div style={{ fontSize: '0.88rem', marginTop: 4 }}>{guideResult.duration}</div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="grid-2" style={{ marginTop: 20 }}>
                  <div className="kpi-box">
                    <h4 style={{ marginBottom: 8 }}>Highlights</h4>
                    <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--text-body)', display: 'grid', gap: 6 }}>
                      {(guideResult.highlights || []).map((h, i) => (
                        <li key={i}>{h}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="kpi-box">
                    <h4 style={{ marginBottom: 8 }}>Practical Tips</h4>
                    <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--text-body)', display: 'grid', gap: 6 }}>
                      {(guideResult.tips || []).map((t, i) => (
                        <li key={i}>{t}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            )}
          </section>
        )}

        {/* ==================== TRAVEL ASSISTANT ==================== */}
        {mainView === 'chat' && (
          <section style={{ maxWidth: 880, margin: '0 auto' }}>
            <div className="surface" style={{ padding: 24 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 14 }}>
                <div>
                  <h2>Travel Assistant</h2>
                  <p style={{ color: 'var(--text-muted)', margin: '4px 0 0', fontSize: '0.88rem' }}>
                    Trip-aware concierge for <strong>{plan?.meta?.verified_location?.display_name || destination}</strong>
                  </p>
                </div>
                <div className="chip-row" style={{ marginTop: 0 }}>
                  {[
                    'Best local food spots?',
                    'Plan for a rainy afternoon',
                    'Local transport & safety tips',
                    'Hidden gems nearby',
                  ].map((q) => (
                    <button key={q} className="chip" onClick={() => handleSendChat(q)}>
                      {q}
                    </button>
                  ))}
                </div>
              </div>

              <div
                style={{
                  minHeight: 320,
                  maxHeight: 460,
                  overflowY: 'auto',
                  padding: 16,
                  borderRadius: 12,
                  background: 'var(--bg-page)',
                  border: '1px solid var(--border)',
                  display: 'grid',
                  gap: 12,
                  alignContent: 'start',
                  marginBottom: 14,
                }}
              >
                {chatHistory.length === 0 && (
                  <p style={{ color: 'var(--text-muted)', textAlign: 'center', marginTop: 80 }}>
                    Ask anything about your trip, food, transit, customs, or itinerary adjustments.
                  </p>
                )}
                {chatHistory.map((m, i) => (
                  <div
                    key={i}
                    style={{
                      justifySelf: m.role === 'user' ? 'end' : 'start',
                      maxWidth: '82%',
                      padding: '11px 15px',
                      borderRadius: 12,
                      background: m.role === 'user' ? 'var(--brand)' : '#ffffff',
                      color: m.role === 'user' ? '#ffffff' : 'var(--text-main)',
                      border: `1px solid ${m.role === 'user' ? 'var(--brand)' : 'var(--border)'}`,
                      whiteSpace: 'pre-wrap',
                      lineHeight: 1.55,
                      fontSize: '0.92rem',
                    }}
                  >
                    {m.content}
                    {m.provider && (
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: 6 }}>
                        via {m.provider}
                      </div>
                    )}
                  </div>
                ))}
                {chatLoading && (
                  <div style={{ color: 'var(--brand)', fontSize: '0.88rem', fontWeight: 600 }}>
                    Preparing recommendations...
                  </div>
                )}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  handleSendChat()
                }}
                style={{ display: 'flex', gap: 10 }}
              >
                <input
                  className="input"
                  placeholder="Ask your travel assistant..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                />
                <button type="submit" className="btn btn-primary" disabled={chatLoading}>
                  <Send size={16} /> Send
                </button>
              </form>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}
