import axios from 'axios'

const baseURL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? 'http://localhost:8000/api' : '')

const api = axios.create({
  baseURL,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
})

export const getHealthStatus = async () => {
  const response = await api.get('/health/')
  return response.data
}

export const searchLocations = async (query) => {
  const response = await api.get('/locations/', {
    params: { q: query },
  })
  return response.data
}

export const generateRoutes = async (payload) => {
  const response = await api.post('/routes/', payload)
  return response.data
}

export const analyzeRoutes = async ({
  origin_location,
  destination_location,
  departure_datetime,
  checkpoint_interval_miles,
  load_weight_lb,
}) => {
  const response = await api.post('/analyze-routes/', {
    origin_location,
    destination_location,
    departure_datetime,
    checkpoint_interval_miles,
    load_weight_lb,
  })
  return response.data
}

export default api
