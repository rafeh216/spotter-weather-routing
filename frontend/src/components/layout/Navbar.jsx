import { Truck } from 'lucide-react'

export default function Navbar({ healthStatus }) {
  const isHealthy = healthStatus === 'connected'
  const isChecking = healthStatus === 'loading'

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Truck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-slate-900">
              Spotter
            </h1>
            <p className="text-xs text-slate-600">
              Plan your journey. Check the weather. Travel safer.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700">
          <span
            className={`h-2 w-2 rounded-full ${
              isChecking
                ? 'bg-slate-400'
                : isHealthy
                  ? 'bg-emerald-600'
                  : 'bg-red-600'
            }`}
          />
          <span>
            {isChecking
              ? 'Checking Service...'
              : isHealthy
                ? 'Service Ready'
                : 'Service Offline'}
          </span>
        </div>
      </div>
    </header>
  )
}
