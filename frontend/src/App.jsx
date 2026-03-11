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
    clearAll,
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
      <div className="absolute top-4 left-4 md:top-8 md:left-8 z-30 flex flex-col gap-6">
        <div className="flex items-center gap-3 md:gap-4">
          <div className="w-10 h-10 md:w-12 md:h-12 glass-panel border-gold/30 flex items-center justify-center overflow-hidden">
            <img
              src="/logo.png"
              alt="Nexus Lex Logo"
              className="w-8 h-8 md:w-12 md:h-12 object-contain"
            />
          </div>
          <div>
            <h1 className="text-lg md:text-2xl font-serif tracking-tighter text-white">
              NEXUS <span className="text-gold">LEX</span>
            </h1>
            <p className="text-[8px] md:text-[10px] uppercase tracking-[0.3em] text-white/40 hidden sm:block">
              Constitutional Intelligence
            </p>
          </div>
        </div>
      </div>

      {/* Search Overlay */}
      <div
        className={clsx(
          "absolute left-1/2 -translate-x-1/2 z-30 transition-all duration-700 w-full px-6",
          isSearching || searchResult ?
            "top-20 md:top-12 max-w-xl"
          : "top-1/2 -translate-y-1/2 max-w-2xl",
        )}
      >
        {!isSearching && !searchResult && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center mb-6 md:mb-8"
          >
            <h2 className="text-2xl md:text-4xl font-serif text-white mb-2">
              Explore the Constitution
            </h2>
            <p className="text-gold/60 text-xs md:text-sm italic font-serif">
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
            placeholder="Ask about Article 19, 44th Amendment..."
            className={clsx(
              "relative w-full glass-panel bg-black/80 pl-12 md:pl-16 pr-6 text-white placeholder:text-white/20 focus:outline-none focus:ring-1 focus:ring-gold/50 transition-all",
              isSearching || searchResult ?
                "h-10 md:h-12 text-sm md:text-base"
              : "h-14 md:h-16 text-base md:text-lg",
            )}
          />
          <Search
            className="absolute left-4 md:left-6 top-1/2 -translate-y-1/2 text-gold/60"
            size={isSearching || searchResult ? 16 : 22}
          />
          {/* ... existing clear and activity buttons ... */}

          {(isSearching || searchResult) && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                clearAll();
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

      {/* Simplified System Footer */}
      <div className="absolute bottom-4 left-12 z-10 flex items-center gap-4 text-[8px] tracking-[0.4em] text-white/20 font-mono">
        <div className="w-1 h-1 rounded-full bg-cyan/40 animate-pulse" />
        NEXUS_LEX_PLATFORM // PRE_ALPHA_STABLE
      </div>
    </div>
  );
}

export default App;
