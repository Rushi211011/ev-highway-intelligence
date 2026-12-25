export type VehicleKey =
  | 'compact_ev'
  | 'standard_ev'
  | 'long_range_ev'

export interface JourneyLocation {
  location_name: string
  latitude: number
  longitude: number
}

export interface LocationSearchRequest {
  query: string
  limit: number
}

export interface JourneyPlanRequest {
  origin: JourneyLocation
  destination: JourneyLocation
  vehicle_key: VehicleKey
  current_soc: number
}

export interface RoutePoint {
  latitude: number
  longitude: number
}

export interface DynamicRoute {
  origin: string
  destination: string
  distance_km: number
  travel_time_minutes: number
  traffic_delay_minutes: number
  no_traffic_time_minutes: number
  total_route_points: number
  departure_time: string
  arrival_time: string
  collected_at: string
  source: string
  route_points: RoutePoint[]
}

export interface BatteryProfilePoint {
  distance_km: number
  elevation_m: number
  battery_soc_percent: number
  energy_consumed_kwh: number
  gradient_quality_warning?: boolean
  battery_depleted?: boolean
}

export interface ElevationPoint {
  point_id: number
  latitude: number
  longitude: number
  distance_along_route_km: number
  elevation_m: number
  gradient_percent: number
  terrain_type: string
  gradient_quality_warning?: boolean
}

export interface DynamicEnergySummary {
  vehicle: string
  route_distance_km: number
  vehicle_profile: string
  battery_capacity_kwh: number
  starting_soc_percent: number
  minimum_reserve_percent: number
  available_energy_kwh: number
  reserve_energy_kwh: number
  base_energy_kwh: number
  uphill_energy_kwh: number
  regenerative_energy_kwh: number
  traffic_energy_kwh: number
  total_energy_kwh: number
  additional_energy_required_kwh: number
  arrival_soc_percent: number
  reserve_breach_distance_km: number | null
  battery_depletion_distance_km: number | null
  charging_required: boolean
  journey_status: string
  model_confidence: string
}

export interface DynamicEnergy {
  summary: DynamicEnergySummary
  battery_profile: BatteryProfilePoint[]
}

export interface DynamicStation {
  tomtom_station_id: string
  availability_id?: string | null
  station_name: string
  latitude: number
  longitude: number
  address?: string

  rank?: number | null

  distance_from_route_km?: number | null
  distance_along_route_km?: number | null
  distance_to_station_km?: number | null

  estimated_arrival_soc_percent?: number | null
  target_soc_percent?: number | null
  estimated_destination_soc_percent?: number | null

  reachability_status?: string
  availability_status?: string
  queue_status?: string
  queue_confidence?: string

  estimated_wait_minutes?: number | null
  lower_wait_minutes?: number | null
  upper_wait_minutes?: number | null
  arrival_wait_minutes?: number | null

  charging_time_minutes?: number | null
  charging_stop_overhead_minutes?: number | null
  effective_waiting_time_minutes?: number | null

  charger_power_kw?: number | null
  effective_power_kw?: number | null

  additional_distance_km?: number | null
  additional_time_minutes?: number | null
  snapshot_journey_time_minutes?: number | null
  journey_time_difference_minutes?: number | null

  ranking_status?: string
  ranking_reason?: string
  recommendation_confidence?: string
  route_validation_status?: string
  route_comparison_status?: string

  additional_stop_required?: boolean
  road_route_checked?: boolean
  availability_collected_at?: string | null
}

export interface DynamicRankingSummary {
  stations_evaluated: number
  ranked_stations: number
  unranked_stations: number
  preferred_station: string | null
  preferred_station_id: string | null
  fastest_station: string | null
  fastest_snapshot_journey_minutes: number | null
  recommendation_confidence: string
  route_validation_status: string
  arrival_queue_prediction_available: boolean
}

export interface JourneyPlanResponse {
      journey_id?: string

  journey_expires_at?: string

  refresh?: JourneyRefreshInfo
    status: string

request: {
  origin: JourneyLocation
  destination: JourneyLocation
  vehicle_profile: VehicleKey
  vehicle_name: string
  starting_soc_percent: number
  departure_time: string
}
  journey_status: string
  route: DynamicRoute
  energy: DynamicEnergy

  elevation: {
    summary: Record<string, unknown>
    points: ElevationPoint[]
  }

  station_discovery: Record<string, unknown>
  reachability: Record<string, unknown>
  queue: Record<string, unknown>
  charging: Record<string, unknown>
  ranking: DynamicRankingSummary

  stations: DynamicStation[]
  ranked_stations: DynamicStation[]
  unranked_stations: DynamicStation[]
  preferred_station: DynamicStation | null

  metadata: {
  started_at: string
  completed_at: string
  processing_time_seconds: number
  model_confidence: string
  arrival_queue_prediction_available: boolean
  database_records_modified: boolean
  limitations: string[]
}
}
export interface JourneyRefreshInfo {

  refreshed_at: string

  processing_time_seconds: number

  previous_station_id: string | null

  previous_station_name: string | null

  current_station_id: string | null

  current_station_name: string | null

  recommendation_changed: boolean

  change_type: string

  message: string

  stations_refreshed: number

  successful_availability_requests: number

  rate_limited: boolean

  route_recalculated: boolean

  elevation_recalculated: boolean

  energy_recalculated: boolean

  traffic_refreshed: boolean

  arrival_queue_prediction_available: boolean

  model_confidence: string
}