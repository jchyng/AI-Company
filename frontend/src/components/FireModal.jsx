import React, { useState } from 'react'
import { useMessageStore } from '../stores/messageStore'

export default function FireModal({ worker, onClose }) {
  const removeWorker = useMessageStore((s) => s.removeWorker)
  const [loading, setLoading] = useState(false)

  const handleFire = async () => {
    setLoading(true)
    try {
      await fetch(`/api/workers/${worker.id}`, { method: 'DELETE' })
      removeWorker(worker.id)
      onClose()
    } catch (e) {
      alert('해고 실패: ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-surface-2 rounded-xl p-6 w-80 shadow-xl">
        <h2 className="text-lg font-semibold mb-1">직원 해고</h2>
        <p className="text-sm text-gray-400 mb-4">
          <span className="text-white font-medium">{worker.name}</span>({worker.role})을 해고합니다.
          진행 중인 작업이 있으면 중단됩니다.
        </p>
        <div className="flex gap-2 justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-sm bg-surface-3 hover:bg-gray-600"
          >
            취소
          </button>
          <button
            onClick={handleFire}
            disabled={loading}
            className="px-4 py-2 rounded-lg text-sm bg-danger hover:bg-red-600 text-white disabled:opacity-50"
          >
            {loading ? '처리 중...' : '해고'}
          </button>
        </div>
      </div>
    </div>
  )
}
