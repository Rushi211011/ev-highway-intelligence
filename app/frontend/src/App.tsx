
import { useEffect, useState } from 'react'

import {
  Zap,
  BatteryCharging,
  Car,
  MapPin,
  Clock,
  Navigation,
  Route,
  LoaderCircle,
  CheckCircle2,
  ArrowRight,
} from 'lucide-react'

import LocationSearch from './components/LocationSearch'
import DynamicRouteMap from './components/DynamicRouteMap'
import BatteryChart from './components/BatteryChart'
import DynamicElevationChart from './components/DynamicElevationChart'
import EnergyBreakdown from './components/EnergyBreakdown'
import StationComparison from './components/StationComparison'
import {
  getHealth,
  getVehicles,
  planJourney,
} from './services/api'

import type {
  VehicleProfile,
  VehicleKey,
  JourneyLocation,
  JourneyPlanResponse,
} from './types'

function formatValue(
  value: number | null | undefined,
  unit = '',
  decimals = 1
) {
  return typeof value === 'number' &&
    Number.isFinite(value)
    ? `${value.toFixed(decimals)}${unit}`
    : 'Unknown'
}

function formatTime(
  minutes: number | null | undefined
) {
  if (
    typeof minutes !== 'number' ||
    !Number.isFinite(minutes) ||
    minutes < 0
  ) {
    return 'Unknown'
  }

  const rounded = Math.round(minutes)

  return `${Math.floor(rounded / 60)}h ${rounded % 60}m`
}

