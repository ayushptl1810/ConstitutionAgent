import React, { useEffect, useRef } from "react";
import { useLexStore } from "../store/useLexStore";
import { Terminal } from "lucide-react";

const SystemTerminal = () => {
  const { executionTrace } = useLexStore();
  const bottomRef = useRef();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [executionTrace]);

  return (
    <div className="fixed bottom-4 right-6 w-[450px] h-36 glass-panel z-50 flex flex-col overflow-hidden font-mono text-[10px] shadow-[0_20px_50px_rgba(0,0,0,0.5)] border border-white/10">
      <div className="bg-white/5 px-4 py-2 flex items-center gap-2 border-b border-white/5">
        <Terminal size={10} className="text-cyan" />
        <span className="text-cyan/60 uppercase tracking-tighter">
          System Execution Trace
        </span>
      </div>
      <div className="flex-1 overflow-y-auto p-4 space-y-1 scrollbar-none">
        {executionTrace.map((msg, i) => (
          <div key={i} className="flex gap-2">
            <span className="text-white/20">[{i}]</span>
            <span className="text-cyan/80">{msg}</span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
};

export default SystemTerminal;
