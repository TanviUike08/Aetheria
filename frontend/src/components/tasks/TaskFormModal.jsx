import React, { useState } from 'react';
import Modal from '../common/Modal';
import { Calendar, User, Quote, AlertTriangle, CheckSquare } from 'lucide-react';
import { formatCitationTimestamp } from '../audio/audioPlayerUtils';

const PRIORITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
];

const STATUSES = [
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'completed', label: 'Completed' },
  { value: 'blocked', label: 'Blocked' },
  { value: 'cancelled', label: 'Cancelled' },
];

function extractErrorMessage(err, fallback) {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d?.msg || String(d)).join('; ');
  }
  if (err?.message) return err.message;
  return fallback;
}

function buildInitialFormData(isEdit, initialTask, fixedMeetingId, meetings) {
  const safeMeetings = Array.isArray(meetings) ? meetings : [];
  if (isEdit && initialTask) {
    return {
      meeting_id: initialTask.meeting_id || fixedMeetingId || '',
      title: initialTask.title || '',
      description: initialTask.description || '',
      assigned_to_name: initialTask.assigned_to_name || '',
      due_date: initialTask.due_date ? String(initialTask.due_date).slice(0, 10) : '',
      priority: initialTask.priority || 'medium',
      status: initialTask.status || 'pending',
      is_confirmed:
        initialTask.is_confirmed !== undefined ? Boolean(initialTask.is_confirmed) : true,
    };
  }
  const defaultMeetingId =
    fixedMeetingId || (safeMeetings.length > 0 ? safeMeetings[0].id : '');
  return {
    meeting_id: defaultMeetingId,
    title: '',
    description: '',
    assigned_to_name: '',
    due_date: '',
    priority: 'medium',
    status: 'pending',
    is_confirmed: true,
  };
}

