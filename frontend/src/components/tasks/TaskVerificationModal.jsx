import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import { ShieldCheck, Calendar, User, Quote, AlertTriangle } from 'lucide-react';

export default function TaskVerificationModal({ isOpen, onClose, task, onSave }) {
  const [formData, setFormData] = useState({
    title: '',
    description: '',
    assigned_to_name: '',
    due_date: '',
    priority: 'medium',
    status: 'pending',
    is_confirmed: true,
  });
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');

  useEffect(() => {
    if (task) {
      setFormData({
        title: task.title || '',
        description: task.description || '',
        assigned_to_name: task.assigned_to_name || '',
        due_date: task.due_date ? String(task.due_date).slice(0, 10) : '',
        priority: task.priority || 'medium',
        status: task.status || 'pending',
        is_confirmed: task.is_confirmed !== undefined ? task.is_confirmed : true,
      });
      setSaveError('');
      setSaving(false);
    }
  }, [task]);

  if (!task) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaveError('');
    setSaving(true);
    try {
      await onSave({
        ...task,
        ...formData,
        due_date: formData.due_date && formData.due_date.trim() ? formData.due_date.trim() : null,
        is_confirmed: true, // Verification marks task as confirmed
      });
      onClose();
    } catch (err) {
      setSaveError(err?.message || 'Failed to save task verification. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Verify AI-Extracted Action Item"
      subtitle="Review and confirm commitments before finalizing them into the project tracker."
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {saveError && (
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-300">
            <AlertTriangle size={14} className="text-rose-400 shrink-0" />
            <span>{saveError}</span>
          </div>
        )}
        {/* Supporting Transcript Evidence Quote */}
        {task.quote_text && (
          <div className="p-3.5 rounded-xl bg-navy-950/80 border border-brand-purple/30 space-y-1.5">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-brand-glow">
              <Quote size={13} />
              <span>Transcript Evidence</span>
              {task.evidence_timestamp && (
                <span className="font-mono text-slate-400">
                  @ {Math.floor(task.evidence_timestamp / 60)}:{(task.evidence_timestamp % 60).toString().padStart(2, '0')}s
                </span>
              )}
            </div>
            <p className="text-xs text-slate-300 italic font-mono leading-relaxed">
              "{task.quote_text}"
            </p>
          </div>
        )}

        {/* Task Title */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            Task Title
          </label>
          <input
            type="text"
            required
            value={formData.title}
            onChange={(e) => setFormData({ ...formData, title: e.target.value })}
            className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
          />
        </div>

        {/* Description */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            Description
          </label>
          <textarea
            rows={2}
            value={formData.description}
            onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
          />
        </div>

        {/* Assignee & Deadline Row */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1 flex items-center gap-1">
              <User size={12} />
              <span>Assignee</span>
            </label>
            <input
              type="text"
              value={formData.assigned_to_name}
              onChange={(e) => setFormData({ ...formData, assigned_to_name: e.target.value })}
              placeholder="e.g. Rahul Sharma"
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1 flex items-center gap-1">
              <Calendar size={12} />
              <span>Deadline</span>
            </label>
            <input
              type="date"
              value={formData.due_date}
              onChange={(e) => setFormData({ ...formData, due_date: e.target.value })}
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            />
          </div>
        </div>

        {/* Priority & Status */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Priority
            </label>
            <select
              value={formData.priority}
              onChange={(e) => setFormData({ ...formData, priority: e.target.value })}
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Status Column
            </label>
            <select
              value={formData.status}
              onChange={(e) => setFormData({ ...formData, status: e.target.value })}
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            >
              <option value="pending">Pending</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
              <option value="blocked">Blocked</option>
            </select>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 pt-4 border-t border-navy-800">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-xs font-semibold text-slate-300 transition"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-xs font-semibold text-white shadow-glow-sm hover:shadow-glow-md disabled:opacity-50 transition active:scale-95"
          >
            <ShieldCheck size={15} />
            <span>{saving ? 'Saving...' : 'Confirm & Lock Task'}</span>
          </button>
        </div>
      </form>
    </Modal>
  );
}
