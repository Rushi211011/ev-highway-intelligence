import axios from 'axios'

import type {
  VehicleProfile,
  RecommendationRequest,
  RecommendationResponse,
  JourneyPlanRequest,
  JourneyPlanResponse,
  JourneyLocation,
} from '../types'

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    'http://127.0.0.1:8000',

  timeout: 400000,
})

// System health

export async function getHealth() {
  const response = await api.get('/health')
  return response.data
}

// Vehicle profiles

export async function getVehicles() {
  const response = await api.get<{
    profiles: Record<string, VehicleProfile>
  }>('/api/analytics/vehicles')

  return response.data.profiles
}

// Existing recommendation engine

export async function generateRecommendations(
  request: RecommendationRequest
) {
  const response =
    await api.post<RecommendationResponse>(
      '/api/recommendations/generate',
      request
    )

  return response.data
}

// New dynamic journey planning engine

export async function planJourney(
  request: JourneyPlanRequest
) {
  const response =
    await api.post<JourneyPlanResponse>(
      '/api/journeys/plan',
      request
    )

  return response.data
}
// Dynamic location search

export async function searchLocations(
  query: string,
  limit = 5
) {
  const response = await api.post<{
    status: string
    count: number
    locations: JourneyLocation[]
  }>(
    '/api/journeys/locations',
    {
      query,
      limit,
    }
  )

  return response.data.locations
}
// Dynamic journey refresh

export async function refreshJourney(
  journeyId: string
) {

  const response =
    await api.post<JourneyPlanResponse>(
      '/api/journeys/refresh',
      {
        journey_id: journeyId
      }
    )

  return response.data
}
export default api