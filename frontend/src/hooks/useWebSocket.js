import { useEffect, useRef } from 'react'
import { useMessageStore } from '../stores/messageStore'

const WS_URL = `ws://${window.location.host}/ws`

export function useWebSocket() {
  const ws = useRef(null)
  const addMessage = useMessageStore((s) => s.addMessage)
  const updateWorkerStatus = useMessageStore((s) => s.updateWorkerStatus)
  const reconnectTimer = useRef(null)

  const connect = () => {
    ws.current = new WebSocket(WS_URL)

    ws.current.onmessage = (e) => {
      let msg
      try {
        msg = JSON.parse(e.data)
      } catch (err) {
        console.warn('[WS] JSON parse error:', err)
        return
      }
      if (!msg || typeof msg.id !== 'number' || typeof msg.type !== 'string') {
        console.warn('[WS] unexpected message shape:', msg)
        return
      }
      addMessage(msg)
      if (msg.type === 'system' && msg.metadata?.worker_id && msg.metadata?.status) {
        updateWorkerStatus(msg.metadata.worker_id, msg.metadata.status)
      }
    }

    ws.current.onclose = () => {
      reconnectTimer.current = setTimeout(connect, 3000)
    }

    ws.current.onerror = () => {
      ws.current?.close()
    }
  }

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      ws.current?.close()
    }
  }, [])
}
