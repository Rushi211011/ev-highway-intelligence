
import { useEffect, useState } from 'react'
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Popup,
  useMap,
} from 'react-leaflet'
import type { LatLngTuple } from 'leaflet'
import 'leaflet/dist/leaflet.css'

interface Station {
  station_id: number
  station_name: string
  latitude: number
  longitude: number
}

interface MapRecommendation {
  station_id: number
  station_name: string
  final_rank?: number
  rank?: number
}

interface RouteMapProps {
  recommendations: MapRecommendation[]
  routeId?: number
}

const API_BASE = 'http://127.0.0.1:8000'

function FitRoute({ points }: { points: LatLngTuple[] }) {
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

export default function RouteMap({
  recommendations,
  routeId,
}: RouteMapProps) {
  const [route, setRoute] = useState<LatLngTuple[]>([])
  const [stations, setStations] = useState<Station[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function loadMapData() {
      try {
        setLoading(true)
        setError('')

        const routeUrl = routeId
          ? `${API_BASE}/api/maps/route?route_id=${routeId}`
          : `${API_BASE}/api/maps/route`

        const [routeResponse, stationResponse] =
          await Promise.all([
            fetch(routeUrl, {
              signal: controller.signal,
            }),
            fetch(`${API_BASE}/api/maps/stations`, {
              signal: controller.signal,
            }),
          ])

        if (!routeResponse.ok || !stationResponse.ok) {
          throw new Error('Unable to retrieve map data')
        }

        const routeData = await routeResponse.json()
        const stationData = await stationResponse.json()

        const coordinates: LatLngTuple[] =
          routeData.geometry.coordinates.map(
            (point: number[]) =>
              [point[1], point[0]] as LatLngTuple
          )

        setRoute(coordinates)
        setStations(stationData.stations ?? [])
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error
              ? err.message
              : 'Map data could not be loaded'
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    loadMapData()

    return () => controller.abort()
  }, [routeId])

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="p-5">
        <h2 className="text-xl font-bold text-slate-900">
          Pune–Mumbai Route Map
        </h2>

        <p className="text-sm text-slate-500 mt-1">
          Highway route and charging station locations
        </p>

        <div className="flex flex-wrap gap-4 mt-4 text-xs">
          <span className="flex items-center gap-2">
            <span className="w-5 h-1 bg-emerald-600 rounded" />
            Highway route
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-slate-400 rounded-full" />
            Charging station
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-emerald-500 rounded-full" />
            Top candidate
          </span>

          <span className="flex items-center gap-2">
            <span className="w-3 h-3 bg-blue-500 rounded-full" />
            Alternative
          </span>
        </div>
      </div>

      {loading ? (
        <div className="p-10 text-center text-slate-500">
          Loading route and charging stations...
        </div>
      ) : error ? (
        <div className="p-6 text-red-600">
          {error}
        </div>
      ) : (
        <div style={{ position: 'relative', zIndex: 0 }}>
          <MapContainer
            center={[18.78, 73.35]}
            zoom={9}
            scrollWheelZoom={true}
            style={{
              height: '440px',
              width: '100%',
            }}
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            />

            <FitRoute points={route} />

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

            {stations.map((station) => {
              const recommendation = recommendations.find(
                (item) =>
                  Number(item.station_id) ===
                  Number(station.station_id)
              )

              const rank =
                recommendation?.final_rank ??
                recommendation?.rank

              const isBest = rank === 1

              const color = isBest
                ? '#059669'
                : recommendation
                  ? '#2563eb'
                  : '#64748b'

              return (
                <CircleMarker
                  key={station.station_id}
                  center={[
                    station.latitude,
                    station.longitude,
                  ]}
                  radius={
                    isBest ? 11 : recommendation ? 8 : 5
                  }
                  pathOptions={{
                    color: '#ffffff',
                    weight: 2,
                    fillColor: color,
                    fillOpacity: 0.95,
                  }}
                >
                  <Popup>
                    <strong>{station.station_name}</strong>

                    <p>Station ID: {station.station_id}</p>

                    {recommendation ? (
                      <p>Recommendation rank: {rank ?? '—'}</p>
                    ) : (
                      <p>Charging station record</p>
                    )}

                    <p>Current availability not verified.</p>
                  </Popup>
                </CircleMarker>
              )
            })}
          </MapContainer>
        </div>
      )}

      <div className="px-5 py-3 bg-slate-50 text-xs text-slate-500">
        {stations.length} station records · Research prototype
        · Stored geographic data
      </div>
    </div>
  )
}
