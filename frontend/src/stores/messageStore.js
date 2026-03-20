import { create } from 'zustand'

export const useMessageStore = create((set, get) => ({
  messages: [],
  workers: [],
  channel: 'general',

  addMessage: (msg) =>
    set((s) => ({ messages: [...s.messages, msg] })),

  setMessages: (msgs) => set({ messages: msgs }),

  setWorkers: (workers) => set({ workers }),

  updateWorkerStatus: (id, status) =>
    set((s) => ({
      workers: s.workers.map((w) => (w.id === id ? { ...w, status } : w)),
    })),
}))
