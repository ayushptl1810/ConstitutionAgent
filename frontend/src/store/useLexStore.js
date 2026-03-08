import { create } from "zustand";
import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export const useLexStore = create((set, get) => ({
  // Graph Data
  graphData: { nodes: [], links: [] },
  isGraphLoading: false,

  // Search & Results
  searchResult: null,
  isSearching: false,
  executionTrace: [
    "Initializing Neural Framework...",
    "Establishing Bolt connection to Neo4j...",
    "Establishing gRPC connection to Qdrant...",
    "Nexus Lex Intelligence Dashboard [READY]",
  ],
  cameraResetTrigger: 0,

  // Stats & Timeline
  stats: null,
  timeline: [],
  selectedYear: 2024,

  // Actions
  fetchGraph: async () => {
    set({ isGraphLoading: true });
    try {
      const res = await axios.get(`${API_BASE}/graph/explore`);
      set({ graphData: res.data, isGraphLoading: false });
    } catch (err) {
      console.error("Error fetching graph:", err);
      set({ isGraphLoading: false });
    }
  },

  fetchStats: async () => {
    try {
      const res = await axios.get(`${API_BASE}/stats`);
      set({ stats: res.data });
    } catch (err) {
      console.error("Error fetching stats:", err);
    }
  },

  fetchTimeline: async () => {
    try {
      const res = await axios.get(`${API_BASE}/timeline`);
      set({ timeline: res.data });
    } catch (err) {
      console.error("Error fetching timeline:", err);
    }
  },

  performSearch: async (query) => {
    set((state) => ({
      isSearching: true,
      executionTrace: [
        ...state.executionTrace,
        `> QUERY: ${query}`,
        "LangGraph sequence initiated...",
      ],
    }));
    try {
      const res = await axios.post(`${API_BASE}/search`, { query });
      const newTrace = res.data.execution_trace || [];
      set((state) => ({
        searchResult: res.data,
        executionTrace: [
          ...state.executionTrace,
          ...newTrace,
          "Analysis Complete.",
        ],
        isSearching: false,
      }));
    } catch (err) {
      console.error("Search error:", err);
      set((state) => ({
        isSearching: false,
        executionTrace: [
          ...state.executionTrace,
          "ERROR: Nexus connection timeout during reasoning.",
        ],
      }));
    }
  },

  setSelectedYear: (year) => set({ selectedYear: year }),
  resetCamera: () =>
    set((state) => ({
      cameraResetTrigger: (state.cameraResetTrigger || 0) + 1,
    })),
  addTrace: (msg) =>
    set((state) => ({ executionTrace: [...state.executionTrace, msg] })),

  clearAll: () => {
    set({
      searchResult: null,
      isSearching: false,
      executionTrace: [
        "Initializing Neural Framework...",
        "Establishing Bolt connection to Neo4j...",
        "Establishing gRPC connection to Qdrant...",
        "Nexus Lex Intelligence Dashboard [READY]",
      ],
    });
    get().resetCamera();
  },
}));
