
export interface VehicleProfile {
  vehicle_name: string
  battery_capacity_kwh: number
  vehicle_mass_kg: number
  base_consumption_kwh_per_km: number
  minimum_soc_percent: number
  max_charging_power_kw: number
  compatible_connectors: string[]
}

export interface RecommendationRequest {
  vehicle: string
  current_soc: number
  target_soc: number
  assumed_charger_power_kw: number
  allow_stale: boolean
  limit: number
}

export interface Recommendation {
    route_id?: number
  final_rank: number
  station_id: number
  station_name: string
  arrival_soc_percent: number
  destination_soc_percent: number
  distance_to_station_km: number
  queue_wait_minutes: number
  charging_time_minutes: number
  detour_time_minutes: number
  total_journey_time_minutes: number
  additional_journey_time_minutes: number
  available_connectors: number
  occupied_connectors: number
  data_freshness: string
  charger_status: string
}

export interface RecommendationResponse {
  status: string
  count: number
  execution_time_seconds: number
  total_eligible_stations: number
  best_recommendation: Recommendation | null
  recommendations: Recommendation[]
  warning: string
}
export * from './journey'