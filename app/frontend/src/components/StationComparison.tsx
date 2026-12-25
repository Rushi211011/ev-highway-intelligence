import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'

interface ComparisonStation {
  station_name: string
  rank?: number | null
  estimated_arrival_soc_percent?: number | null
  target_soc_percent?: number | null
  estimated_destination_soc_percent?: number | null
  estimated_wait_minutes?: number | null
  charging_time_minutes?: number | null
  snapshot_journey_time_minutes?: number | null
}

interface StationComparisonProps {
  stations: ComparisonStation[]
  minimumReserve?: number
}

export default function StationComparison({
  stations,
  minimumReserve = 10,
}: StationComparisonProps) {

  const chartData = stations.map((station, index) => ({
    name: `#${station.rank ?? index + 1} ${station.station_name}`,

    arrivalBattery:
      station.estimated_arrival_soc_percent ?? null,

    targetBattery:
      station.target_soc_percent ?? null,

    destinationBattery:
      station.estimated_destination_soc_percent ?? null,

    queueTime:
      station.estimated_wait_minutes ?? null,

    chargingTime:
      station.charging_time_minutes ?? null,

    journeyTime:
      station.snapshot_journey_time_minutes ?? null,
  }))

  const knownJourneyTimes = chartData
    .map((station) => station.journeyTime)
    .filter(
      (value): value is number =>
        typeof value === 'number' &&
        Number.isFinite(value)
    )

  const fastestTime = knownJourneyTimes.length
    ? Math.min(...knownJourneyTimes)
    : null

  if (chartData.length === 0) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 p-5">
        <h2 className="text-xl font-bold text-slate-900">
          Charging Station Comparison
        </h2>

        <p className="text-sm text-slate-500 mt-3">
          No ranked charging stations are available
          for comparison.
        </p>
      </div>
    )
  }

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">

      <h2 className="text-xl font-bold text-slate-900">
        Charging Station Comparison
      </h2>

      <p className="text-sm text-slate-500 mt-1">
        Compare battery safety, charging duration
        and estimated journey time across ranked stations
      </p>

      <div className="grid grid-cols-2 gap-3 mt-5">

        <div className="bg-slate-50 rounded-xl p-4">
          <p className="text-xs text-slate-500">
            Stations Compared
          </p>

          <p className="text-2xl font-bold text-slate-900 mt-1">
            {chartData.length}
          </p>
        </div>

        <div className="bg-slate-50 rounded-xl p-4">
          <p className="text-xs text-slate-500">
            Shortest Snapshot Journey
          </p>

          <p className="text-2xl font-bold text-emerald-600 mt-1">
            {fastestTime != null
              ? `${Math.round(fastestTime)} min`
              : 'Unknown'}
          </p>
        </div>

      </div>

      {/* Battery comparison */}

      <div className="mt-7">

        <h3 className="font-semibold text-slate-800">
          Battery Level Comparison
        </h3>

        <p className="text-xs text-slate-500 mt-1">
          Estimated battery levels at key journey stages
        </p>

        <div
          className="mt-4"
          style={{ width: '100%', height: 300 }}
        >
          <ResponsiveContainer width="100%" height="100%">

            <BarChart data={chartData}>

              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#e2e8f0"
                vertical={false}
              />

              <XAxis
                dataKey="name"
                tick={{ fontSize: 11 }}
              />

              <YAxis
                domain={[0, 100]}
                tickFormatter={(value) => `${value}%`}
                tick={{ fontSize: 11 }}
              />

              <Tooltip />

              <Legend />

              <ReferenceLine
                y={minimumReserve}
                stroke="#dc2626"
                strokeDasharray="5 4"
                label={{
                  value: 'Minimum reserve',
                  position: 'insideTopRight',
                  fill: '#dc2626',
                  fontSize: 10,
                }}
              />

              <Bar
                dataKey="arrivalBattery"
                name="Station arrival (%)"
                fill="#2563eb"
                radius={[4, 4, 0, 0]}
              />

              <Bar
                dataKey="targetBattery"
                name="Target charge (%)"
                fill="#059669"
                radius={[4, 4, 0, 0]}
              />

              <Bar
                dataKey="destinationBattery"
                name="Destination battery (%)"
                fill="#f59e0b"
                radius={[4, 4, 0, 0]}
              />

            </BarChart>

          </ResponsiveContainer>
        </div>

      </div>

      {/* Charging time comparison */}

      <div className="mt-7 border-t border-slate-200 pt-5">

        <h3 className="font-semibold text-slate-800">
          Charging Stop Comparison
        </h3>

        <p className="text-xs text-slate-500 mt-1">
          Snapshot queue estimates and modeled charging durations
        </p>

        <div
          className="mt-4"
          style={{ width: '100%', height: 280 }}
        >
          <ResponsiveContainer width="100%" height="100%">

            <BarChart data={chartData}>

              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#e2e8f0"
                vertical={false}
              />

              <XAxis
                dataKey="name"
                tick={{ fontSize: 11 }}
              />

              <YAxis
                tickFormatter={(value) => `${value} min`}
                tick={{ fontSize: 11 }}
              />

              <Tooltip />

              <Legend />

              <Bar
                dataKey="queueTime"
                name="Snapshot queue (min)"
                fill="#f59e0b"
                radius={[4, 4, 0, 0]}
              />

              <Bar
                dataKey="chargingTime"
                name="Charging duration (min)"
                fill="#059669"
                radius={[4, 4, 0, 0]}
              />

            </BarChart>

          </ResponsiveContainer>
        </div>

      </div>

      {/* Total journey comparison */}

      <div className="mt-7 border-t border-slate-200 pt-5">

        <h3 className="font-semibold text-slate-800">
          Estimated Journey Duration
        </h3>

        <p className="text-xs text-slate-500 mt-1">
          Driving time, snapshot queue and charging duration
        </p>

        <div
          className="mt-4"
          style={{ width: '100%', height: 260 }}
        >
          <ResponsiveContainer width="100%" height="100%">

            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ left: 20, right: 20 }}
            >

              <CartesianGrid
                strokeDasharray="3 3"
                stroke="#e2e8f0"
                horizontal={false}
              />

              <XAxis
                type="number"
                tickFormatter={(value) => `${value} min`}
                tick={{ fontSize: 10 }}
              />

              <YAxis
                type="category"
                dataKey="name"
                width={110}
                tick={{ fontSize: 11 }}
              />

              <Tooltip />

              <Bar
                dataKey="journeyTime"
                name="Estimated journey (min)"
                fill="#0f766e"
                radius={[0, 5, 5, 0]}
                barSize={28}
              />

            </BarChart>

          </ResponsiveContainer>
        </div>

      </div>


    </div>
  )
}