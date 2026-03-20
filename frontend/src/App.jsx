import React, { useEffect, useState } from 'react'
import Sidebar from './components/Sidebar'
import MessageTimeline from './components/MessageTimeline'
import MessageInput from './components/MessageInput'
import { useWebSocket } from './hooks/useWebSocket'
import { useMessageStore } from './stores/messageStore'

export default function App() {
  const [selectedWorker, setSelectedWorker] = useState(null)
  const { setMessages, setWorkers, setCeoStatus } = useMessageStore()

  useWebSocket()

  useEffect(() => {
    fetch('/api/messages?channel=general&limit=100')
      .then((r) => r.json())
      .then((d) => setMessages(d.messages ?? []))
      .catch(() => {})

    fetch('/api/workers')
      .then((r) => r.json())
      .then((d) => setWorkers(Array.isArray(d) ? d : []))
      .catch(() => {})

    fetch('/api/ceo/status')
      .then((r) => r.json())
      .then((d) => setCeoStatus(d.status ?? 'offline'))
      .catch(() => {})
  }, [])

  const channelTitle = selectedWorker ? selectedWorker.name : '# general'

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar selectedWorker={selectedWorker} onSelectWorker={setSelectedWorker} />
      <main className="flex flex-col flex-1 min-w-0">
        <header className="px-4 py-3 border-b border-gray-800 flex items-center gap-2">
          <span className="font-semibold text-gray-100">{channelTitle}</span>
          {selectedWorker && (
            <span className="text-xs text-gray-500">{selectedWorker.role}</span>
          )}
        </header>
        <MessageTimeline />
        <MessageInput targetWorkerId={selectedWorker?.id} />
      </main>
    </div>
  )
}
