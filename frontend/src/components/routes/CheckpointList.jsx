import CheckpointCard from './CheckpointCard'

export default function CheckpointList({ route }) {
  if (!route) return null

  const checkpoints = route.checkpoints || []

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-slate-900">
          Weather Checkpoints — {route.name}
        </h3>
        <span className="text-xs font-medium text-slate-500">
          {checkpoints.length} checkpoints (every {route.checkpoint_interval_miles} miles)
        </span>
      </div>

      {checkpoints.length === 0 ? (
        <p className="text-xs text-slate-500">
          No weather checkpoints available for this route.
        </p>
      ) : (
        <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
          {checkpoints.map((cp) => (
            <CheckpointCard key={cp.checkpoint_id} checkpoint={cp} />
          ))}
        </div>
      )}
    </section>
  )
}
