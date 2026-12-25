import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine,
} from 'recharts'

import type { DynamicEnergy } from '../types/journey'

interface EnergyBreakdownProps {
  energy: DynamicEnergy
}

export default function EnergyBreakdown({
  energy,
}: EnergyBreakdownProps) {
  const summary = energy.summary

  const chartData = [
    {
      name: 'Base Driving',
      energy: summary.base_energy_kwh,
      color: '#2563eb',
    },
    {
      name: 'Uphill',
      energy: summary.uphill_energy_kwh,
      color: '#f59e0b',
    },
    {
      name: 'Regeneration',
      energy: -Math.abs(
        summary.regenerative_energy_kwh
      ),
      color: '#059669',
    },
    {
      name: 'Traffic',
      energy: summary.traffic_energy_kwh,
      color: '#ef4444',
    },
    {
      name: 'Net Energy',
      energy: summary.total_energy_kwh,
      color: '#0f766e',
    },
  ]

  const grossEnergy =
    summary.base_energy_kwh +
    summary.uphill_energy_kwh +
    summary.traffic_energy_kwh

  const recoveryPercent =
    grossEnergy > 0
      ? (
          summary.regenerative_energy_kwh /
          grossEnergy
        ) * 100
      : 0

  const consumptionPer100Km =
    summary.route_distance_km > 0
      ? (
          summary.total_energy_kwh /
          summary.route_distance_km
        ) * 100
      : 0

  const metrics = [
    {
      label: 'Total Energy Required',
      value: `${summary.total_energy_kwh.toFixed(2)} kWh`,
      color: 'text-slate-900',
    },
    {
      label: 'Energy Recovered',
      value: `${summary.regenerative_energy_kwh.toFixed(2)} kWh`,
      color: 'text-emerald-600',
    },
    {
      label: 'Energy Recovery',
      value: `${recoveryPercent.toFixed(1)}%`,
      color: 'text-emerald-600',
    },
    {
      label: 'Average Consumption',
      value: `${consumptionPer100Km.toFixed(2)} kWh/100 km`,
      color: 'text-slate-900',
    },
  ]

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
      <h2 className="text-xl font-bold text-slate-900">
        Energy Consumption Breakdown
      </h2>

      <p className="text-sm text-slate-500 mt-1">
        Estimated impact of driving, terrain and
        traffic on battery energy consumption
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

            <p
              className={`text-lg font-bold mt-1 ${metric.color}`}
            >
              {metric.value}
            </p>
          </div>
        ))}
      </div>

      <div
        className="mt-6"
        style={{ width: '100%', height: 320 }}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={chartData}
            margin={{
              top: 15,
              right: 15,
              left: 0,
              bottom: 20,
            }}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="#e2e8f0"
              vertical={false}
            />

            <XAxis
              dataKey="name"
              tick={{ fontSize: 10 }}
              interval={0}
            />

            <YAxis
              tickFormatter={(value) =>
                `${value} kWh`
              }
              tick={{ fontSize: 11 }}
            />

            <Tooltip />

            <ReferenceLine
              y={0}
              stroke="#94a3b8"
            />

            <Bar
              dataKey="energy"
              name="Energy (kWh)"
              radius={[5, 5, 0, 0]}
            >
              {chartData.map((item) => (
                <Cell
                  key={item.name}
                  fill={item.color}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="border border-slate-200 rounded-xl overflow-hidden mt-4">
        {chartData.map((item) => (
          <div
            key={item.name}
            className="flex items-center justify-between gap-3 p-3 border-b border-slate-100 last:border-b-0"
          >
            <div className="flex items-center gap-2">
              <span
                className="w-3 h-3 rounded-full"
                style={{
                  backgroundColor: item.color,
                }}
              />

              <span className="text-sm text-slate-600">
                {item.name}
              </span>
            </div>

            <span className="text-sm font-semibold text-slate-900">
              {item.energy.toFixed(2)} kWh
            </span>
          </div>
        ))}
      </div>

      <div className="bg-slate-50 rounded-xl p-4 mt-4">
        <p className="text-sm font-semibold text-slate-700">
          Additional Charging Requirement
        </p>

        <p className="text-2xl font-bold text-slate-900 mt-1">
          {summary.additional_energy_required_kwh.toFixed(2)}
          {' '}kWh
        </p>

        <p className="text-xs text-slate-500 mt-2">
          Estimated additional battery energy required
          to complete the baseline journey while
          maintaining the minimum reserve.
        </p>
      </div>

      <p className="text-xs text-slate-400 mt-4">
        Physics-based energy model · Provisional
        estimates · Regenerative recovery is displayed
        as negative consumption.
      </p>
    </div>
  )
}