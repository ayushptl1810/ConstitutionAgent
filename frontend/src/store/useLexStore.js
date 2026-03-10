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
      const response = await fetch(`${API_BASE}/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });

      if (!response.ok) throw new Error("Network response was not ok");
      if (!response.body) throw new Error("ReadableStream not supported");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        // Keep the last partial line in the buffer
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const event = JSON.parse(line);
            if (event.type === "trace") {
              set((state) => ({
                executionTrace: [...state.executionTrace, event.message],
              }));
            } else if (event.type === "result") {
              set((state) => ({
                searchResult: event.payload,
                executionTrace: [
                  ...state.executionTrace,
                  ...(event.payload.execution_trace || []),
                  "Analysis Complete.",
                ],
                isSearching: false,
              }));
            } else if (event.type === "error") {
              throw new Error(event.message);
            }
          } catch (e) {
            console.error("Error parsing stream line:", e, line);
          }
        }
      }
    } catch (err) {
      console.error("Search error:", err);
      set((state) => ({
        isSearching: false,
        executionTrace: [
          ...state.executionTrace,
          `ERROR: ${err.message || "Nexus connection timeout during reasoning."}`,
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
