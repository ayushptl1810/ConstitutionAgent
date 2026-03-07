import React, { useState, useEffect } from "react";
import { Search, Info, ShieldCheck, Activity } from "lucide-react";
import { motion } from "framer-motion";
import clsx from "clsx";
import NexusGraph from "./components/NexusGraph";
import Dossier from "./components/Dossier";
import SystemTerminal from "./components/SystemTerminal";
import TemporalTimeline from "./components/TemporalTimeline";
import { useLexStore } from "./store/useLexStore";

function App() {
  const [query, setQuery] = useState("");
  const {
    performSearch,
    stats,
    fetchStats,
    isSearching,
    searchResult,
    resetCamera,
  } = useLexStore();

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (query.trim()) {
      performSearch(query);
    }
  };

  return (
    <div className="relative h-screen w-screen bg-onyx overflow-hidden selection:bg-gold/30 selection:text-white">
      {/* 3D Background */}
      <NexusGraph />
      <div className="absolute inset-0 bg-gradient-to-t from-onyx via-transparent to-transparent pointer-events-none" />

      {/* Header / Sidebar Branding */}
      <div className="absolute top-8 left-8 z-30 flex flex-col gap-6">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 glass-panel border-gold/30 flex items-center justify-center overflow-hidden">
            <img
              src="/logo.png"
              alt="Nexus Lex Logo"
              className="w-12 h-12 object-contain"
            />
          </div>
          <div>
            <h1 className="text-2xl font-serif tracking-tighter text-white">
              NEXUS <span className="text-gold">LEX</span>
            </h1>
            <p className="text-[10px] uppercase tracking-[0.3em] text-white/40">
              Constitutional Intelligence
            </p>
          </div>
        </div>

        {/* Stats Strip */}
        {stats && (
          <div className="flex flex-col gap-4 pt-8">
            <div className="glass-panel p-4 flex flex-col gap-1 w-48 bg-white/5">
              <span className="text-[9px] uppercase tracking-widest text-gold/60">
                Active Provisions
              </span>
              <span className="text-xl font-serif text-white">
                {stats.articles + stats.clauses}
              </span>
            </div>
            <div className="glass-panel p-4 flex flex-col gap-1 w-48 bg-white/5">
              <span className="text-[9px] uppercase tracking-widest text-cyan/60">
                Graph Complexity
              </span>
              <span className="text-xl font-serif text-white">
                {stats.total_connections}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Search Overlay */}
      <div
        className={clsx(
          "absolute left-1/2 -translate-x-1/2 z-30 transition-all duration-700 w-full max-w-2xl px-6",
          isSearching || searchResult ? "top-12" : "top-1/2 -translate-y-1/2",
        )}
      >
        {!isSearching && !searchResult && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center mb-8"
          >
            <h2 className="text-4xl font-serif text-white mb-2">
              Explore the Constitution
            </h2>
            <p className="text-gold/60 text-sm italic font-serif">
              "Query the structural evolution of the Indian legal framework"
            </p>
          </motion.div>
        )}

        <form onSubmit={handleSubmit} className="relative group">
          <div className="absolute -inset-1 bg-gradient-to-r from-gold/50 to-cyan/50 rounded-2xl blur opacity-10 group-hover:opacity-25 transition duration-1000"></div>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask about Article 19, the 44th Amendment..."
            className={clsx(
              "relative w-full glass-panel bg-black/80 pl-16 pr-6 text-white placeholder:text-white/20 focus:outline-none focus:ring-1 focus:ring-gold/50 transition-all",
              isSearching || searchResult ? "h-12 text-base" : "h-16 text-lg",
            )}
          />
          <Search
            className="absolute left-6 top-1/2 -translate-y-1/2 text-gold/60"
            size={isSearching || searchResult ? 18 : 24}
          />

          {(isSearching || searchResult) && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                resetCamera();
                useLexStore.setState({
                  searchResult: null,
                  executionTrace: [],
                });
              }}
              className="absolute right-4 top-1/2 -translate-y-1/2 text-[10px] uppercase tracking-widest text-white/40 hover:text-white transition-colors"
            >
              Clear
            </button>
          )}

          {isSearching && (
            <div className="absolute right-16 top-1/2 -translate-y-1/2 text-cyan">
              <Activity className="animate-spin" size={16} />
            </div>
          )}
        </form>
      </div>

      {/* Sidebars and Tools */}
      <Dossier />
      <SystemTerminal />
      <TemporalTimeline />

      {/* Footer Branding */}
      <div className="absolute bottom-1 right-12 text-[8px] uppercase tracking-[0.5em] text-white/20 z-10 py-1 border-t border-white/5">
        Constitution Intelligence Agent — Alpha v1.0
      </div>
    </div>
  );
}

export default App;
