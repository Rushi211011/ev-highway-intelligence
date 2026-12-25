
import { useEffect, useMemo } from 'react'

import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Popup,
  useMap,
} from 'react-leaflet'

import type { LatLngTuple } from 'leaflet'

import type { JourneyPlanResponse } from '../types'

import 'leaflet/dist/leaflet.css'

interface DynamicRouteMapProps {
  journey: JourneyPlanResponse
}

function FitRoute({
  points,
}: {
  points: LatLngTuple[]
}) {
  const map = useMap()

  useEffect(() => {
    if (points.length > 0) {
      map.fitBounds(points, {
        padding: [30, 30],
      })
    }
  }, [map, points])

  return null
}

function formatValue(
  value: number | null | undefined,
  unit: string
) {
  return typeof value === 'number' &&
    Number.isFinite(value)
    ? `${value.toFixed(1)} ${unit}`
    : 'Unknown'
}

export default function DynamicRouteMap({
  journey,
}: DynamicRouteMapProps) {

  const route = useMemo<LatLngTuple[]>(
    () =>
      journey.route.route_points.map(
        (point) => [
          point.latitude,
          point.longitude,
        ]
      ),
    [journey.route.route_points]
  )

  const rankedStations = useMemo(
    () =>
      new Map(
        journey.ranked_stations.map(
          (station) => [
            station.tomtom_station_id,
            station,
          ]
        )
      ),
    [journey.ranked_stations]
  )

  const preferredId =
    journey.preferred_station?.tomtom_station_id

  const origin = journey.request.origin
  const destination = journey.request.destination

  const originPoint: LatLngTuple = [
    origin.latitude,
    origin.longitude,
  ]

  const destinationPoint: LatLngTuple = [
    destination.latitude,
    destination.longitude,
  ]

  const bounds = useMemo<LatLngTuple[]>(
    () => [
      ...route,
      [origin.latitude, origin.longitude],
      [destination.latitude, destination.longitude],
    ],
    [
      route,
      origin.latitude,
      origin.longitude,
      destination.latitude,
      destination.longitude,
    ]
  )

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">

      <div className="p-5">

        <h2 className="text-xl font-bold text-slate-900">
          Dynamic Journey Map
        </h2>

        <p className="text-sm text-slate-500 mt-1">
          {origin.location_name}
          {' → '}
          {destination.location_name}
        </p>

        <div className="flex flex-wrap gap-4 mt-4 text-xs">

          <span className="flex items-center gap-2">
            <span className="w-5 h-1 bg-emerald-600 rounded" />
            Baseline route
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-emerald-500 rounded-full" />
            Preferred charger
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-blue-500 rounded-full" />
            Ranked alternative
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-amber-500 rounded-full" />
            Estimated reachable
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-red-500 rounded-full" />
            Estimated unreachable
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-slate-400 rounded-full" />
            Other station
          </span>

        </div>

      </div>

      <div style={{
        position: 'relative',
        zIndex: 0,
      }}>

        <MapContainer
          center={originPoint}
          zoom={9}
          scrollWheelZoom={true}
          style={{
            height: '480px',
            width: '100%',
          }}
        >

          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <FitRoute points={bounds} />

          {route.length > 0 && (
            <Polyline
              positions={route}
              pathOptions={{
                color: '#059669',
                weight: 5,
                opacity: 0.9,
              }}
            />
          )}

          {/* Charging stations */}

          {journey.stations.map((station) => {

            const recommendation =
              rankedStations.get(
                station.tomtom_station_id
              )

            const data = recommendation ?? station

            const isPreferred =
              station.tomtom_station_id ===
              preferredId

            const isRanked =
              recommendation !== undefined

            const color = isPreferred
              ? '#059669'
              : isRanked
                ? '#2563eb'
                : data.reachability_status ===
                    'WITHIN_RESERVE'
                  ? '#f59e0b'
                  : data.reachability_status ===
                      'UNREACHABLE'
                    ? '#ef4444'
                    : '#94a3b8'

            return (
              <CircleMarker
                key={station.tomtom_station_id}
                center={[
                  station.latitude,
                  station.longitude,
                ]}
                radius={
                  isPreferred
                    ? 12
                    : isRanked
                      ? 9
                      : 5
                }
                pathOptions={{
                  color: '#ffffff',
                  weight: 2,
                  fillColor: color,
                  fillOpacity: 0.95,
                }}
              >

                <Popup>

                  <div className="space-y-1">

                    <strong>
                      {station.station_name}
                    </strong>

                    {isPreferred && (
                      <p className="font-semibold text-emerald-700">
                        Preferred provisional charger
                      </p>
                    )}

                    {data.rank != null && (
                      <p>Rank: {data.rank}</p>
                    )}

                    <p>
                      Arrival battery: {' '}
                      {formatValue(
                        data.estimated_arrival_soc_percent,
                        '%'
                      )}
                    </p>

                    <p>
                      Target charge: {' '}
                      {formatValue(
                        data.target_soc_percent,
                        '%'
                      )}
                    </p>

                    <p>
                      Observed queue estimate: {' '}
                      {formatValue(
                        data.estimated_wait_minutes,
                        'min'
                      )}
                    </p>

                    <p>
                      Charging duration: {' '}
                      {formatValue(
                        data.charging_time_minutes,
                        'min'
                      )}
                    </p>

                    <p>
                      Reachability: {' '}
                      {data.reachability_status
                        ?.replaceAll('_', ' ') ??
                        'Unknown'}
                    </p>

                    <p>
                      {station.address ?? ''}
                    </p>

                    <p className="text-xs text-slate-500">
                      Estimates are provisional.
                      Availability at arrival is
                      not guaranteed.
                    </p>

                  </div>

                </Popup>

              </CircleMarker>
            )
          })}

          {/* Origin */}

          <CircleMarker
            center={originPoint}
            radius={11}
            pathOptions={{
              color: '#ffffff',
              weight: 3,
              fillColor: '#047857',
              fillOpacity: 1,
            }}
          >
            <Popup>
              <strong>Starting location</strong>
              <p>{origin.location_name}</p>
              <p>
                Starting battery: {' '}
                {journey.request.starting_soc_percent}%
              </p>
            </Popup>
          </CircleMarker>

          {/* Destination */}

          <CircleMarker
            center={destinationPoint}
            radius={11}
            pathOptions={{
              color: '#ffffff',
              weight: 3,
              fillColor: '#7c3aed',
              fillOpacity: 1,
            }}
          >
            <Popup>
              <strong>Destination</strong>
              <p>{destination.location_name}</p>
            </Popup>
          </CircleMarker>

        </MapContainer>

      </div>

      <div className="px-5 py-3 bg-slate-50 text-xs text-slate-500">

        {journey.route.distance_km.toFixed(2)} km
        {' · '}
        {journey.stations.length} stations screened
        {' · '}
        {journey.ranked_stations.length} ranked stations

        <p className="mt-1">
          Map displays the baseline route, not the
          verified driving path through a recommended
          charging station.
        </p>

      </div>

    </div>
  )
}
