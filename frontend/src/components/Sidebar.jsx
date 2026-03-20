import React, { useState } from 'react'
import WorkerStatus from './WorkerStatus'
import HireModal from './HireModal'
import { useMessageStore } from '../stores/messageStore'

export default function Sidebar({ selectedWorker, onSelectWorker }) {
  const workers = useMessageStore((s) => s.workers)
  const ceoStatus = useMessageStore((s) => s.ceoStatus)
  const setCeoStatus = useMessageStore((s) => s.setCeoStatus)
  const [showHire, setShowHire] = useState(false)
  const [togglingCeo, setTogglingCeo] = useState(false)

  const toggleCeoStatus = async () => {
    const next = ceoStatus === 'online' ? 'offline' : 'online'
    setTogglingCeo(true)
    try {
      await fetch('/api/ceo/status', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: next }),
      })
      setCeoStatus(next)
    } catch (e) {
      console.error(e)
    } finally {
      setTogglingCeo(false)
    }
  }

  return (
    <aside className="w-60 bg-surface-2 flex flex-col border-r border-gray-800 flex-shrink-0">
      <div className="px-4 py-4 border-b border-gray-800">
        <h1 className="font-bold text-white">AI Company</h1>
        <p className="text-xs text-gray-500">자율 에이전트 시스템</p>
      </div>

      {/* 채널 */}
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

      {/* 직원 목록 */}
      <WorkerStatus
        workers={workers}
        onSelect={onSelectWorker}
        selectedId={selectedWorker?.id}
      />

      {/* 채용 버튼 */}
      <div className="px-3 mt-2">
        <button
          onClick={() => setShowHire(true)}
          className="w-full text-xs text-gray-500 hover:text-gray-300 border border-gray-700 hover:border-gray-500 rounded-lg py-1.5 transition-colors"
        >
          + 직원 채용
        </button>
      </div>

      {/* CEO 상태 */}
      <div className="mt-auto p-3 border-t border-gray-800">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${ceoStatus === 'online' ? 'bg-green-400' : 'bg-gray-500'}`} />
            <p className="text-xs text-gray-400">CEO (나)</p>
          </div>
          <button
            onClick={toggleCeoStatus}
            disabled={togglingCeo}
            className={`text-xs px-2 py-0.5 rounded transition-colors ${
              ceoStatus === 'online'
                ? 'bg-green-900/50 text-green-400 hover:bg-red-900/50 hover:text-red-400'
                : 'bg-gray-800 text-gray-500 hover:bg-green-900/50 hover:text-green-400'
            }`}
          >
            {ceoStatus === 'online' ? 'online' : 'offline'}
          </button>
        </div>
      </div>

      {showHire && <HireModal onClose={() => setShowHire(false)} />}
    </aside>
  )
}
