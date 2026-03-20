import React, { useState } from 'react'
import { useMessageStore } from '../stores/messageStore'

const ROLES = ['developer', 'pm']

export default function HireModal({ onClose }) {
  const addWorker = useMessageStore((s) => s.addWorker)
  const [form, setForm] = useState({ role: 'developer', name: '', workspace: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const set = (key, val) => setForm((f) => ({ ...f, [key]: val }))

  const handleHire = async () => {
    if (!form.name.trim()) { setError('이름을 입력하세요'); return }
    setLoading(true)
    setError('')
    try {
      const res = await fetch('/api/workers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          role: form.role,
          name: form.name.trim(),
          workspace: form.workspace.trim(),
        }),
      })
      if (!res.ok) {
        const d = await res.json()
        setError(d.detail ?? '채용 실패')
        return
      }
      const data = await res.json()
      addWorker(data.worker)
      onClose()
    } catch (e) {
      setError('서버 오류: ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-surface-2 rounded-xl p-6 w-96 shadow-xl">
        <h2 className="text-lg font-semibold mb-4">직원 채용</h2>

        <div className="space-y-3">
          <div>
            <label className="text-xs text-gray-400 mb-1 block">역할</label>
            <select
              value={form.role}
              onChange={(e) => set('role', e.target.value)}
              className="w-full bg-surface-3 rounded-lg px-3 py-2 text-sm text-gray-200 outline-none"
            >
              {ROLES.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-xs text-gray-400 mb-1 block">이름 *</label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => set('name', e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleHire()}
              placeholder="예: Alice"
              maxLength={50}
              className="w-full bg-surface-3 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 outline-none"
            />
          </div>

          {form.role === 'developer' && (
            <div>
              <label className="text-xs text-gray-400 mb-1 block">
                작업 디렉토리 <span className="text-gray-600">(선택)</span>
              </label>
              <input
                type="text"
                value={form.workspace}
                onChange={(e) => set('workspace', e.target.value)}
                placeholder="예: C:/projects/my-app"
                className="w-full bg-surface-3 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 outline-none"
              />
              <p className="text-xs text-gray-600 mt-1">미입력 시 현재 디렉토리에서 실행</p>
            </div>
          )}
        </div>

        {error && <p className="text-xs text-danger mt-3">{error}</p>}

        <div className="flex gap-2 justify-end mt-5">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-sm bg-surface-3 hover:bg-gray-600"
          >
            취소
          </button>
          <button
            onClick={handleHire}
            disabled={loading}
            className="px-4 py-2 rounded-lg text-sm bg-accent hover:bg-blue-500 text-white disabled:opacity-50"
          >
            {loading ? '채용 중...' : '채용'}
          </button>
        </div>
      </div>
    </div>
  )
}