function App() {

  const [profiles, setProfiles] = useState<
    Record<string, VehicleProfile>
  >({})

  const [origin, setOrigin] =
    useState<JourneyLocation | null>(null)

  const [destination, setDestination] =
    useState<JourneyLocation | null>(null)

  const [vehicle, setVehicle] =
    useState<VehicleKey>('standard_ev')

  const [soc, setSoc] = useState(65)

  const [connected, setConnected] =
    useState(false)

  const [loading, setLoading] =
    useState(false)

    const refreshing = false

  const [error, setError] = useState('')

  const [settingsChanged, setSettingsChanged] =
    useState(false)

  const [journey, setJourney] =
    useState<JourneyPlanResponse | null>(null)

  useEffect(() => {

    getHealth()
      .then((data) => {
        setConnected(data.api === 'healthy')
      })
      .catch(() => setConnected(false))

    getVehicles()
      .then(setProfiles)
      .catch(() => {
        setError('Unable to load vehicle profiles.')
      })

  }, [])

  const profile = profiles[vehicle]

  const capacity =
    profile?.battery_capacity_kwh ?? 0

  const availableEnergy =
    capacity * soc / 100

  const reserve =
    profile?.minimum_soc_percent ?? 10

  const estimatedRange = profile
    ? Math.max(0, soc - reserve) / 100 *
      capacity / profile.base_consumption_kwh_per_km
    : 0

  const best = journey?.preferred_station

    async function handlePlanJourney() {

    if (loading || refreshing) return

    if (!origin || !destination) {
      setError('Select an origin and destination.')
      return
    }

    if (
      origin.latitude === destination.latitude &&
      origin.longitude === destination.longitude
    ) {
      setError('Origin and destination must be different.')
      return
    }

    if (!profile) {
      setError('Select a valid vehicle profile.')
      return
    }

    setLoading(true)
    setError('')
    setJourney(null)

    try {

      const response = await planJourney({
        origin,
        destination,
        vehicle_key: vehicle,
        current_soc: soc,
      })

      setJourney(response)
      setSettingsChanged(false)

    } catch (err) {

      setError(
        err instanceof Error
          ? `Journey planning failed: ${err.message}`
          : 'Unable to plan journey. Check the backend.'
      )

    } finally {

      setLoading(false)

    }
  }

  return (
    <div className="min-h-screen bg-slate-50">

      {/* Header */}

      <header className="bg-emerald-950 text-white">

        <div className="max-w-7xl mx-auto px-6 py-5 flex flex-wrap items-center justify-between gap-4">

          <div className="flex items-center gap-3">

            <div className="bg-emerald-800 p-3 rounded-xl">
              <Zap size={28} />
            </div>

            <div>
              <h1 className="text-xl font-bold">
                EV Highway Intelligence
              </h1>

              <p className="text-emerald-200 text-sm">
                Intelligent EV Journey Planning
              </p>
            </div>

          </div>

        </div>

      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">

        <div className="mb-8">

          <h2 className="text-3xl md:text-4xl font-bold text-slate-900 mt-2">
            Plan your electric journey
          </h2>

          <p className="text-slate-500 mt-2">
            Evaluate traffic, terrain, battery range,
            charging availability and route alternatives.
          </p>

        </div>

        {/* KPI cards */}

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">

          {[
            {
              label: 'Current Battery',
              value: `${soc}%`,
              Icon: BatteryCharging,
            },
            {
              label: 'Available Energy',
              value: `${availableEnergy.toFixed(2)} kWh`,
              Icon: Zap,
            },
            {
              label: 'Flat-road Range',
              value: `${estimatedRange.toFixed(1)} km`,
              Icon: Route,
            },
            {
              label: 'Ranked Stations',
              value: journey && !settingsChanged
                ? journey.ranked_stations.length
                : '—',
              Icon: MapPin,
            },
          ].map(({ label, value, Icon }) => (

            <div
              key={label}
              className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm"
            >

              <Icon className="text-emerald-600 mb-4" />

              <p className="text-sm text-slate-500">
                {label}
              </p>

              <p className="text-2xl font-bold text-slate-900 mt-1">
                {value}
              </p>

            </div>

          ))}

        </div>

        <div className="grid lg:grid-cols-3 gap-6">

          {/* Journey configuration */}

          <section className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm self-start">

            <h3 className="text-xl font-bold mb-6">
              Journey Configuration
            </h3>

            <fieldset
              disabled={loading || refreshing}
              className="space-y-6"
            >

              <LocationSearch
                label="Origin"
                placeholder="Search starting location"
                value={origin}
                disabled={loading || refreshing}
                onSelect={(location) => {
                  setOrigin(location)
                  setSettingsChanged(true)
                }}
              />

              <LocationSearch
                label="Destination"
                placeholder="Search destination"
                value={destination}
                disabled={loading || refreshing}
                onSelect={(location) => {
                  setDestination(location)
                  setSettingsChanged(true)
                }}
              />

              <div>

                <label className="flex items-center gap-2 font-medium mb-2">
                  <Car size={18} />
                  Vehicle Profile
                </label>

                <select
                  value={vehicle}
                  onChange={(event) => {
                    setVehicle(
                      event.target.value as VehicleKey
                    )
                    setSettingsChanged(true)
                  }}
                  className="w-full border border-slate-300 rounded-xl p-3 bg-white"
                >

                  {Object.entries(profiles).map(
                    ([key, item]) => (

                      <option key={key} value={key}>
                        {item.vehicle_name}
                        {' — '}
                        {item.battery_capacity_kwh} kWh
                      </option>

                    )
                  )}

                </select>

              </div>

              <div>

                <div className="flex justify-between mb-3">

                  <label className="font-medium">
                    Current Battery
                  </label>

                  <span className="font-bold text-emerald-700">
                    {soc}%
                  </span>

                </div>

                <input
                  type="range"
                  min="0"
                  max="100"
                  value={soc}
                  aria-label="Current battery percentage"
                  onChange={(event) => {
                    setSoc(Number(event.target.value))
                    setSettingsChanged(true)
                  }}
                  className="w-full accent-emerald-600"
                />

                <div className="h-3 bg-slate-100 rounded-full mt-3 overflow-hidden">

                  <div
                    className={`h-full rounded-full transition-all ${
                      soc < 20
                        ? 'bg-red-500'
                        : 'bg-emerald-500'
                    }`}
                    style={{ width: `${soc}%` }}
                  />

                </div>

                <p className="text-xs text-slate-500 mt-2">
                  Minimum modeled battery reserve: {reserve}%
                </p>

              </div>

              <button
                type="button"
                onClick={handlePlanJourney}
                disabled={
                  loading ||
                  !connected ||
                  !profile ||
                  !origin ||
                  !destination
                }
                className="w-full bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white rounded-xl py-4 px-3 font-semibold flex justify-center items-center gap-2"
              >

                {loading ? (
                  <>
                    <LoaderCircle
                      className="animate-spin"
                      size={20}
                    />
                    Planning Journey...
                  </>
                ) : (
                  <>
                    <Navigation size={18} />
                    Plan Intelligent Journey
                  </>
                )}

              </button>

            </fieldset>

          </section>

          {/* Journey results */}

          <section className="lg:col-span-2 space-y-6">

            {error && (
              <div
                role="alert"
                className="bg-red-50 text-red-700 rounded-xl p-4"
              >
                {error}
              </div>
            )}

            {loading && (

              <div className="bg-white rounded-2xl p-12 text-center border border-slate-200">

                <LoaderCircle
                  className="animate-spin mx-auto text-emerald-600 mb-4"
                  size={36}
                />

                <h3 className="font-bold text-lg">
                  Analyzing your journey
                </h3>

                <p className="text-slate-500 mt-2">
                  Retrieving route, traffic, elevation
                  and charging station observations.
                </p>

                <p className="text-sm text-slate-400 mt-3">
                  This may take a minute or longer.
                </p>

              </div>

            )}

            {!journey && !loading && !error && (

              <div className="bg-white border border-slate-200 rounded-2xl p-16 text-center">

                <Route
                  size={48}
                  className="mx-auto text-emerald-600 mb-5"
                />

                <h3 className="text-xl font-bold">
                  Your journey starts here
                </h3>

                <p className="text-slate-500 mt-3">
                  Select your starting location,
                  destination, vehicle and battery level.
                </p>

              </div>

            )}

            {journey && settingsChanged && (

              <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">

                <p className="font-semibold">
                  Journey settings changed
                </p>

                <p className="mt-1">
                  Displaying previous journey results.
                  Plan again to update the analysis.
                </p>

              </div>

            )}

            {journey && (

              <>

                {/* Route summary */}

                <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">

                  <h3 className="text-xl font-bold mb-2">
                    Journey Overview
                  </h3>

                  <p className="text-sm text-slate-500 mb-5">
                    {journey.request.origin.location_name}
                    {' → '}
                    {journey.request.destination.location_name}
                  </p>

                  <div className="grid grid-cols-2 md:grid-cols-3 gap-4">

                    {[
                      {
                        label: 'Route Distance',
                        value: formatValue(
                          journey.route.distance_km,
                          ' km'
                        ),
                      },
                      {
                        label: 'Baseline Driving Time',
                        value: formatTime(
                          journey.route.travel_time_minutes
                        ),
                      },
                      {
                        label: 'Traffic Delay',
                        value: formatValue(
                          journey.route.traffic_delay_minutes,
                          ' min'
                        ),
                      },
                      {
                        label: 'Stations Screened',
                        value: journey.stations.length,
                      },
                      {
                        label: 'Ranked Stations',
                        value: journey.ranked_stations.length,
                      },
                      {
                        label: 'Starting Battery',
                        value: formatValue(
                          journey.request.starting_soc_percent,
                          '%'
                        ),
                      },
                    ].map(({ label, value }) => (

                      <div
                        key={label}
                        className="bg-slate-50 rounded-xl p-4"
                      >

                        <p className="text-xs text-slate-500">
                          {label}
                        </p>

                        <p className="text-lg font-bold mt-1">
                          {value}
                        </p>

                      </div>

                    ))}

                  </div>

                </div>

                <DynamicRouteMap journey={journey} />
                {/* Preferred charging station */}

                {best && (

                  <div className="bg-emerald-950 text-white rounded-2xl p-6">

                    <div className="flex items-center gap-2 text-emerald-300 text-sm">

                      <CheckCircle2 size={18} />

                      PREFERRED PROVISIONAL CHARGER

                    </div>

                    <h3 className="text-3xl font-bold mt-3">
                      {best.station_name}
                    </h3>

                    <p className="text-emerald-200 mt-2">
                      {formatValue(
                        best.distance_to_station_km,
                        ' km'
                      )} from departure
                    </p>

                    <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-6">

                      {[
                        {
                          label: 'Estimated Journey',
                          value: formatTime(
                            best.snapshot_journey_time_minutes
                          ),
                          Icon: Clock,
                        },
                        {
                          label: 'Station Arrival',
                          value: formatValue(
                            best.estimated_arrival_soc_percent,
                            '%'
                          ),
                          Icon: BatteryCharging,
                        },
                        {
                          label: 'Destination Battery',
                          value: formatValue(
                            best.estimated_destination_soc_percent,
                            '%'
                          ),
                          Icon: MapPin,
                        },
                      ].map(({ label, value, Icon }) => (

                        <div
                          key={label}
                          className="bg-white/10 rounded-xl p-4"
                        >

                          <Icon size={20} className="mb-2" />

                          <p className="text-sm text-emerald-200">
                            {label}
                          </p>

                          <p className="text-xl font-bold">
                            {value}
                          </p>

                        </div>

                      ))}

                    </div>

                  </div>

                )}

                {!best && (

                  <div className="bg-white rounded-2xl p-6 border border-slate-200">

                    <h3 className="text-lg font-bold">
                      No preferred charger selected
                    </h3>

                    <p className="text-sm text-slate-500 mt-2">
                      Charging may not be required, or no
                      candidate satisfies the current
                      ranking requirements.
                    </p>

                    <p className="text-sm font-medium mt-3">
                      Journey status: {' '}
                      {journey.journey_status.replaceAll('_', ' ')}
                    </p>

                  </div>

                )}

                {/* Charging station rankings */}

                {journey.ranked_stations.length > 0 && (

                  <div className="space-y-4">

                    <h3 className="text-xl font-bold">
                      Charging Station Rankings
                    </h3>

                    {journey.ranked_stations.map((station) => (

                      <div
                        key={station.tomtom_station_id}
                        className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm"
                      >

                        <div className="flex justify-between items-start gap-3">

                          <div className="flex items-center gap-3">

                            <div className="bg-emerald-50 text-emerald-700 rounded-xl p-3 font-bold">
                              #{station.rank}
                            </div>

                            <div>

                              <h4 className="font-bold text-lg">
                                {station.station_name}
                              </h4>

                              <p className="text-sm text-slate-500">
                                {formatValue(
                                  station.distance_to_station_km,
                                  ' km'
                                )} from departure
                              </p>

                            </div>

                          </div>

                          <div className="text-right">

                            <p className="font-bold text-emerald-700">
                              {formatTime(
                                station.snapshot_journey_time_minutes
                              )}
                            </p>

                            <p className="text-xs text-slate-500">
                              Estimated journey
                            </p>

                          </div>

                        </div>

                        <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-5">

                          {[
                            {
                              label: 'Snapshot Queue',
                              value: formatValue(
                                station.estimated_wait_minutes,
                                ' min'
                              ),
                            },
                            {
                              label: 'Charging Duration',
                              value: formatValue(
                                station.charging_time_minutes,
                                ' min'
                              ),
                            },
                            {
                              label: 'Effective Waiting',
                              value: formatValue(
                                station.effective_waiting_time_minutes,
                                ' min'
                              ),
                            },
                          ].map(({ label, value }) => (

                            <div key={label}>

                              <p className="text-xs text-slate-500">
                                {label}
                              </p>

                              <p className="font-semibold">
                                {value}
                              </p>

                            </div>

                          ))}

                        </div>

                        <div className="mt-5 bg-slate-50 rounded-xl p-3 flex items-center justify-between gap-2 text-sm">

                          <div>

                            <p className="text-slate-500">
                              Station Arrival
                            </p>

                            <p className="font-bold">
                              {formatValue(
                                station.estimated_arrival_soc_percent,
                                '%'
                              )}
                            </p>

                          </div>

                          <ArrowRight
                            size={18}
                            className="text-slate-400"
                          />

                          <div>

                            <p className="text-slate-500">
                              Target Charge
                            </p>

                            <p className="font-bold">
                              {formatValue(
                                station.target_soc_percent,
                                '%'
                              )}
                            </p>

                          </div>

                          <ArrowRight
                            size={18}
                            className="text-slate-400"
                          />

                          <div>

                            <p className="text-slate-500">
                              Destination
                            </p>

                            <p className="font-bold text-emerald-700">
                              {formatValue(
                                station.estimated_destination_soc_percent,
                                '%'
                              )}
                            </p>

                          </div>

                        </div>

                      </div>

                    ))}

                  </div>

                )}

                <p className="text-sm text-slate-500">

                  Processing time: {' '}

                  {formatValue(
                    journey.metadata.processing_time_seconds,
                    ' seconds',
                    2
                  )}
                  {/* Dynamic Journey Analytics */}

<div className="space-y-6 mt-8">

  <div>
    <h2 className="text-2xl font-bold text-slate-900">
      Journey Analytics
    </h2>

    <p className="text-sm text-slate-500 mt-1">
      Detailed analysis of battery consumption,
      route elevation, energy requirements and
      charging station performance.
    </p>
  </div>

  {/* Battery Consumption Profile */}

  <BatteryChart
    energy={journey.energy}
  />

  {/* Route Elevation Profile */}

  <DynamicElevationChart
    points={journey.elevation.points}
    origin={journey.route.origin}
    destination={journey.route.destination}
  />

  {/* Energy Consumption Breakdown */}

  <EnergyBreakdown
    energy={journey.energy}
  />

  {/* Charging Station Comparison */}

  <StationComparison
    stations={journey.ranked_stations}
    minimumReserve={
      journey.energy.summary.minimum_reserve_percent
    }
  />

</div>
                </p>

              </>

            )}

          </section>

        </div>

        <footer className="text-center text-sm text-slate-400 py-10">
          EV Highway Intelligence · Dynamic Journey Planning
          · Research Prototype
        </footer>

      </main>

    </div>
  )
}

export default App
