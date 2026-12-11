import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, Loader2, MapPin } from 'lucide-react'
import { searchLocations } from '../../services/api'

export default function LocationAutocomplete({
  id,
  label,
  placeholder,
  value,
  selectedLocation,
  onInputChange,
  onSelectLocation,
  disabled,
  icon: Icon = MapPin,
  iconClassName = 'text-slate-500',
}) {
  const [suggestions, setSuggestions] = useState([])
  const [isOpen, setIsOpen] = useState(false)
  const [isSearching, setIsSearching] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [activeIndex, setActiveIndex] = useState(-1)

  const containerRef = useRef(null)
  const requestIdRef = useRef(0)

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target)
      ) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    const trimmed = value.trim()
    if (selectedLocation || trimmed.length < 2) {
      return
    }

    const currentRequestId = ++requestIdRef.current
    const timer = setTimeout(async () => {
      setIsSearching(true)
      setSearchError('')
      setIsOpen(true)

      try {
        const data = await searchLocations(trimmed)
        if (requestIdRef.current !== currentRequestId) return
        setSuggestions(data.suggestions || [])
        setActiveIndex(-1)
      } catch (err) {
        if (requestIdRef.current !== currentRequestId) return
        setSuggestions([])
        setSearchError(
          err.response?.data?.message ||
            'Unable to load location suggestions.'
        )
      } finally {
        if (requestIdRef.current === currentRequestId) {
          setIsSearching(false)
        }
      }
    }, 300)

    return () => clearTimeout(timer)
  }, [value, selectedLocation])

  const handleSelect = (suggestion) => {
    onSelectLocation(suggestion)
    onInputChange(suggestion.place_name)
    setSuggestions([])
    setIsOpen(false)
    setActiveIndex(-1)
  }

  const handleChange = (event) => {
    const nextValue = event.target.value
    if (selectedLocation) {
      onSelectLocation(null)
    }
    onInputChange(nextValue)
    if (nextValue.trim().length < 2) {
      requestIdRef.current += 1
      setSuggestions([])
      setIsSearching(false)
      setSearchError('')
      setActiveIndex(-1)
      setIsOpen(false)
    } else {
      setIsOpen(true)
    }
  }

  const handleKeyDown = (event) => {
    if (!isOpen) return

    if (event.key === 'Escape') {
      setIsOpen(false)
      setActiveIndex(-1)
      return
    }

    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActiveIndex((prev) =>
        suggestions.length === 0 ? -1 : Math.min(prev + 1, suggestions.length - 1)
      )
      return
    }

    if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActiveIndex((prev) => Math.max(prev - 1, 0))
      return
    }

    if (event.key === 'Enter' && activeIndex >= 0 && suggestions[activeIndex]) {
      event.preventDefault()
      handleSelect(suggestions[activeIndex])
    }
  }

  const showSelectionHint =
    !selectedLocation && value.trim().length > 0 && !isOpen

  return (
    <div ref={containerRef} className="relative">
      <label
        htmlFor={id}
        className="mb-1 block text-xs font-medium text-slate-700"
      >
        {label}
      </label>

      <div className="relative">
        <Icon
          className={`pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 ${iconClassName}`}
        />
        <input
          id={id}
          type="text"
          role="combobox"
          aria-expanded={isOpen}
          aria-autocomplete="list"
          aria-controls={`${id}-listbox`}
          value={value}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onFocus={() => {
            if (!selectedLocation && value.trim().length >= 2) {
              setIsOpen(true)
            }
          }}
          placeholder={placeholder}
          disabled={disabled}
          autoComplete="off"
          className={`w-full rounded-md border bg-white py-2 pr-8 pl-9 text-sm text-slate-900 placeholder-slate-400 focus:ring-1 focus:outline-none disabled:bg-slate-50 disabled:opacity-70 ${
            selectedLocation
              ? 'border-emerald-400 focus:border-emerald-600 focus:ring-emerald-600'
              : 'border-slate-300 focus:border-[#0f4c81] focus:ring-[#0f4c81]'
          }`}
        />
        {selectedLocation && (
          <CheckCircle2
            className="pointer-events-none absolute top-1/2 right-2.5 h-4 w-4 -translate-y-1/2 text-emerald-600"
            aria-label="Location selected"
          />
        )}
      </div>

      {showSelectionHint && (
        <p className="mt-1 text-[11px] text-amber-700">
          Select a matching city from the suggestions.
        </p>
      )}

      {isOpen && (
        <div
          id={`${id}-listbox`}
          role="listbox"
          className="absolute right-0 left-0 z-50 mt-1 max-h-60 overflow-y-auto rounded-md border border-slate-200 bg-white shadow-lg"
        >
          {isSearching && (
            <div className="flex items-center gap-2 px-3 py-2.5 text-xs text-slate-600">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#0f4c81]" />
              <span>Searching locations...</span>
            </div>
          )}

          {!isSearching && searchError && (
            <div className="px-3 py-2.5 text-xs text-red-700">
              {searchError}
            </div>
          )}

          {!isSearching && !searchError && suggestions.length === 0 && (
            <div className="px-3 py-2.5 text-xs text-slate-500">
              No matching locations found.
            </div>
          )}

          {!isSearching &&
            !searchError &&
            suggestions.map((suggestion, index) => (
              <button
                key={suggestion.id}
                type="button"
                role="option"
                aria-selected={index === activeIndex}
                onMouseDown={(e) => {
                  e.preventDefault()
                  handleSelect(suggestion)
                }}
                className={`block w-full border-b border-slate-100 px-3 py-2 text-left last:border-b-0 ${
                  index === activeIndex
                    ? 'bg-sky-50 text-[#0f4c81]'
                    : 'hover:bg-slate-50'
                }`}
              >
                <p className="text-xs font-semibold text-slate-900">
                  {suggestion.name}
                </p>
                <p className="truncate text-[11px] text-slate-500">
                  {suggestion.place_name}
                </p>
              </button>
            ))}
        </div>
      )}
    </div>
  )
}
