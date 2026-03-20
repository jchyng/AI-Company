import React, { useState, useRef } from 'react'
import { useMessageStore } from '../stores/messageStore'

const ROLES = ['developer', 'pm']

export default function HireModal({ onClose }) {
  const addWorker = useMessageStore((s) => s.addWorker)
  const [form, setForm] = useState({ role: 'developer', name: '', workspace: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const dirInputRef = useRef(null)

  const set = (key, val) => setForm((f) => ({ ...f, [key]: val }))

  const handleDirPick = async () => {
    // showDirectoryPicker API (Chrome 86+) — 폴더 이름만 얻을 수 있음
    if (window.showDirectoryPicker) {
      try {
        const handle = await window.showDirectoryPicker()
        // 전체 경로는 브라우저 보안 제한으로 얻을 수 없으므로
        // 폴더명을 채워주고 사용자가 앞 경로를 직접 수정하도록 안내
        set('workspace', handle.name)
      } catch (e) {
        // 사용자가 취소한 경우 무시
        if (e.name !== 'AbortError') console.error(e)
      }
      return
    }
    // fallback: <input webkitdirectory>
    dirInputRef.current?.click()
  }

  const handleDirInputChange = (e) => {
    const file = e.target.files?.[0]
    if (file) {
      const folderName = file.webkitRelativePath.split('/')[0]
      set('workspace', folderName)
    }
  }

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
          {/* 역할 */}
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

          {/* 이름 */}
          <div>
            <label className="text-xs text-gray-400 mb-1 block">이름 *</label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => set('name', e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleHire()}
              placeholder="예: Alice"
              maxLength={50}
              autoFocus
              className="w-full bg-surface-3 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 outline-none"
            />
          </div>

          {/* 작업 디렉토리 (developer 전용) */}
          {form.role === 'developer' && (
            <div>
              <label className="text-xs text-gray-400 mb-1 block">
                작업 디렉토리
                <span className="text-gray-600 ml-1">(선택)</span>
              </label>

              {/* 입력 + 폴더 선택 버튼 */}
              <div className="flex gap-2">
                <input
                  type="text"
                  value={form.workspace}
                  onChange={(e) => set('workspace', e.target.value)}
                  placeholder="예: C:/projects/my-app"
                  className="flex-1 bg-surface-3 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 outline-none min-w-0"
                />
                <button
                  type="button"
                  onClick={handleDirPick}
                  title="폴더 선택"
                  className="flex-shrink-0 px-3 py-2 bg-surface-3 hover:bg-gray-600 rounded-lg text-sm text-gray-400 hover:text-gray-200 transition-colors"
                >
                  📂
                </button>
              </div>

              {/* 경로 입력 안내 */}
              <div className="mt-1.5 text-xs text-gray-600 space-y-0.5">
                <p>📂 버튼: 폴더명만 자동 입력 → 앞 경로를 직접 수정하세요</p>
                <p>또는 파일 탐색기 주소창 클릭 후 경로를 복사해 붙여넣으세요</p>
              </div>

              {/* 선택된 경로 미리보기 */}
              {form.workspace && (
                <div className="mt-2 bg-surface-3 rounded px-3 py-1.5 flex items-center justify-between">
                  <span className="text-xs text-gray-300 truncate">{form.workspace}</span>
                  <button
                    onClick={() => set('workspace', '')}
                    className="text-gray-600 hover:text-gray-400 ml-2 flex-shrink-0 text-xs"
                  >
                    ✕
                  </button>
                </div>
              )}

              {/* hidden file input fallback */}
              <input
                ref={dirInputRef}
                type="file"
                webkitdirectory=""
                className="hidden"
                onChange={handleDirInputChange}
              />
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
