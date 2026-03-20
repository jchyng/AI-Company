import React, { useState } from 'react'
import { useMessageStore } from '../stores/messageStore'

export default function MessageInput({ targetWorkerId }) {
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const addMessage = useMessageStore((s) => s.addMessage)

  const send = async () => {
    const msg = text.trim()
    if (!msg || sending) return
    setSending(true)
    try {
      if (targetWorkerId) {
        await fetch(`/api/workers/${targetWorkerId}/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: msg }),
        })
      } else {
        await fetch('/api/messages', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({}),
        })
        // fallback: POST /messages query param
        const params = new URLSearchParams({ from_id: 'ceo', body: msg, msg_type: 'chat' })
        await fetch(`/api/messages?${params}`, { method: 'POST' })
      }
      setText('')
    } catch (e) {
      console.error(e)
    } finally {
      setSending(false)
    }
  }

  const onKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  return (
    <div className="px-4 pb-4">
      <div className="flex gap-2 bg-surface-3 rounded-xl px-3 py-2">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="메시지 입력 (Enter 전송, Shift+Enter 줄바꿈)"
          rows={1}
          className="flex-1 bg-transparent resize-none text-sm text-gray-200 placeholder-gray-600 outline-none"
        />
        <button
          onClick={send}
          disabled={!text.trim() || sending}
          className="text-accent hover:text-blue-300 disabled:text-gray-600 text-sm font-medium"
        >
          전송
        </button>
      </div>
    </div>
  )
}
