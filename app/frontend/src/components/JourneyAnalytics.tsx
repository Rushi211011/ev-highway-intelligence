import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'

import type { Recommendation } from '../types'

interface JourneyAnalyticsProps {
  recommendations: Recommendation[]
  startingSoc: number
  targetSoc: number
}

export default function JourneyAnalytics({
  recommendations,
  startingSoc,
  targetSoc,
}: JourneyAnalyticsProps) {
  if (!recommendations.length) {
    return null
  }

  const best = recommendations[0]

  const batteryData = [
    {
      stage: 'Departure',
      battery: startingSoc,
    },
    {
      stage: 'Station Arrival',
      battery: best.arrival_soc_percent,
    },
    {
      stage: 'After Charging',
      battery: targetSoc,
    },
    {
      stage: 'Destination',
      battery: best.destination_soc_percent,
    },
  ]

  const timeData = recommendations.map(
    (station, index) => ({
      station: `#${index + 1} ${station.station_name}`,
      queue: station.queue_wait_minutes,
      charging: station.charging_time_minutes,
      detour: station.detour_time_minutes,
    })
  )

  return (
    <div className="space-y-6">

      {/* Battery Level Analysis */}

      <section className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">

        <h2 className="text-xl font-bold text-slate-900">
          Battery Level Analysis
        </h2>

        <p className="text-sm text-slate-500 mt-1">
          Estimated battery levels for the top-ranked charging route
        </p>

        <div className="h-72 mt-6">

          <ResponsiveContainer width="100%" height="100%">

            <BarChart data={batteryData}>

              <CartesianGrid
                strokeDasharray="3 3"
                vertical={false}
              />

              <XAxis
                dataKey="stage"
                tick={{ fontSize: 11 }}
              />

              <YAxis
                domain={[0, 100]}
                unit="%"
              />

              <Tooltip />

              <Bar
                dataKey="battery"
                name="Battery Level (%)"
                fill="#059669"
                radius={[6, 6, 0, 0]}
              />

            </BarChart>

          </ResponsiveContainer>

        </div>

        <p className="text-xs text-slate-400 mt-4">
          Model-based battery estimates, not actual vehicle telemetry.
        </p>

      </section>

      {/* Journey Time Comparison */}

      <section className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">

        <h2 className="text-xl font-bold text-slate-900">
          Journey Time Comparison
        </h2>

        <p className="text-sm text-slate-500 mt-1">
          Compare estimated additional time across charging alternatives
        </p>

        <div
          style={{
            height: Math.max(280, timeData.length * 65),
          }}
          className="mt-6"
        >

          <ResponsiveContainer width="100%" height="100%">

            <BarChart
              data={timeData}
              layout="vertical"
              margin={{ right: 20 }}
            >

              <CartesianGrid strokeDasharray="3 3" />

              <XAxis
                type="number"
                unit=" min"
              />

              <YAxis
                type="category"
                dataKey="station"
                width={120}
                tick={{ fontSize: 11 }}
              />

              <Tooltip />

              <Legend />

              <Bar
                dataKey="queue"
                name="Queue Waiting"
                stackId="time"
                fill="#F59E0B"
              />

              <Bar
                dataKey="charging"
                name="Charging Time"
                stackId="time"
                fill="#059669"
              />

              <Bar
                dataKey="detour"
                name="Detour Time"
                stackId="time"
                fill="#3B82F6"
              />

            </BarChart>

          </ResponsiveContainer>

        </div>

        <p className="text-xs text-slate-400 mt-4">
          Estimates depend on stored availability,
          assumed charger power and model assumptions.
          Missing queue estimates are not confirmed zero waits.
        </p>

      </section>

    </div>
  )
}