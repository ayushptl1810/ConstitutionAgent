import React, { useEffect } from "react";
import { useLexStore } from "../store/useLexStore";

const TemporalTimeline = () => {
  const { timeline, fetchTimeline, selectedYear, setSelectedYear } =
    useLexStore();

  useEffect(() => {
    fetchTimeline();
  }, [fetchTimeline]);

  return (
    <div className="fixed bottom-4 left-4 right-4 md:bottom-8 md:left-12 md:right-[500px] h-16 md:h-20 glass-panel z-20 px-4 md:px-8 flex flex-col justify-center">
      <div className="flex justify-between items-end mb-2">
        <span className="text-[10px] text-white/30 tracking-widest uppercase">
          Temporal Evolution
        </span>
        <span className="text-2xl font-serif text-gold-bright">
          {selectedYear}
        </span>
        <span className="text-[10px] text-white/30 tracking-widest uppercase">
          1950 — 2024
        </span>
      </div>

      <div className="relative h-1.5 bg-white/5 rounded-full mt-4">
        {/* Landmarks - show pulse for years with amendments */}
        {timeline.map((item, i) => (
          <div
            key={i}
            className="absolute h-1.5 w-1 bg-gold/40 rounded-full"
            style={{ left: `${((item.year - 1950) / 74) * 100}%` }}
          />
        ))}

        <input
          type="range"
          min="1950"
          max="2024"
          value={selectedYear}
          onChange={(e) => setSelectedYear(parseInt(e.target.value))}
          className="absolute inset-0 w-full bg-transparent appearance-none cursor-pointer accent-gold"
        />
      </div>
    </div>
  );
};

export default TemporalTimeline;
