import React from 'react'
import WorkerStatus from './WorkerStatus'
import { useMessageStore } from '../stores/messageStore'

export default function Sidebar({ selectedWorker, onSelectWorker }) {
  const workers = useMessageStore((s) => s.workers)

  return (
    <aside className="w-60 bg-surface-2 flex flex-col border-r border-gray-800 flex-shrink-0">
      <div className="px-4 py-4 border-b border-gray-800">
        <h1 className="font-bold text-white">AI Company</h1>
        <p className="text-xs text-gray-500">자율 에이전트 시스템</p>
      </div>

      <div className="mt-3">
        <p className="text-xs text-gray-500 uppercase tracking-wider px-3 mb-1">채널</p>
        <button
          onClick={() => onSelectWorker(null)}
          className={`w-full text-left px-3 py-1.5 rounded text-sm ${
            !selectedWorker ? 'bg-accent/20 text-accent' : 'text-gray-400 hover:bg-surface-3'
          }`}
        >
          # general
        </button>
      </div>

      <WorkerStatus workers={workers} />

      <div className="mt-auto p-3 border-t border-gray-800">
        <p className="text-xs text-gray-600">CEO (나)</p>
      </div>
    </aside>
  )
}
