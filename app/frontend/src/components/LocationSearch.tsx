import { useRef, useState } from 'react'

import {
  Search,
  MapPin,
  LoaderCircle,
  CheckCircle2,
  X,
} from 'lucide-react'

import { searchLocations } from '../services/api'

import type { JourneyLocation } from '../types'

interface LocationSearchProps {
  label: string
  placeholder: string
  value: JourneyLocation | null
  onSelect: (location: JourneyLocation | null) => void
  disabled?: boolean
}

export default function LocationSearch({
  label,
  placeholder,
  value,
  onSelect,
  disabled = false,
}: LocationSearchProps) {

  const [query, setQuery] = useState('')
  const [locations, setLocations] =
    useState<JourneyLocation[]>([])

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const requestId = useRef(0)

  async function handleSearch() {

    const searchQuery = query.trim()

    if (disabled || loading) return

    if (searchQuery.length < 2) {
      setError('Enter at least two characters.')
      return
    }

    const id = ++requestId.current

    setLoading(true)
    setError('')
    setLocations([])

    try {

      const results = await searchLocations(
        searchQuery,
        5
      )

      if (id !== requestId.current) return

      setLocations(results)

      if (!results.length) {
        setError('No matching locations found.')
      }

    } catch {

      if (id !== requestId.current) return

      setError(
        'Unable to search locations. Please try again.'
      )

    } finally {

      if (id === requestId.current) {
        setLoading(false)
      }
    }
  }

  function handleSelect(location: JourneyLocation) {

    requestId.current += 1

    onSelect(location)

    setQuery(location.location_name)
    setLocations([])
    setError('')
    setLoading(false)
  }

  function handleClear() {

    requestId.current += 1

    onSelect(null)

    setQuery('')
    setLocations([])
    setError('')
    setLoading(false)
  }

  return (
    <div className="space-y-2">

      <label className="block text-sm font-medium text-slate-700">
        {label}
      </label>

      <div className="flex items-center gap-2">

        <div className="relative flex-1">

          <MapPin
            size={18}
            className="absolute left-3 top-3.5 text-emerald-600"
          />

          <input
            type="text"
            value={value?.location_name ?? query}
            placeholder={placeholder}
            disabled={disabled}
            maxLength={200}
            onChange={(event) => {

              requestId.current += 1

              setQuery(event.target.value)
              onSelect(null)
              setLocations([])
              setError('')
              setLoading(false)
            }}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
                void handleSearch()
              }
            }}
            className="w-full border border-slate-300 rounded-xl py-3 pl-10 pr-10 text-sm bg-white disabled:bg-slate-100"
          />

          {(query || value) && (
            <button
              type="button"
              disabled={disabled}
              onClick={handleClear}
              aria-label={`Clear ${label}`}
              className="absolute right-3 top-3.5 text-slate-400 hover:text-slate-700"
            >
              <X size={17} />
            </button>
          )}

        </div>

        <button
          type="button"
          disabled={disabled || loading || !!value}
          onClick={handleSearch}
          aria-label={`Search ${label}`}
          className="bg-emerald-700 hover:bg-emerald-800 text-white rounded-xl p-3 disabled:opacity-50"
        >
          {loading ? (
            <LoaderCircle
              size={20}
              className="animate-spin"
            />
          ) : (
            <Search size={20} />
          )}
        </button>

      </div>

      {value && (
        <div className="flex items-center gap-2 text-xs text-emerald-700">
          <CheckCircle2 size={14} />
          Location selected
        </div>
      )}

      {error && (
        <p role="alert" className="text-xs text-red-600">
          {error}
        </p>
      )}

      {locations.length > 0 && (
        <div className="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-sm">

          {locations.map((location, index) => (

            <button
              type="button"
              key={`${location.latitude}-${location.longitude}-${index}`}
              disabled={disabled}
              onClick={() => handleSelect(location)}
              className="w-full text-left flex items-start gap-3 p-3 border-b border-slate-100 last:border-b-0 hover:bg-emerald-50"
            >

              <MapPin
                size={17}
                className="text-emerald-600 shrink-0 mt-1"
              />

              <div>
                <p className="text-sm font-medium text-slate-800">
                  {location.location_name}
                </p>

                <p className="text-xs text-slate-400 mt-1">
                  {location.latitude.toFixed(4)},
                  {' '}
                  {location.longitude.toFixed(4)}
                </p>
              </div>

            </button>

          ))}

        </div>
      )}

    </div>
  )
}