import { useEffect, useState } from 'react'

import {
  RefreshCw,
  Clock,
  AlertTriangle,
  CheckCircle2,
  ArrowRight,
  LoaderCircle,
} from 'lucide-react'

import axios from 'axios'

import { refreshJourney } from '../services/api'

import type {
  JourneyPlanResponse,
} from '../types'


interface JourneyRefreshProps {

  journey: JourneyPlanResponse

  onRefresh: (journey: JourneyPlanResponse) => void

  disabled?: boolean

  onBusyChange: (busy: boolean) => void
}


export default function JourneyRefresh({

  journey,
  onRefresh,
  disabled = false,
  onBusyChange,

}: JourneyRefreshProps) {

  const [refreshing, setRefreshing] =
    useState(false)

  const [error, setError] =
    useState('')

  const [cooldownUntil, setCooldownUntil] =
    useState(0)

  const [now, setNow] =
    useState(() => Date.now())

  const [invalidJourney, setInvalidJourney] =
    useState(false)


  useEffect(() => {

    const timer = window.setInterval(() => {

      setNow(Date.now())

    }, 1000)

    return () => window.clearInterval(timer)

  }, [])


  const cooldown = Math.max(
    0,
    Math.ceil((cooldownUntil - now) / 1000)
  )

  const expiry = journey.journey_expires_at
    ? Date.parse(journey.journey_expires_at)
    : NaN

  const expired =
    invalidJourney ||
    !Number.isFinite(expiry) ||
    expiry <= now

  const refresh = journey.refresh

  const canRefresh =
    Boolean(journey.journey_id) &&
    !expired &&
    !refreshing &&
    !disabled &&
    cooldown === 0


  async function handleRefresh() {

    if (!canRefresh || !journey.journey_id) {
      return
    }

    setRefreshing(true)
    onBusyChange(true)
    setError('')

    const attemptTime = Date.now()

    setNow(attemptTime)

    setCooldownUntil(
      attemptTime + 60000
    )

    try {

      const updated = await refreshJourney(
        journey.journey_id
      )

      onRefresh(updated)

    } catch (err) {

      if (axios.isAxiosError(err)) {

        const status = err.response?.status

        const detail = err.response?.data?.detail

        if (status === 404) {

          setInvalidJourney(true)

          setError(
            'Journey expired. Generate a new journey plan.'
          )

        } else if (status === 429) {

          const retryAfter = Number(
            err.response?.headers['retry-after']
          )

          const seconds =
            Number.isFinite(retryAfter) &&
            retryAfter > 0
              ? retryAfter
              : 60

          setCooldownUntil(
            Date.now() + seconds * 1000
          )

          setError(
            `Please wait ${seconds} seconds before refreshing.`
          )

        } else {

          setError(
            typeof detail === 'string'
              ? detail
              : 'Unable to refresh charger availability.'
          )

        }

      } else {

        setError(
          'Unexpected refresh error. Please try again.'
        )

      }

    } finally {

      setRefreshing(false)

      onBusyChange(false)

    }
  }


  return (

    <section className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">

      <div className="flex flex-wrap items-center justify-between gap-4">

        <div>

          <div className="flex items-center gap-2">

            <RefreshCw
              size={22}
              className="text-emerald-700"
            />

            <h2 className="text-lg font-bold text-slate-900">
              Dynamic Charging Updates
            </h2>

          </div>

          <p className="text-sm text-slate-500 mt-2">
            Refresh charger availability and update
            station recommendations.
          </p>

        </div>

        <button

          onClick={handleRefresh}

          disabled={!canRefresh}

          className="flex items-center gap-2 bg-emerald-700 hover:bg-emerald-800 text-white font-semibold px-5 py-3 rounded-xl disabled:opacity-50 disabled:cursor-not-allowed transition"

        >

          {refreshing ? (

            <LoaderCircle
              size={18}
              className="animate-spin"
            />

          ) : (

            <RefreshCw size={18} />

          )}

          {refreshing

            ? 'Refreshing...'

            : cooldown > 0

              ? `Refresh in ${cooldown}s`

              : 'Refresh Charger Availability'

          }

        </button>

      </div>


      <div className="mt-5 grid grid-cols-1 md:grid-cols-3 gap-3">

        <div className="bg-slate-50 rounded-xl p-4">

          <p className="text-xs text-slate-500">
            Refresh status
          </p>

          <p className="font-semibold text-slate-800 mt-1">

            {!journey.journey_id

              ? 'Unavailable'

              : expired

                ? 'Journey expired'

                : refreshing

                  ? 'Updating'

                  : 'Ready'

            }

          </p>

        </div>


        <div className="bg-slate-50 rounded-xl p-4">

          <p className="text-xs text-slate-500">
            Last refreshed
          </p>

          <p className="font-semibold text-slate-800 mt-1">

            {refresh

              ? new Date(
                  refresh.refreshed_at
                ).toLocaleTimeString()

              : 'Not refreshed yet'

            }

          </p>

        </div>


        <div className="bg-slate-50 rounded-xl p-4">

          <p className="text-xs text-slate-500">
            Stations refreshed
          </p>

          <p className="font-semibold text-slate-800 mt-1">

            {refresh?.stations_refreshed ?? '—'}

          </p>

        </div>

      </div>


      {!journey.journey_id && (

        <div className="mt-4 bg-slate-100 rounded-xl p-4 text-sm text-slate-600">

          Live refresh is not enabled for this journey.
          Existing journey recommendations remain available.

        </div>

      )}


      {journey.journey_id && expired && (

        <div className="mt-4 bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">

          This journey has expired.
          Generate a new journey plan to continue.

        </div>

      )}


      {error && (

        <div className="mt-4 flex items-start gap-3 bg-red-50 border border-red-200 rounded-xl p-4">

          <AlertTriangle
            size={20}
            className="text-red-600 shrink-0"
          />

          <p className="text-sm text-red-700">
            {error}
          </p>

        </div>

      )}


      {refresh && (

        <div className={`mt-5 rounded-xl border p-5 ${

          refresh.rate_limited ||
          !refresh.current_station_id

            ? 'bg-amber-50 border-amber-200'

            : 'bg-emerald-50 border-emerald-200'

        }`}>

          <div className="flex items-center gap-2">

            {refresh.rate_limited ||
             !refresh.current_station_id ? (

              <AlertTriangle
                size={21}
                className="text-amber-700"
              />

            ) : (

              <CheckCircle2
                size={21}
                className="text-emerald-700"
              />

            )}

            <h3 className="font-bold text-slate-900">

              {refresh.recommendation_changed

                ? 'Charging Recommendation Updated'

                : 'Availability Refresh Completed'

              }

            </h3>

          </div>

          <p className="text-sm text-slate-700 mt-2">
            {refresh.message}
          </p>


          {refresh.recommendation_changed && (

            <div className="flex flex-wrap items-center gap-4 mt-4">

              <div>

                <p className="text-xs text-slate-500">
                  Previous station
                </p>

                <p className="font-semibold text-slate-800">

                  {refresh.previous_station_name ??
                    'None'}

                </p>

              </div>

              <ArrowRight
                size={22}
                className="text-slate-500"
              />

              <div>

                <p className="text-xs text-slate-500">
                  Updated station
                </p>

                <p className="font-semibold text-emerald-800">

                  {refresh.current_station_name ??
                    'No eligible station'}

                </p>

              </div>

            </div>

          )}


          {refresh.rate_limited && (

            <p className="text-sm text-amber-800 mt-3">

              Provider request limit reached.
              Some availability observations may be missing.

            </p>

          )}

        </div>

      )}


      <div className="flex items-start gap-2 mt-5">

        <Clock
          size={16}
          className="text-slate-400 shrink-0"
        />

        <p className="text-xs text-slate-500">

          Refresh updates charger availability only.
          Route, traffic, elevation and battery estimates
          remain based on the original journey.
          Future queue duration is not guaranteed.

        </p>

      </div>

    </section>

  )
}