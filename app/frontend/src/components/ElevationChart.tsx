
import { useEffect, useState } from 'react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

interface ElevationPoint {
  point_number: number
  distance_km: number
  elevation_m: number
  gradient_percent: number | null
  terrain_type: string
}

interface ElevationData {
  route_id: number
  count: number
  min_elevation_m: number
  max_elevation_m: number
  average_elevation_m: number
  points: ElevationPoint[]
}

interface ElevationChartProps {
  routeId?: number
}

export default function ElevationChart({
  routeId,
}: ElevationChartProps) {
  const [data, setData] = useState<ElevationData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function loadElevation() {
      try {
        setLoading(true)
        setError('')

        const url = routeId
          ? `http://127.0.0.1:8000/api/elevation/?route_id=${routeId}`
          : 'http://127.0.0.1:8000/api/elevation/'

        const response = await fetch(url, {
          signal: controller.signal,
        })

        if (!response.ok) {
          throw new Error('Unable to retrieve elevation data')
        }

        const result = await response.json()
        setData(result)
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error
              ? err.message
              : 'Elevation data unavailable'
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    loadElevation()

    return () => controller.abort()
  }, [routeId])

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
      <h2 className="text-xl font-bold text-slate-900">
        Route Elevation Profile
      </h2>

      <p className="text-sm text-slate-500 mt-1">
        Terrain analysis across the Pune–Mumbai corridor
      </p>

      {loading ? (
        <div className="p-10 text-center text-slate-500">
          Loading elevation data...
        </div>
      ) : error ? (
        <div className="p-6 text-red-600">
          {error}
        </div>
      ) : data ? (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-5">

            <div className="bg-slate-50 rounded-xl p-3">
              <p className="text-xs text-slate-500">
                Data Points
              </p>
              <p className="text-xl font-bold">
                {data.count}
              </p>
            </div>

            <div className="bg-emerald-50 rounded-xl p-3">
              <p className="text-xs text-slate-500">
                Maximum
              </p>
              <p className="text-xl font-bold text-emerald-700">
                {data.max_elevation_m} m
              </p>
            </div>

            <div className="bg-slate-50 rounded-xl p-3">
              <p className="text-xs text-slate-500">
                Minimum
              </p>
              <p className="text-xl font-bold">
                {data.min_elevation_m} m
              </p>
            </div>

            <div className="bg-slate-50 rounded-xl p-3">
              <p className="text-xs text-slate-500">
                Average
              </p>
              <p className="text-xl font-bold">
                {data.average_elevation_m} m
              </p>
            </div>

          </div>

          <div className="mt-6" style={{ width: '100%', height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={data.points}
                margin={{
                  top: 10,
                  right: 15,
                  left: 0,
                  bottom: 20,
                }}
              >
                <defs>
                  <linearGradient
                    id="elevationGradient"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop
                      offset="5%"
                      stopColor="#059669"
                      stopOpacity={0.4}
                    />
                    <stop
                      offset="95%"
                      stopColor="#059669"
                      stopOpacity={0.02}
                    />
                  </linearGradient>
                </defs>

                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#e2e8f0"
                />

                <XAxis
                  dataKey="distance_km"
                  type="number"
                  domain={['dataMin', 'dataMax']}
                  tickFormatter={(value) => `${value} km`}
                  tick={{ fontSize: 11 }}
                />

                <YAxis
                  tickFormatter={(value) => `${value} m`}
                  tick={{ fontSize: 11 }}
                />

                <Tooltip
                  labelFormatter={(value) =>
                    `Distance: ${value} km`
                  }
                />

                <Area
                  type="linear"
                  dataKey="elevation_m"
                  name="Elevation (m)"
                  stroke="#059669"
                  strokeWidth={2}
                  fill="url(#elevationGradient)"
                />

              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="flex justify-between text-sm text-slate-500">
            <span>Pune — Departure</span>
            <span>Mumbai — Destination</span>
          </div>

          <div className="mt-4 bg-slate-50 rounded-xl p-4">
            <p className="text-sm text-slate-600">
              Uphill terrain generally increases EV energy
              consumption, while downhill terrain may allow
              partial energy recovery through regenerative
              braking.
            </p>
          </div>

          <p className="text-xs text-slate-400 mt-3">
            Source: Stored elevation data via PostgreSQL/PostGIS.
            Terrain estimates are not surveyed road gradients.
          </p>
        </>
      ) : null}
    </div>
  )
}
