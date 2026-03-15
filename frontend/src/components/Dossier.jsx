import React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useLexStore } from "../store/useLexStore";
import { ScrollText, Shield, Clock, BookOpen } from "lucide-react";

const Dossier = () => {
  const { searchResult, isSearching } = useLexStore();

  if (!searchResult && !isSearching) return null;

  return (
    <motion.div
      initial={{ x: 400, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      className="fixed bottom-0 left-0 right-0 md:left-auto md:right-6 md:top-24 md:bottom-[180px] w-full md:w-[450px] h-[60vh] md:h-auto md:max-h-none glass-panel z-40 flex flex-col overflow-hidden rounded-t-3xl md:rounded-xl shadow-[0_-20px_50px_rgba(0,0,0,0.5)] md:shadow-2xl"
    >
      <div className="p-6 border-b border-white/10 bg-white/5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <ScrollText className="text-gold" size={20} />
          <h2 className="text-lg font-serif tracking-wide text-gold">
            Legal Dossier
          </h2>
        </div>
        {searchResult?.confidence && (
          <div className="text-xs px-2 py-1 rounded bg-gold/10 text-gold border border-gold/20">
            {Math.round(searchResult.confidence * 100)}% Confidence
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-8 font-serif leading-relaxed text-gray-300">
        <AnimatePresence mode="wait">
          {isSearching ?
            <motion.div
              key="searching"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="space-y-4"
            >
              <div className="h-4 w-3/4 bg-white/5 animate-pulse rounded" />
              <div className="h-4 w-full bg-white/5 animate-pulse rounded" />
              <div className="h-4 w-5/6 bg-white/5 animate-pulse rounded" />
            </motion.div>
          : <motion.div
              key="result"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-8"
            >
              <div>
                <span className="text-xs uppercase tracking-widest text-gold/60 block mb-2">
                  Constitutional Status
                </span>
                <p className="text-xl text-white italic">
                  {searchResult.constitutional_status}
                </p>
              </div>

              <div className="prose prose-invert max-w-none">
                <p className="whitespace-pre-wrap">{searchResult.answer}</p>
              </div>

              {searchResult.sources && (
                <div className="pt-6 border-t border-white/5">
                  <span className="text-xs uppercase tracking-widest text-gold/60 block mb-4">
                    Sources Citations
                  </span>
                  <div className="space-y-3">
                    {searchResult.sources.map((src, i) => (
                      <div
                        key={i}
                        className="flex gap-3 text-sm bg-white/5 p-3 rounded group hover:bg-white/10 transition-colors"
                      >
                        <BookOpen size={14} className="text-gold/60 mt-1" />
                        <div>
                          <p className="text-white">
                            Article {src.article}, {src.amendment}th Amendment (
                            {src.year})
                          </p>
                          <p className="text-gray-500 text-xs italic mt-1 line-clamp-2">
                            "{src.text_used}"
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </motion.div>
          }
        </AnimatePresence>
      </div>
    </motion.div>
  );
};

export default Dossier;
