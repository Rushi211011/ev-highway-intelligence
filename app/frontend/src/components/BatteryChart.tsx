import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'

import type { DynamicEnergy } from '../types/journey'

interface BatteryChartProps {
  energy: DynamicEnergy
}

export default function BatteryChart({
  energy,
}: BatteryChartProps) {
  const summary = energy.summary
  const points = energy.battery_profile

  const metrics = [
    {
      label: 'Starting Battery',
      value: `${summary.starting_soc_percent.toFixed(1)}%`,
    },
    {
      label: 'Minimum Reserve',
      value: `${summary.minimum_reserve_percent}%`,
    },
    {
      label: 'Estimated Energy',
      value: `${summary.total_energy_kwh.toFixed(2)} kWh`,
    },
    {
      label: 'Arrival Without Charging',
      value: `${summary.arrival_soc_percent.toFixed(1)}%`,
    },
  ]

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
      <h2 className="text-xl font-bold text-slate-900">
        Battery Consumption Profile
      </h2>

      <p className="text-sm text-slate-500 mt-1">
        Estimated battery consumption along the baseline
        route without intermediate charging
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

      {points.length > 0 ? (
        <div
          className="mt-6"
          style={{ width: '100%', height: 320 }}
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={points}
              margin={{
                top: 20,
                right: 20,
                left: 0,
                bottom: 15,
              }}
            >
              <defs>
                <linearGradient
                  id="dynamicBatteryGradient"
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="5%"
                    stopColor="#059669"
                    stopOpacity={0.35}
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
                tickFormatter={(value) =>
                  `${Number(value).toFixed(0)} km`
                }
                tick={{ fontSize: 11 }}
              />

              <YAxis
                domain={[0, 100]}
                tickFormatter={(value) => `${value}%`}
                tick={{ fontSize: 11 }}
              />

              <Tooltip
                labelFormatter={(value) =>
                  `Distance: ${Number(value).toFixed(2)} km`
                }
              />

              <ReferenceLine
                y={summary.minimum_reserve_percent}
                stroke="#dc2626"
                strokeDasharray="6 4"
                label={{
                  value: 'Minimum reserve',
                  position: 'insideTopRight',
                  fill: '#dc2626',
                  fontSize: 11,
                }}
              />

              {summary.reserve_breach_distance_km != null && (
                <ReferenceLine
                  x={summary.reserve_breach_distance_km}
                  stroke="#f59e0b"
                  strokeDasharray="5 4"
                />
              )}

              <Area
                type="linear"
                dataKey="battery_soc_percent"
                name="Estimated battery (%)"
                stroke="#059669"
                strokeWidth={3}
                fill="url(#dynamicBatteryGradient)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="p-6 text-sm text-slate-500">
          Battery profile unavailable.
        </p>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
        <div className="bg-amber-50 rounded-xl p-4">
          <p className="text-xs text-amber-700">
            Battery Reserve Breach
          </p>

          <p className="text-lg font-bold text-amber-800">
            {summary.reserve_breach_distance_km != null
              ? `${summary.reserve_breach_distance_km.toFixed(2)} km`
              : 'Not reached'}
          </p>
        </div>

        <div className="bg-red-50 rounded-xl p-4">
          <p className="text-xs text-red-700">
            Estimated Battery Depletion
          </p>

          <p className="text-lg font-bold text-red-800">
            {summary.battery_depletion_distance_km != null
              ? `${summary.battery_depletion_distance_km.toFixed(2)} km`
              : 'Not reached'}
          </p>
        </div>
      </div>

      <div className="mt-4 bg-slate-50 rounded-xl p-4">
        <p className="text-sm text-slate-600">
          {summary.charging_required
            ? 'The model indicates that intermediate charging is required to complete this journey while maintaining the minimum battery reserve.'
            : 'The model indicates that this journey can be completed without intermediate charging.'}
        </p>
      </div>
    </div>
  )
}