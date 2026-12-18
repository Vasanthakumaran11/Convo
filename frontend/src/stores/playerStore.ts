import { create } from "zustand";

interface PlayerState {
  currentTime: number;
  duration: number;
  isPlaying: boolean;
  seekTarget: number | null;
  setCurrentTime: (time: number) => void;
  setDuration: (duration: number) => void;
  setIsPlaying: (playing: boolean) => void;
  requestSeek: (time: number) => void;
  clearSeekTarget: () => void;
  reset: () => void;
}

export const usePlayerStore = create<PlayerState>((set) => ({
  currentTime: 0,
  duration: 0,
  isPlaying: false,
  seekTarget: null,
  setCurrentTime: (currentTime) => set({ currentTime }),
  setDuration: (duration) => set({ duration }),
  setIsPlaying: (isPlaying) => set({ isPlaying }),
  requestSeek: (seekTarget) => set({ seekTarget }),
  clearSeekTarget: () => set({ seekTarget: null }),
  reset: () => set({ currentTime: 0, duration: 0, isPlaying: false, seekTarget: null }),
}));
