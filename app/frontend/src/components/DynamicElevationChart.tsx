import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

import type { ElevationPoint } from '../types/journey'

interface DynamicElevationChartProps {
  points: ElevationPoint[]
  origin: string
  destination: string
}

export default function DynamicElevationChart({
  points,
  origin,
  destination,
}: DynamicElevationChartProps) {
  const validPoints = points.filter(
    (point) =>
      Number.isFinite(point.elevation_m) &&
      Number.isFinite(point.distance_along_route_km)
  )

  const elevations = validPoints.map(
    (point) => point.elevation_m
  )

  const maximum = elevations.length
    ? Math.max(...elevations)
    : null

  const minimum = elevations.length
    ? Math.min(...elevations)
    : null

  const average = elevations.length
    ? elevations.reduce((sum, value) => sum + value, 0) /
      elevations.length
    : null

  const metrics = [
    {
      label: 'Sampled Points',
      value: validPoints.length.toString(),
    },
    {
      label: 'Maximum Elevation',
      value: maximum != null
        ? `${maximum.toFixed(0)} m`
        : 'Unknown',
    },
    {
      label: 'Minimum Elevation',
      value: minimum != null
        ? `${minimum.toFixed(0)} m`
        : 'Unknown',
    },
    {
      label: 'Average Elevation',
      value: average != null
        ? `${average.toFixed(1)} m`
        : 'Unknown',
    },
  ]

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
      <h2 className="text-xl font-bold text-slate-900">
        Dynamic Elevation Profile
      </h2>

      <p className="text-sm text-slate-500 mt-1">
        {origin} → {destination}
      </p>

      <div className="grid grid-cols-2 gap-3 mt-5">
        {metrics.map((metric) => (
          <div
            key={metric.label}
            className="bg-slate-50 rounded-xl p-4"
          >
            <p className="text-xs text-slate-500">
              {metric.label}
            </p>

            <p className="text-xl font-bold text-slate-900 mt-1">
              {metric.value}
            </p>
          </div>
        ))}
      </div>

      {validPoints.length > 0 ? (
        <div
          className="mt-6"
          style={{ width: '100%', height: 320 }}
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={validPoints}
              margin={{
                top: 15,
                right: 20,
                left: 0,
                bottom: 15,
              }}
            >
              <defs>
                <linearGradient
                  id="dynamicElevationGradient"
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="5%"
                    stopColor="#0d9488"
                    stopOpacity={0.4}
                  />

                  <stop
                    offset="95%"
                    stopColor="#0d9488"
                    stopOpacity={0.02}
                  />
                </linearGradient>
              </defs>

              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#e2e8f0"
              />

              <XAxis
                dataKey="distance_along_route_km"
                type="number"
                domain={['dataMin', 'dataMax']}
                tickFormatter={(value) =>
                  `${Number(value).toFixed(0)} km`
                }
                tick={{ fontSize: 11 }}
              />

              <YAxis
                tickFormatter={(value) => `${value} m`}
                tick={{ fontSize: 11 }}
              />

              <Tooltip
                labelFormatter={(value) =>
                  `Distance: ${Number(value).toFixed(2)} km`
                }
              />

              <Area
                type="linear"
                dataKey="elevation_m"
                name="Elevation (m)"
                stroke="#0d9488"
                strokeWidth={2}
                fill="url(#dynamicElevationGradient)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="p-6 text-sm text-slate-500">
          Elevation data unavailable.
        </p>
      )}

      <div className="flex justify-between gap-4 text-xs text-slate-500 mt-2">
        <span>{origin}</span>
        <span className="text-right">{destination}</span>
      </div>

      <div className="mt-4 bg-slate-50 rounded-xl p-4">
        <p className="text-sm text-slate-600">
          Uphill terrain increases estimated energy
          consumption, while downhill terrain may allow
          partial energy recovery through regenerative
          braking.
        </p>
      </div>

     <p className="text-xs text-slate-400 mt-3">
  Open-Meteo / Copernicus DEM
</p>
    </div>
  )
}