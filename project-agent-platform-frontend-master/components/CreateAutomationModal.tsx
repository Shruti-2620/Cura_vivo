import React, { useState } from 'react';

interface CreateAutomationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: { title: string; description: string; cron_expression: string; timezone: string }) => void;
  loading: boolean;
}

export default function CreateAutomationModal({ isOpen, onClose, onSubmit, loading }: CreateAutomationModalProps) {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [scheduleType, setScheduleType] = useState('*/5 * * * *');
  const [customCron, setCustomCron] = useState('');

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    let finalCron = scheduleType;
    if (scheduleType === 'custom') {
      finalCron = customCron;
    }
    
    onSubmit({
      title,
      description,
      cron_expression: finalCron,
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="bg-[var(--surface-elevated)] border border-white/10 rounded-xl p-8 max-w-lg w-full animate-fade-in relative">
        <button onClick={onClose} className="absolute top-4 right-4 text-[var(--muted)] hover:text-white transition-colors cursor-pointer">
          <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12"></path></svg>
        </button>
        
        <h2 className="text-xl font-semibold text-[var(--foreground)] mb-6">New automation</h2>
        
        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-sm font-medium text-gray-400 mb-1">Title</label>
            <input 
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-brand-500 transition-colors"
              placeholder="e.g. Monitor my inbox for action items"
            />
          </div>
          
          <div>
            <label className="block text-sm font-medium text-gray-400 mb-1">Agent Instructions</label>
            <textarea 
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-brand-500 transition-colors h-24 resize-none"
              placeholder="Fetch unread emails, extract tasks, and update my calendar autonomously..."
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-400 mb-1">Frequency</label>
            <select 
              value={scheduleType}
              onChange={(e) => setScheduleType(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-brand-500 transition-colors appearance-none"
            >
              <option value="* * * * *">Every Minute (Debugging)</option>
              <option value="*/5 * * * *">Every 5 Minutes</option>
              <option value="0 * * * *">Every Hour</option>
              <option value="0 8 * * *">Every Morning at 8:00 AM</option>
              <option value="0 18 * * *">Every Evening at 6:00 PM</option>
              <option value="custom">Custom Cron Expression...</option>
            </select>
          </div>

          {scheduleType === 'custom' && (
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-1">Custom Cron</label>
              <input 
                required
                value={customCron}
                onChange={(e) => setCustomCron(e.target.value)}
                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-brand-500 transition-colors font-mono"
                placeholder="0 12 * * 1-5"
              />
              <p className="text-xs text-gray-500 mt-1">Format: Minute Hour Day Month Weekday</p>
            </div>
          )}

          <div className="flex justify-end pt-4 space-x-3">
            <button 
              type="button" 
              onClick={onClose}
              className="px-6 py-3 rounded-xl font-medium text-gray-300 hover:text-white hover:bg-white/5 transition-colors"
            >
              Cancel
            </button>
            <button 
              type="submit" 
              disabled={loading}
              className="glass-button py-3 px-6 disabled:opacity-50"
            >
              {loading ? "Creating…" : "Create automation"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
