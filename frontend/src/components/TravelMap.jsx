import { useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import { ExternalLink, LocateFixed, Navigation } from 'lucide-react'
import { api } from '../api'

const DAY_COLORS = [
  '#EA4335', // Google Red
  '#1A73E8', // Google Blue
  '#188038', // Google Green
  '#E37400', // Google Amber
  '#9334E6', // Purple
  '#007B83', // Teal
]

const TILE_LAYERS = {
  map: {
    label: 'Map',
    url: 'https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}',
    fallback: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: 'Map data &copy; Google / OpenStreetMap',
  },
  satellite: {
    label: 'Satellite',
    url: 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
    fallback: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Imagery &copy; Google / Esri',
  },
  terrain: {
    label: 'Terrain',
    url: 'https://mt1.google.com/vt/lyrs=p&x={x}&y={y}&z={z}',
    fallback: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: 'Terrain &copy; Google / OpenStreetMap',
  },
}

function makeTeardropIcon(number, color, isFocused) {
  const scale = isFocused ? 'transform: scale(1.18);' : ''
  return L.divIcon({
    className: 'custom-map-pin',
    html: `
      <div style="position:relative;width:32px;height:40px;${scale}transition:transform .15s ease;">
        <svg viewBox="0 0 32 40" width="32" height="40" style="filter:drop-shadow(0 3px 5px rgba(0,0,0,0.38));">
          <path d="M16 0C7.16 0 0 7.16 0 16c0 11.2 16 24 16 24s16-12.8 16-24C32 7.16 24.84 0 16 0z" fill="${color}" stroke="#ffffff" stroke-width="2"/>
        </svg>
        <span style="position:absolute;top:6px;left:0;right:0;text-align:center;color:#ffffff;font-weight:800;font-size:12px;font-family:Inter,sans-serif;">${number}</span>
      </div>
    `,
    iconSize: [32, 40],
    iconAnchor: [16, 40],
    popupAnchor: [0, -36],
  })
}

export default function TravelMap({ center, days = [], selectedDay = 'all', focusStop = null }) {
  const mapRef = useRef(null)
  const instanceRef = useRef(null)
  const tileRef = useRef(null)
  const layerGroupRef = useRef(null)
  const boundsRef = useRef(null)

  const [mapStyle, setMapStyle] = useState('map')
  const [routeStats, setRouteStats] = useState(null)

  const visibleStops = useMemo(() => {
    const visibleDays =
      selectedDay === 'all'
        ? days
        : days.filter((d) => Number(d.day_number) === Number(selectedDay))

    const stops = []
    visibleDays.forEach((day) => {
      ;(day.activities || []).forEach((act) => {
        if (typeof act.lat === 'number' && typeof act.lon === 'number') {
          stops.push({
            ...act,
            day_number: day.day_number,
            color: DAY_COLORS[(day.day_number - 1) % DAY_COLORS.length],
          })
        }
      })
    })
    return stops
  }, [days, selectedDay])

  const googleMapsRouteUrl = useMemo(() => {
    if (visibleStops.length === 0) return ''
    if (visibleStops.length === 1) {
      const s = visibleStops[0]
      return `https://www.google.com/maps/search/?api=1&query=${s.lat},${s.lon}`
    }
    const origin = `${visibleStops[0].lat},${visibleStops[0].lon}`
    const dest = `${visibleStops[visibleStops.length - 1].lat},${visibleStops[visibleStops.length - 1].lon}`
    const waypoints = visibleStops
      .slice(1, 9)
      .slice(0, -1)
      .map((s) => `${s.lat},${s.lon}`)
      .join('|')
    return `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent(dest)}${
      waypoints ? `&waypoints=${encodeURIComponent(waypoints)}` : ''
    }`
  }, [visibleStops])

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapRef.current || instanceRef.current) return
    const map = L.map(mapRef.current, {
      center: [center?.latitude || 20, center?.longitude || 77],
      zoom: 13,
      zoomControl: false,
      scrollWheelZoom: true,
    })

    L.control.zoom({ position: 'bottomright' }).addTo(map)
    L.control.scale({ position: 'bottomleft', imperial: false }).addTo(map)

    layerGroupRef.current = L.layerGroup().addTo(map)
    instanceRef.current = map

    return () => {
      map.remove()
      instanceRef.current = null
      layerGroupRef.current = null
      tileRef.current = null
    }
  }, [])

  // Switch Map / Satellite / Terrain tiles like Google Maps
  useEffect(() => {
    const map = instanceRef.current
    if (!map) return
    if (tileRef.current) {
      map.removeLayer(tileRef.current)
    }
    const cfg = TILE_LAYERS[mapStyle] || TILE_LAYERS.map
    let switchedToFallback = false
    const layer = L.tileLayer(cfg.url, {
      attribution: cfg.attribution,
      maxZoom: 20,
    })
    layer.on('tileerror', () => {
      if (!switchedToFallback) {
        switchedToFallback = true
        layer.setUrl(cfg.fallback)
      }
    })
    layer.addTo(map)
    tileRef.current = layer
  }, [mapStyle])

  // Plot markers + real road route
  useEffect(() => {
    const map = instanceRef.current
    const group = layerGroupRef.current
    if (!map || !group) return

    let cancelled = false
    group.clearLayers()
    setRouteStats(null)

    const allCoords = []
    visibleStops.forEach((stop, idx) => {
      const latLng = [stop.lat, stop.lon]
      allCoords.push(latLng)

      const isFocused =
        focusStop &&
        Math.abs(focusStop.lat - stop.lat) < 0.0001 &&
        Math.abs(focusStop.lon - stop.lon) < 0.0001

      const marker = L.marker(latLng, {
        icon: makeTeardropIcon(idx + 1, stop.color, isFocused),
        zIndexOffset: isFocused ? 500 : 100,
      })

      marker.bindTooltip(`${idx + 1}. ${stop.place}`, {
        direction: 'top',
        offset: [0, -34],
      })

      const gmapsStopUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
        `${stop.place}`
      )}&query_place_id=&center=${stop.lat},${stop.lon}`

      const thumbHtml = stop.image
        ? `<img src="${stop.image}" style="width:100%;height:105px;object-fit:cover;border-radius:8px;margin-bottom:8px;" onerror="this.style.display='none'"/>`
        : ''

      marker.bindPopup(
        `<div style="width:225px;font-family:Inter,sans-serif;color:#111827;">
          ${thumbHtml}
          <div style="font-size:11px;font-weight:700;color:${stop.color};text-transform:uppercase;">
            Day ${stop.day_number} • ${stop.period} • ${stop.time}
          </div>
          <div style="font-size:14px;font-weight:800;margin:3px 0 4px;">${stop.place}</div>
          <div style="font-size:12px;color:#4b5563;line-height:1.4;margin-bottom:8px;">${stop.title}</div>
          <a href="${gmapsStopUrl}" target="_blank" rel="noreferrer"
             style="display:inline-block;padding:5px 10px;border-radius:6px;background:#1A73E8;color:#fff;font-size:11px;font-weight:600;text-decoration:none;">
            Open in Google Maps ↗
          </a>
        </div>`
      )
      marker.addTo(group)
    })

    if (allCoords.length > 0) {
      const bounds = L.latLngBounds(allCoords)
      boundsRef.current = bounds
      map.fitBounds(bounds, { padding: [42, 42], maxZoom: 15 })
    } else if (center?.latitude && center?.longitude) {
      map.setView([center.latitude, center.longitude], 13)
    }

    // Fetch real road-following route geometry via OSRM
    if (allCoords.length >= 2) {
      api
        .route(allCoords)
        .then((res) => {
          if (cancelled || !layerGroupRef.current) return
          const pathCoords = res.coords && res.coords.length >= 2 ? res.coords : allCoords
          // Google Maps-style blue route casing + bright inner line
          L.polyline(pathCoords, {
            color: '#174EA6',
            weight: 7,
            opacity: 0.85,
            lineJoin: 'round',
          }).addTo(layerGroupRef.current)
          L.polyline(pathCoords, {
            color: '#4285F4',
            weight: 4,
            opacity: 0.95,
            lineJoin: 'round',
          }).addTo(layerGroupRef.current)

          if (res.distance_km != null) {
            setRouteStats({
              distance_km: res.distance_km,
              duration_min: res.duration_min,
            })
          }
        })
        .catch(() => {
          if (cancelled || !layerGroupRef.current) return
          L.polyline(allCoords, {
            color: '#1A73E8',
            weight: 4,
            opacity: 0.85,
            dashArray: '6 6',
          }).addTo(layerGroupRef.current)
        })
    }

    return () => {
      cancelled = true
    }
  }, [center, visibleStops, focusStop])

  useEffect(() => {
    const map = instanceRef.current
    if (!map || !focusStop) return
    if (typeof focusStop.lat === 'number' && typeof focusStop.lon === 'number') {
      map.flyTo([focusStop.lat, focusStop.lon], 15, { duration: 0.65 })
    }
  }, [focusStop])

  const handleRecenter = () => {
    const map = instanceRef.current
    if (!map) return
    if (boundsRef.current) {
      map.fitBounds(boundsRef.current, { padding: [42, 42], maxZoom: 15 })
    } else if (center?.latitude && center?.longitude) {
      map.setView([center.latitude, center.longitude], 13)
    }
  }

  return (
    <div className="card" style={{ padding: 14 }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 8,
          padding: '2px 2px 10px',
        }}
      >
        <div>
          <div style={{ fontWeight: 700, fontSize: '0.96rem', color: 'var(--text-main)' }}>
            Interactive Route Map
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            {routeStats
              ? `Road route: ${routeStats.distance_km} km • ~${routeStats.duration_min} min drive`
              : 'Click any stop or teardrop pin for details'}
          </div>
        </div>

        {googleMapsRouteUrl && (
          <a
            href={googleMapsRouteUrl}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary"
            style={{ padding: '6px 11px', fontSize: '0.78rem' }}
          >
            <Navigation size={13} color="#1A73E8" /> Open in Google Maps <ExternalLink size={12} />
          </a>
        )}
      </div>

      <div style={{ position: 'relative' }}>
        {/* Google Maps style Layer Switcher */}
        <div
          style={{
            position: 'absolute',
            top: 10,
            left: 10,
            zIndex: 450,
            display: 'inline-flex',
            background: '#ffffff',
            borderRadius: 8,
            padding: 3,
            boxShadow: '0 2px 6px rgba(0,0,0,0.22)',
            border: '1px solid #e5e7eb',
            gap: 2,
          }}
        >
          {Object.entries(TILE_LAYERS).map(([key, cfg]) => (
            <button
              key={key}
              type="button"
              onClick={() => setMapStyle(key)}
              style={{
                border: 'none',
                borderRadius: 6,
                padding: '5px 10px',
                fontSize: '0.76rem',
                fontWeight: 700,
                cursor: 'pointer',
                background: mapStyle === key ? '#1A73E8' : 'transparent',
                color: mapStyle === key ? '#ffffff' : '#374151',
              }}
            >
              {cfg.label}
            </button>
          ))}
        </div>

        {/* Recenter button */}
        <button
          type="button"
          onClick={handleRecenter}
          title="Recenter route"
          style={{
            position: 'absolute',
            top: 10,
            right: 10,
            zIndex: 450,
            background: '#ffffff',
            border: '1px solid #e5e7eb',
            borderRadius: 8,
            width: 34,
            height: 34,
            display: 'grid',
            placeItems: 'center',
            cursor: 'pointer',
            boxShadow: '0 2px 6px rgba(0,0,0,0.22)',
          }}
        >
          <LocateFixed size={16} color="#374151" />
        </button>

        <div
          ref={mapRef}
          style={{
            width: '100%',
            height: 460,
            borderRadius: 10,
            overflow: 'hidden',
            border: '1px solid var(--border)',
          }}
        />
      </div>
    </div>
  )
}
