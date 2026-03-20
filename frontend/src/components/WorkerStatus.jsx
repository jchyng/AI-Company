import React, { useState } from 'react'
import StopModal from './StopModal'
import FireModal from './FireModal'

const STATUS_DOT = {
  idle: 'bg-green-400',
  working: 'bg-yellow-400 animate-pulse',
  done: 'bg-green-400',
  error: 'bg-red-400',
  offline: 'bg-gray-500',
}

export default function WorkerStatus({ workers, onSelect, selectedId }) {
  const [stopping, setStopping] = useState(null)
  const [firing, setFiring] = useState(null)

  return (
    <div className="mt-4">
      <p className="text-xs text-gray-500 uppercase tracking-wider px-3 mb-2">직원</p>
      {workers.length === 0 && (
        <p className="text-xs text-gray-600 px-3">채용된 직원이 없습니다</p>
      )}
      {workers.map((w) => (
        <div
          key={w.id}
          onClick={() => onSelect(w)}
          className={`flex items-center gap-2 px-3 py-1.5 rounded cursor-pointer ${
            selectedId === w.id ? 'bg-accent/20 text-accent' : 'hover:bg-surface-3'
          }`}
        >
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${STATUS_DOT[w.status] ?? 'bg-gray-500'}`} />
          <div className="flex-1 min-w-0">
            <p className="text-sm text-gray-200 truncate">{w.name}</p>
            <p className="text-xs text-gray-500 truncate">{w.role}</p>
          </div>
          <div className="flex gap-1 flex-shrink-0" onClick={(e) => e.stopPropagation()}>
            {w.status === 'working' && (
              <button
                onClick={() => setStopping(w)}
                className="text-xs text-yellow-400 hover:text-yellow-300"
              >
                중단
              </button>
            )}
            <button
              onClick={() => setFiring(w)}
              className="text-xs text-danger hover:text-red-300"
            >
              해고
            </button>
          </div>
        </div>
      ))}

      {stopping && <StopModal worker={stopping} onClose={() => setStopping(null)} />}
      {firing && <FireModal worker={firing} onClose={() => setFiring(null)} />}
    </div>
  )
}
