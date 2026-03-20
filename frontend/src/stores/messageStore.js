import { create } from 'zustand'

export const useMessageStore = create((set) => ({
  messages: [],
  workers: [],
  channel: 'general',
  ceoStatus: 'offline',

  addMessage: (msg) =>
    set((s) => ({ messages: [...s.messages, msg] })),

  setMessages: (msgs) => set({ messages: msgs }),

  setWorkers: (workers) => set({ workers }),

  addWorker: (worker) =>
    set((s) => ({ workers: [...s.workers, worker] })),

  removeWorker: (id) =>
    set((s) => ({ workers: s.workers.filter((w) => w.id !== id) })),

  updateWorkerStatus: (id, status) =>
    set((s) => ({
      workers: s.workers.map((w) => (w.id === id ? { ...w, status } : w)),
    })),

  setCeoStatus: (status) => set({ ceoStatus: status }),
}))