function TaskFormModalBody({
  onClose,
  mode = 'create',
  initialTask = null,
  meetings = [],
  fixedMeetingId = null,
  onSubmit,
}) {
  const safeMeetings = Array.isArray(meetings) ? meetings : [];
  const isEdit = mode === 'edit' && Boolean(initialTask);

  const [formData, setFormData] = useState(() =>
    buildInitialFormData(isEdit, initialTask, fixedMeetingId, safeMeetings)
  );
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const noMeetingsAvailable = !isEdit && !fixedMeetingId && safeMeetings.length === 0;
  const resolvedMeetingTitle =
    initialTask?.meeting_title ||
    safeMeetings.find((m) => String(m.id) === String(formData.meeting_id))?.title ||
    'Selected Meeting';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    const trimmedTitle = formData.title.trim();
    if (trimmedTitle.length < 2) {
      setFormError('Action item title must be at least 2 characters.');
      return;
    }
    if (trimmedTitle.length > 255) {
      setFormError('Action item title must be at most 255 characters.');
      return;
    }
    if (!isEdit && !formData.meeting_id) {
      setFormError('Please select a meeting for this action item.');
      return;
    }

    const commonPayload = {
      title: trimmedTitle,
      description: formData.description.trim() || null,
      assigned_to_name: formData.assigned_to_name.trim() || null,
      due_date: formData.due_date && formData.due_date.trim() ? formData.due_date.trim() : null,
      priority: formData.priority,
      status: formData.status,
      is_confirmed: Boolean(formData.is_confirmed),
    };

    const payload = isEdit
      ? commonPayload
      : { meeting_id: formData.meeting_id, ...commonPayload };

    setSaving(true);
    try {
      await onSubmit(payload);
      onClose();
    } catch (err) {
      setFormError(
        extractErrorMessage(
          err,
          isEdit ? 'Failed to update action item.' : 'Failed to create action item.'
        )
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
        {formError && (
          <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 flex items-start gap-2 text-xs text-rose-300">
            <AlertTriangle size={14} className="shrink-0 mt-0.5" />
            <span>{formError}</span>
          </div>
        )}

        {noMeetingsAvailable && (
          <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs text-amber-200 leading-relaxed">
            Action items require a meeting in this workspace. Upload or create a meeting first before creating tasks.
          </div>
        )}

        {isEdit && initialTask?.quote_text && (
          <div className="p-3 rounded-lg bg-navy-950 border-l-2 border-brand-purple text-xs">
            <div className="flex items-center justify-between gap-2 text-brand-glow font-semibold mb-1">
              <span className="flex items-center gap-1.5">
                <Quote size={12} />
                Preserved AI Transcript Evidence
              </span>
              {initialTask.evidence_timestamp !== null &&
                initialTask.evidence_timestamp !== undefined && (
                  <span className="font-mono text-[10px] text-slate-400">
                    @ {formatCitationTimestamp(initialTask.evidence_timestamp)}
                  </span>
                )}
            </div>
            <p className="text-slate-300 italic font-mono leading-relaxed">
              &ldquo;{initialTask.quote_text}&rdquo;
            </p>
          </div>
        )}

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Associated Meeting {!isEdit && <span className="text-rose-400">*</span>}
          </label>
          {isEdit || fixedMeetingId ? (
            <div className="w-full px-3 py-2 rounded-lg bg-navy-950/70 border border-navy-800 text-xs text-slate-200">
              {resolvedMeetingTitle}
            </div>
          ) : (
            <select
              value={formData.meeting_id || (safeMeetings[0]?.id ?? '')}
              onChange={(e) => setFormData({ ...formData, meeting_id: e.target.value })}
              disabled={safeMeetings.length === 0 || saving}
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white focus:border-brand-purple focus:outline-none disabled:opacity-50"
              required
            >
              {safeMeetings.length === 0 ? (
                <option value="">No meetings available in workspace</option>
              ) : (
                safeMeetings.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title || 'Untitled Meeting'}
                  </option>
                ))
              )}
            </select>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Action Item Title <span className="text-rose-400">*</span>
          </label>
          <input
            type="text"
            value={formData.title}
            onChange={(e) => setFormData({ ...formData, title: e.target.value })}
            placeholder="e.g., Finalize API security checklist"
            maxLength={255}
            disabled={saving}
            className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white focus:border-brand-purple focus:outline-none"
            required
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Description / Details
          </label>
          <textarea
            rows={2}
            value={formData.description}
            onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            placeholder="Optional context or acceptance criteria..."
            maxLength={5000}
            disabled={saving}
            className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-slate-200 focus:border-brand-purple focus:outline-none resize-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="flex items-center gap-1 text-xs font-medium text-slate-300 mb-1">
              <User size={12} className="text-slate-400" />
              Assigned To
            </label>
            <input
              type="text"
              value={formData.assigned_to_name}
              onChange={(e) => setFormData({ ...formData, assigned_to_name: e.target.value })}
              placeholder="Assignee name"
              maxLength={255}
              disabled={saving}
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white focus:border-brand-purple focus:outline-none"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="flex items-center gap-1 text-xs font-medium text-slate-300">
                <Calendar size={12} className="text-slate-400" />
                Due Date
              </label>
              {formData.due_date && (
                <button
                  type="button"
                  onClick={() => setFormData({ ...formData, due_date: '' })}
                  className="text-[10px] text-slate-400 hover:text-slate-200 underline"
                >
                  Clear
                </button>
              )}
            </div>
            <input
              type="date"
              value={formData.due_date}
              onChange={(e) => setFormData({ ...formData, due_date: e.target.value })}
              disabled={saving}
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white focus:border-brand-purple focus:outline-none font-mono"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Priority
            </label>
            <select
              value={formData.priority}
              onChange={(e) => setFormData({ ...formData, priority: e.target.value })}
              disabled={saving}
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white focus:border-brand-purple focus:outline-none"
            >
              {PRIORITIES.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Status
            </label>
            <select
              value={formData.status}
              onChange={(e) => setFormData({ ...formData, status: e.target.value })}
              disabled={saving}
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white focus:border-brand-purple focus:outline-none"
            >
              {STATUSES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <label className="flex items-center gap-2 pt-1 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={formData.is_confirmed}
            onChange={(e) => setFormData({ ...formData, is_confirmed: e.target.checked })}
            disabled={saving}
            className="w-4 h-4 rounded border-navy-700 bg-navy-950 text-brand-purple focus:ring-brand-purple"
          />
          <span className="text-xs text-slate-300">
            Mark as confirmed commitment
          </span>
        </label>

        <div className="flex items-center justify-end gap-2 pt-3 border-t border-navy-800">
          <button
            type="button"
            onClick={() => !saving && onClose()}
            disabled={saving}
            className="px-4 py-2 rounded-lg bg-navy-850 hover:bg-navy-800 text-xs text-slate-300 transition disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving || noMeetingsAvailable}
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-brand-purple hover:bg-brand-violet text-xs font-semibold text-white shadow-glow-sm transition disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <CheckSquare size={14} />
            <span>
              {saving
                ? 'Saving...'
                : isEdit
                ? 'Save Changes'
                : 'Create Action Item'}
            </span>
          </button>
        </div>
      </form>
  );
}

export default function TaskFormModal({
  isOpen,
  onClose,
  mode = 'create',
  initialTask = null,
  meetings = [],
  fixedMeetingId = null,
  onSubmit,
}) {
  const isEdit = mode === 'edit' && Boolean(initialTask);
  const modalKey = `${mode}-${initialTask?.id || 'new'}-${fixedMeetingId || 'ws'}-${isOpen ? 'open' : 'closed'}`;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={isEdit ? 'Edit Action Item' : 'New Action Item'}
      subtitle={
        isEdit
          ? 'Update title, owner, due date, priority, or status while preserving transcript evidence.'
          : 'Create a workspace action item linked to an existing meeting.'
      }
      maxWidth="max-w-lg"
    >
      {isOpen && (
        <TaskFormModalBody
          key={modalKey}
          onClose={onClose}
          mode={mode}
          initialTask={initialTask}
          meetings={meetings}
          fixedMeetingId={fixedMeetingId}
          onSubmit={onSubmit}
        />
      )}
    </Modal>
  );
}
