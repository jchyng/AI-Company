import React, { useEffect, useRef } from 'react'
import { useMessageStore } from '../stores/messageStore'

const DISPLAY_NAME = { ceo: 'CEO', system: 'System' }

const TYPE_STYLE = {
  chat: 'text-gray-200',
  task_assign: 'text-blue-300',
  task_result: 'text-green-300',
  escalation: 'text-yellow-300',
  system: 'text-gray-500 italic',
}

const TYPE_BADGE = {
  task_assign: 'bg-blue-900/40 text-blue-300',
  task_result: 'bg-green-900/40 text-green-300',
  escalation: 'bg-yellow-900/40 text-yellow-300',
}

export default function MessageTimeline() {
  const messages = useMessageStore((s) => s.messages)
  const workers = useMessageStore((s) => s.workers)
  const bottomRef = useRef(null)

  const nameOf = (id) => {
    if (!id) return null
    return DISPLAY_NAME[id] ?? workers.find((w) => w.id === id)?.name ?? id
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center text-gray-600">
        <p className="text-sm">아직 메시지가 없습니다</p>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
      {messages.map((msg) => (
        <div key={msg.id} className="group">
          <div className="flex items-baseline gap-2 mb-0.5">
            <span className="text-sm font-medium text-gray-300">{nameOf(msg.from_id)}</span>
            {msg.to_id && (
              <span className="text-xs text-gray-600">→ {nameOf(msg.to_id)}</span>
            )}
            {TYPE_BADGE[msg.type] && (
              <span className={`text-xs px-1.5 py-0.5 rounded ${TYPE_BADGE[msg.type]}`}>
                {msg.type}
              </span>
            )}
            <span className="text-xs text-gray-700 ml-auto opacity-0 group-hover:opacity-100">
              {msg.created_at?.slice(11, 16)}
            </span>
          </div>
          <p className={`text-sm whitespace-pre-wrap ${TYPE_STYLE[msg.type] ?? 'text-gray-200'}`}>
            {msg.body}
          </p>
        </div>
      ))}
      <div ref={bottomRef} />
    </div>
  )
}
