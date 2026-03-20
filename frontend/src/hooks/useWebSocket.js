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
      try {
        const msg = JSON.parse(e.data)
        addMessage(msg)
        // system 메시지에서 worker 상태 변경 감지
        if (msg.type === 'system' && msg.metadata?.worker_id) {
          updateWorkerStatus(msg.metadata.worker_id, msg.metadata.status)
        }
      } catch (_) {}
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
