"use client";

import React, { useState, useEffect, useRef } from 'react';

export default function DraggableStickyNote({ 
  checklist, 
  onClose 
}: { 
  checklist: any[], 
  onClose?: () => void 
}) {
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragOffset, setDragOffset] = useState({ x: 0, y: 0 });
  const noteRef = useRef<HTMLDivElement>(null);

  // Initialize in the viewport (clamp for narrow screens / dashboard chrome)
  useEffect(() => {
    if (typeof window === "undefined") return;
    const width = 340;
    const x = Math.max(10, Math.min(window.innerWidth - width - 16, window.innerWidth - 380));
    const y = Math.max(72, Math.min(120, window.innerHeight - 200));
    setPosition({ x, y });

    const onResize = () => {
      setPosition((prev) => ({
        x: Math.max(10, Math.min(prev.x, window.innerWidth - width - 10)),
        y: Math.max(10, Math.min(prev.y, window.innerHeight - 80)),
      }));
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!noteRef.current) return;
    // Only allow drag on the header area
    if ((e.target as HTMLElement).closest('.close-btn')) return;
    
    setIsDragging(true);
    setDragOffset({
      x: e.clientX - position.x,
      y: e.clientY - position.y
    });
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isDragging) return;
    
    // Calculate new position bounded by window dimensions
    let newX = e.clientX - dragOffset.x;
    let newY = e.clientY - dragOffset.y;
    
    if (noteRef.current && typeof window !== 'undefined') {
      const rect = noteRef.current.getBoundingClientRect();
      // Keep within bounds roughly
      newX = Math.max(10, Math.min(newX, window.innerWidth - rect.width - 10));
      newY = Math.max(10, Math.min(newY, window.innerHeight - rect.height - 10));
    }
    
    setPosition({ x: newX, y: newY });
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    setIsDragging(false);
    e.currentTarget.releasePointerCapture(e.pointerId);
  };

  if (!checklist || checklist.length === 0) return null;

  return (
    <div 
      ref={noteRef}
      className={`fixed z-50 w-[340px] flex flex-col overflow-hidden shadow-2xl transition-shadow ${isDragging ? 'shadow-brand-500/30' : 'shadow-black/60'} rounded-xl border border-yellow-500/30 backdrop-blur-xl bg-gradient-to-br from-[#1a1914]/90 to-[#2c2818]/90`}
      style={{ 
        left: `${position.x}px`, 
        top: `${position.y}px`,
        transform: isDragging ? 'scale(1.02)' : 'scale(1)',
        transition: 'transform 0.1s ease-out',
        // A subtle yellow tint overlay to give the sticky note feel while remaining dark mode
        boxShadow: '0 20px 40px -10px rgba(0,0,0,0.8), 0 0 20px 0px rgba(234, 179, 8, 0.1) inset'
      }}
    >
      {/* Draggable Header */}
      <div 
        className="px-4 py-3 bg-gradient-to-r from-yellow-600/20 to-yellow-900/40 border-b border-yellow-500/20 flex items-center justify-between cursor-move touch-none select-none"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        <div className="flex items-center space-x-2">
          <span className="text-yellow-400 text-lg drop-shadow-md">📌</span>
          <h3 className="text-sm font-bold text-yellow-100/90 uppercase tracking-widest drop-shadow-sm">Live Checklist</h3>
        </div>
        {onClose && (
          <button 
            onClick={onClose}
            className="close-btn w-6 h-6 rounded-full bg-black/20 hover:bg-red-500/40 text-white flex items-center justify-center transition-colors"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        )}
      </div>
      
      {/* Content Area */}
      <div className="p-4 overflow-y-auto max-h-[60vh] space-y-3 custom-scrollbar">
        {checklist.map((item: any, idx: number) => {
          const isCompleted = item.status === 'completed';
          const isFailed = item.status === 'failed';
          
          return (
            <div key={idx} className={`p-3 rounded-lg border ${
              isCompleted ? 'bg-green-500/10 border-green-500/30' :
              isFailed ? 'bg-red-500/10 border-red-500/30' :
              'bg-yellow-500/5 border-yellow-500/10'
            } shadow-inner transition-colors duration-300`}>
              <div className="flex items-start">
                <div className={`mt-0.5 mr-3 flex-shrink-0 font-bold ${
                  isCompleted ? 'text-green-400' :
                  isFailed ? 'text-red-400' :
                  'text-yellow-500/70'
                }`}>
                  {isCompleted ? '✓' : isFailed ? '✗' : '○'}
                </div>
                <div className="flex-1">
                  <div className={`text-sm font-medium ${isCompleted ? 'text-green-200 line-through opacity-70' : isFailed ? 'text-red-200' : 'text-yellow-100/90'} drop-shadow-sm`}>
                    {item.task}
                  </div>
                  {isFailed && item.reason && (
                    <div className="text-xs text-red-300/90 mt-2 font-mono bg-black/50 p-2 rounded-md shadow-inner border border-red-500/20">
                      {item.reason}
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      
      {/* Subdued footer texture */}
      <div className="h-6 bg-gradient-to-t from-black/20 to-transparent pointer-events-none"></div>
    </div>
  );
}
