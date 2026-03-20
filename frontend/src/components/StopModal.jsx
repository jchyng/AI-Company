import React from 'react'
import { useMessageStore } from '../stores/messageStore'

export default function StopModal({ worker, onClose }) {
  const updateWorkerStatus = useMessageStore((s) => s.updateWorkerStatus)

  const handleStop = async () => {
    try {
      await fetch(`/api/workers/${worker.id}/stop`, { method: 'POST' })
      updateWorkerStatus(worker.id, 'idle')
    } catch (e) {
      alert('중단 실패: ' + e.message)
    } finally {
      onClose()
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-surface-2 rounded-xl p-6 w-80 shadow-xl">
        <h2 className="text-lg font-semibold mb-1">작업 중단</h2>
        <p className="text-sm text-gray-400 mb-4">
          <span className="text-white font-medium">{worker.name}</span>의 현재 작업을 즉시 중단합니다.
        </p>
        <div className="flex gap-2 justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-sm bg-surface-3 hover:bg-gray-600"
          >
            취소
          </button>
          <button
            onClick={handleStop}
            className="px-4 py-2 rounded-lg text-sm bg-danger hover:bg-red-600 text-white"
          >
            중단
          </button>
        </div>
      </div>
    </div>
  )
}
