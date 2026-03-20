import React, { useState } from 'react'
import StopModal from './StopModal'

const STATUS_DOT = {
  idle: 'bg-green-400',
  working: 'bg-yellow-400 animate-pulse',
  done: 'bg-green-400',
  error: 'bg-red-400',
  offline: 'bg-gray-500',
}

export default function WorkerStatus({ workers }) {
  const [stopping, setStopping] = useState(null)

  return (
    <div className="mt-4">
      <p className="text-xs text-gray-500 uppercase tracking-wider px-3 mb-2">직원</p>
      {workers.map((w) => (
        <div key={w.id} className="flex items-center gap-2 px-3 py-1.5 rounded hover:bg-surface-3">
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${STATUS_DOT[w.status] ?? 'bg-gray-500'}`} />
          <div className="flex-1 min-w-0">
            <p className="text-sm text-gray-200 truncate">{w.name}</p>
            <p className="text-xs text-gray-500 truncate">{w.role}</p>
          </div>
          {w.status === 'working' && (
            <button
              onClick={() => setStopping(w)}
              className="text-xs text-danger hover:text-red-300 flex-shrink-0"
            >
              중단
            </button>
          )}
        </div>
      ))}
      {stopping && (
        <StopModal worker={stopping} onClose={() => setStopping(null)} />
      )}
    </div>
  )
}
