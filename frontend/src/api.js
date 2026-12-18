const API_BASE = '/api'

function getToken() {
  return localStorage.getItem('ai_travel_planner_token') || ''
}

export function setToken(token) {
  if (token) {
    localStorage.setItem('ai_travel_planner_token', token)
  } else {
    localStorage.removeItem('ai_travel_planner_token')
  }
}

async function request(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  const token = getToken()
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`)
  }
  return data
}

export const api = {
  health: () => request('/health'),
  login: (username, password) =>
    request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  register: (username, password) =>
    request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  demoLogin: () =>
    request('/auth/demo', {
      method: 'POST',
    }),
  me: () => request('/auth/me'),
  generatePlan: (payload) =>
    request('/plan/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getGuide: (place, destination, interests) =>
    request('/guide', {
      method: 'POST',
      body: JSON.stringify({ place, destination, interests }),
    }),
  chat: (question, trip_context, history) =>
    request('/chat', {
      method: 'POST',
      body: JSON.stringify({ question, trip_context, history }),
    }),
  listTrips: () => request('/trips'),
  saveTrip: (payload) =>
    request('/trips', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteTrip: (tripId) =>
    request(`/trips/${tripId}`, {
      method: 'DELETE',
    }),
  route: (points) =>
    request('/route', {
      method: 'POST',
      body: JSON.stringify({ points }),
    }),
}
