import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  User,
  Calendar,
  AlertCircle,
  ShieldCheck,
  Plus,
  Search,
  Edit3,
  Trash2,
  X,
  AlertTriangle,
  CheckCircle2,
  Ban,
  Video,
  RotateCcw,
} from 'lucide-react';
import StatusBadge from '../components/common/StatusBadge';
import Modal from '../components/common/Modal';
import TaskFormModal from '../components/tasks/TaskFormModal';
import { taskService } from '../services/taskService';

const COLUMNS = [
  { id: 'pending', title: 'Pending', bg: 'border-amber-500/30' },
  { id: 'in_progress', title: 'In Progress', bg: 'border-sky-500/30' },
  { id: 'completed', title: 'Completed', bg: 'border-emerald-500/30' },
  { id: 'blocked', title: 'Blocked', bg: 'border-rose-500/30' },
];

function extractTaskError(err, fallback) {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d?.msg || String(d)).join('; ');
  }
  return err?.message || fallback;
}

export default function TaskBoardPage({
  tasks = [],
  meetings = [],
  onTaskUpdate,
  onVerifyTask,
  onCreateTask,
  onUpdateTask,
  onDeleteTask,
}) {
  const navigate = useNavigate();
  const safeMeetings = useMemo(
    () => (Array.isArray(meetings) ? meetings : []),
    [meetings]
  );
  const [draggedTaskId, setDraggedTaskId] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [priorityFilter, setPriorityFilter] = useState('all');
  const [meetingFilter, setMeetingFilter] = useState('all');

  const [formModalState, setFormModalState] = useState({
    open: false,
    mode: 'create',
    task: null,
  });
  const [confirmDeleteTask, setConfirmDeleteTask] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState('');
  const [feedback, setFeedback] = useState(null); // { type: 'success' | 'error', message: string }

  const meetingTitleMap = useMemo(() => {
    const map = new Map();
    safeMeetings.forEach((m) => {
      if (m?.id) map.set(String(m.id), m.title || 'Untitled Meeting');
    });
    tasks.forEach((t) => {
      if (t?.meeting_id && !map.has(String(t.meeting_id))) {
        map.set(String(t.meeting_id), t.meeting_title || 'Linked Meeting');
      }
    });
    return map;
  }, [safeMeetings, tasks]);

  const meetingOptions = useMemo(() => {
    return Array.from(meetingTitleMap.entries()).map(([id, title]) => ({
      id,
      title,
    }));
  }, [meetingTitleMap]);

  const filteredTasks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return tasks.filter((task) => {
      if (statusFilter !== 'all' && task.status !== statusFilter) return false;
      if (priorityFilter !== 'all' && (task.priority || 'medium') !== priorityFilter) {
        return false;
      }
      if (meetingFilter !== 'all' && String(task.meeting_id) !== String(meetingFilter)) {
        return false;
      }
      if (!q) return true;
      const meetingTitle =
        task.meeting_title || meetingTitleMap.get(String(task.meeting_id)) || '';
      const haystack = [
        task.title,
        task.description,
        task.assigned_to_name,
        task.quote_text,
        meetingTitle,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [tasks, searchQuery, statusFilter, priorityFilter, meetingFilter, meetingTitleMap]);

  const cancelledTasks = useMemo(
    () => filteredTasks.filter((t) => t.status === 'cancelled'),
    [filteredTasks]
  );

  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    statusFilter !== 'all' ||
    priorityFilter !== 'all' ||
    meetingFilter !== 'all';

  const resetFilters = () => {
    setSearchQuery('');
    setStatusFilter('all');
    setPriorityFilter('all');
    setMeetingFilter('all');
  };

  const handleSaveTaskModal = async (payload) => {
    if (formModalState.mode === 'edit' && formModalState.task) {
      const targetId = formModalState.task.id;
      if (onUpdateTask) {
        await onUpdateTask(targetId, payload);
      } else {
        const updated = await taskService.updateTask(targetId, payload);
        if (onTaskUpdate) onTaskUpdate(targetId, updated || payload);
      }
      setFeedback({ type: 'success', message: 'Action item updated successfully.' });
    } else {
      if (onCreateTask) {
        await onCreateTask(payload);
      } else {
        await taskService.createTask(payload);
      }
      setFeedback({ type: 'success', message: 'Action item created successfully.' });
    }
  };

  const handleDeleteConfirm = async () => {
    if (!confirmDeleteTask) return;
    setDeleting(true);
    setDeleteError('');
    try {
      if (onDeleteTask) {
        await onDeleteTask(confirmDeleteTask.id);
      } else {
        await taskService.deleteTask(confirmDeleteTask.id);
      }
      setFeedback({
        type: 'success',
        message: `Deleted "${confirmDeleteTask.title}".`,
      });
      setConfirmDeleteTask(null);
    } catch (err) {
      setDeleteError(extractTaskError(err, 'Failed to delete action item.'));
    } finally {
      setDeleting(false);
    }
  };

  const updateTaskStatus = async (taskId, targetStatus) => {
    try {
      if (onUpdateTask) {
        await onUpdateTask(taskId, { status: targetStatus });
      } else {
        const updated = await taskService.updateTask(taskId, { status: targetStatus });
        if (onTaskUpdate) {
          onTaskUpdate(taskId, updated || { status: targetStatus });
        }
      }
      setFeedback({
        type: 'success',
        message: `Moved action item to ${targetStatus.replace('_', ' ')}.`,
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        message: extractTaskError(err, 'Failed to update task status.'),
      });
    }
  };

  const handleDragStart = (e, taskId) => {
    setDraggedTaskId(taskId);
    e.dataTransfer.setData('text/plain', taskId);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  const handleDrop = async (e, targetStatus) => {
    e.preventDefault();
    const taskId = e.dataTransfer.getData('text/plain') || draggedTaskId;
    setDraggedTaskId(null);
    if (!taskId) return;
    const current = tasks.find((t) => t.id === taskId);
    if (current && current.status === targetStatus) return;
    await updateTaskStatus(taskId, targetStatus);
  };

  const moveTaskDirect = async (taskId, newStatus) => {
    await updateTaskStatus(taskId, newStatus);
  };

  const noMeetingsAvailable = safeMeetings.length === 0;

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Action Items Kanban Board
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Create, track, edit, filter, and verify commitments across workspace meetings.
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <span className="text-xs font-mono px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/20 text-slate-300">
            Showing {filteredTasks.length} of {tasks.length}
          </span>
          <button
            type="button"
            disabled={noMeetingsAvailable}
            onClick={() =>
              setFormModalState({ open: true, mode: 'create', task: null })
            }
            title={
              noMeetingsAvailable
                ? 'Upload or create a meeting first before creating an action item.'
                : 'Create a new action item'
            }
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-brand-purple hover:bg-brand-violet text-xs font-semibold text-white shadow-glow-sm transition disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Plus size={14} />
            <span>New Action Item</span>
          </button>
        </div>
      </div>

      {/* Missing Meeting Guidance Banner */}
      {noMeetingsAvailable && (
        <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-amber-200">
          <span>
            Manual action items must belong to a meeting in this workspace. Upload a meeting first to create tasks.
          </span>
          <button
            type="button"
            onClick={() => navigate('/meetings/upload')}
            className="px-3 py-1.5 rounded-lg bg-navy-900 border border-amber-500/40 text-amber-200 hover:bg-navy-800 transition shrink-0 font-medium"
          >
            Upload Meeting
          </button>
        </div>
      )}

      {/* Operation Feedback Banner */}
      {feedback && (
        <div
          className={`p-3 rounded-xl border flex items-center justify-between gap-3 text-xs ${feedback.type === 'error'
            ? 'bg-rose-500/10 border-rose-500/30 text-rose-200'
            : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
            }`}
        >
          <span className="flex items-center gap-2">
            {feedback.type === 'error' ? (
              <AlertTriangle size={14} className="shrink-0" />
            ) : (
              <CheckCircle2 size={14} className="shrink-0" />
            )}
            <span>{feedback.message}</span>
          </span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="p-1 rounded hover:bg-white/10 transition"
            aria-label="Dismiss notification"
          >
            <X size={13} />
          </button>
        </div>
      )}

      {/* Search & Filter Toolbar */}
      <div className="glass-panel rounded-2xl p-4 border border-navy-800 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-center">
        <div className="relative lg:col-span-2">
          <Search
            size={14}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
          />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search title, assignee, meeting, quote..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-navy-950 border border-navy-800 text-xs text-white placeholder-slate-500 focus:border-brand-purple focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-full px-3 py-2 rounded-xl bg-navy-950 border border-navy-800 text-xs text-slate-200 focus:border-brand-purple focus:outline-none"
        >
          <option value="all">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="blocked">Blocked</option>
          <option value="cancelled">Cancelled</option>
        </select>

        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="w-full px-3 py-2 rounded-xl bg-navy-950 border border-navy-800 text-xs text-slate-200 focus:border-brand-purple focus:outline-none"
        >
          <option value="all">All Priorities</option>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
          <option value="urgent">Urgent</option>
        </select>

        <div className="flex items-center gap-2">
          <select
            aria-label="Filter by meeting"
            value={meetingFilter}
            onChange={(e) => setMeetingFilter(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-navy-950 border border-navy-800 text-xs text-slate-200 focus:border-brand-purple focus:outline-none"
          >
            <option value="all">All Meetings</option>
            {meetingOptions.map((m) => (
              <option key={m.id} value={m.id}>
                {m.title}
              </option>
            ))}
          </select>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetFilters}
              title="Clear filters"
              className="px-2.5 py-2 rounded-xl bg-navy-900 border border-navy-700 hover:border-brand-purple/50 text-xs text-slate-300 transition shrink-0"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      {/* Kanban Columns Grid (hidden only when explicitly isolating Cancelled status) */}
      {statusFilter !== 'cancelled' && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {COLUMNS.map((col) => {
            const colTasks = filteredTasks.filter((t) => t.status === col.id);
            return (
              <div
                key={col.id}
                onDragOver={handleDragOver}
                onDrop={(e) => handleDrop(e, col.id)}
                className={`rounded-2xl glass-panel p-4 flex flex-col min-h-[460px] border ${col.bg}`}
              >
                {/* Column Header */}
                <div className="flex items-center justify-between mb-4 pb-2 border-b border-navy-800">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-200">
                    {col.title}
                  </span>
                  <span className="w-5 h-5 rounded-full bg-navy-900 border border-navy-700 text-[11px] font-mono font-bold text-slate-300 flex items-center justify-center">
                    {colTasks.length}
                  </span>
                </div>

                {/* Task Cards Dropzone */}
                <div className="space-y-3 flex-1 overflow-y-auto pr-0.5">
                  {colTasks.length === 0 ? (
                    <div className="h-32 border border-dashed border-navy-800/80 rounded-xl flex items-center justify-center text-[11px] text-slate-600 text-center px-3">
                      {hasActiveFilters ? 'No matching tasks' : 'Drop tasks here'}
                    </div>
                  ) : (
                    colTasks.map((task) => {
                      const meetingLabel =
                        task.meeting_title ||
                        meetingTitleMap.get(String(task.meeting_id));
                      return (
                        <div
                          key={task.id}
                          draggable
                          onDragStart={(e) => handleDragStart(e, task.id)}
                          className="p-4 rounded-xl bg-navy-900/90 border border-navy-800 hover:border-brand-purple/50 shadow-sm hover:shadow-glow-sm transition-all duration-200 cursor-grab active:cursor-grabbing space-y-3 group"
                        >
                          {/* Priority, Verification & Actions Row */}
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[10px] uppercase font-mono font-bold px-2 py-0.5 rounded bg-navy-800 text-brand-glow border border-brand-purple/30">
                              {task.priority || 'medium'}
                            </span>

                            <div className="flex items-center gap-1.5">
                              {task.is_confirmed ? (
                                <span className="flex items-center gap-1 text-[10px] text-emerald-400 font-medium">
                                  <ShieldCheck size={12} />
                                  Verified
                                </span>
                              ) : (
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    if (onVerifyTask) onVerifyTask(task);
                                  }}
                                  className="flex items-center gap-1 text-[10px] text-amber-300 bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 rounded-full font-medium hover:bg-amber-500/20 transition"
                                >
                                  <AlertCircle size={11} />
                                  Verify Task
                                </button>
                              )}

                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setFormModalState({
                                    open: true,
                                    mode: 'edit',
                                    task,
                                  });
                                }}
                                title="Edit action item"
                                aria-label={`Edit ${task.title}`}
                                className="p-1 rounded-md bg-navy-850 hover:bg-navy-800 text-slate-400 hover:text-white transition"
                              >
                                <Edit3 size={12} />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setDeleteError('');
                                  setConfirmDeleteTask(task);
                                }}
                                title="Delete action item"
                                aria-label={`Delete ${task.title}`}
                                className="p-1 rounded-md bg-navy-850 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 transition"
                              >
                                <Trash2 size={12} />
                              </button>
                            </div>
                          </div>

                          {/* Title & Description */}
                          <div>
                            <h4 className="text-xs font-bold text-white group-hover:text-brand-glow transition leading-snug">
                              {task.title}
                            </h4>
                            {task.description && (
                              <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">
                                {task.description}
                              </p>
                            )}
                          </div>

                          {/* Linked Meeting Pill */}
                          {meetingLabel && (
                            <div className="flex items-center gap-1.5 text-[10px] text-slate-400">
                              <Video size={11} className="text-brand-purple shrink-0" />
                              <span className="truncate">{meetingLabel}</span>
                            </div>
                          )}

                          {/* Evidence Quote Preview */}
                          {task.quote_text && (
                            <div className="p-2 rounded bg-navy-950 border-l-2 border-brand-purple text-[10px] text-slate-400 italic font-mono line-clamp-2">
                              &ldquo;{task.quote_text}&rdquo;
                            </div>
                          )}

                          {/* Assignee & Due Date Row */}
                          <div className="flex items-center justify-between text-[11px] text-slate-400 pt-2 border-t border-navy-800/80">
                            <span className="flex items-center gap-1">
                              <User size={12} className="text-slate-500" />
                              <span className="text-slate-200 font-medium truncate max-w-[90px]">
                                {task.assigned_to_name || 'Unassigned'}
                              </span>
                            </span>

                            <span className="flex items-center gap-1 font-mono text-[10px]">
                              <Calendar size={11} className="text-slate-500" />
                              <span>{task.due_date || 'No Date'}</span>
                            </span>
                          </div>

                          {/* Quick Column Shift (Accessible Buttons) */}
                          <div className="flex items-center justify-between gap-1 pt-1 border-t border-navy-850 text-[10px] flex-wrap">
                            <span className="text-slate-500">Move to:</span>
                            <div className="flex items-center gap-1 flex-wrap">
                              {COLUMNS.filter((c) => c.id !== col.id).map((target) => (
                                <button
                                  key={target.id}
                                  type="button"
                                  onClick={() => moveTaskDirect(task.id, target.id)}
                                  className="px-1.5 py-0.5 rounded bg-navy-850 hover:bg-navy-800 text-slate-400 hover:text-brand-glow transition text-[9px] uppercase font-mono"
                                >
                                  {target.title.split(' ')[0]}
                                </button>
                              ))}
                              <button
                                type="button"
                                onClick={() => moveTaskDirect(task.id, 'cancelled')}
                                className="px-1.5 py-0.5 rounded bg-navy-850 hover:bg-slate-700/40 text-slate-500 hover:text-slate-300 transition text-[9px] uppercase font-mono"
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Cancelled Action Items Section */}
      {(statusFilter === 'cancelled' || cancelledTasks.length > 0) && (
        <div className="glass-panel rounded-2xl p-5 border border-slate-700/40 space-y-4">
          <div className="flex items-center justify-between border-b border-navy-800 pb-3">
            <div className="flex items-center gap-2">
              <Ban size={15} className="text-slate-400" />
              <h2 className="text-sm font-bold text-slate-200">
                Cancelled Action Items
              </h2>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-navy-900 border border-navy-700 text-slate-400">
                {cancelledTasks.length}
              </span>
            </div>
            <span className="text-[11px] text-slate-500">
              Cancelled commitments stay archived here and can be restored or deleted.
            </span>
          </div>

          {cancelledTasks.length === 0 ? (
            <div className="py-8 text-center text-xs text-slate-500">
              No cancelled action items match the current filters.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {cancelledTasks.map((task) => {
                const meetingLabel =
                  task.meeting_title ||
                  meetingTitleMap.get(String(task.meeting_id));
                return (
                  <div
                    key={task.id}
                    className="p-4 rounded-xl bg-navy-900/70 border border-navy-800 space-y-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge status={task.status} />
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => moveTaskDirect(task.id, 'pending')}
                          title="Restore to Pending"
                          className="flex items-center gap-1 px-2 py-1 rounded-md bg-navy-850 hover:bg-navy-800 text-[10px] text-slate-300 hover:text-white transition"
                        >
                          <RotateCcw size={11} />
                          <span>Restore</span>
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            setFormModalState({ open: true, mode: 'edit', task })
                          }
                          title="Edit action item"
                          className="p-1 rounded-md bg-navy-850 hover:bg-navy-800 text-slate-400 hover:text-white transition"
                        >
                          <Edit3 size={12} />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setDeleteError('');
                            setConfirmDeleteTask(task);
                          }}
                          title="Delete action item"
                          className="p-1 rounded-md bg-navy-850 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 transition"
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>
                    </div>

                    <h4 className="text-xs font-semibold text-slate-200 line-through decoration-slate-500">
                      {task.title}
                    </h4>
                    {task.description && (
                      <p className="text-[11px] text-slate-400 line-clamp-2">
                        {task.description}
                      </p>
                    )}
                    {meetingLabel && (
                      <div className="flex items-center gap-1 text-[10px] text-slate-500">
                        <Video size={11} />
                        <span className="truncate">{meetingLabel}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Reusable Create / Edit Action Item Modal */}
      <TaskFormModal
        isOpen={formModalState.open}
        onClose={() =>
          setFormModalState({ open: false, mode: 'create', task: null })
        }
        mode={formModalState.mode}
        initialTask={formModalState.task}
        meetings={safeMeetings}
        onSubmit={handleSaveTaskModal}
      />

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(confirmDeleteTask)}
        onClose={() => !deleting && setConfirmDeleteTask(null)}
        title="Delete Action Item"
        subtitle="Remove this commitment permanently from the workspace tracker."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-200 leading-relaxed">
            Are you sure you want to delete{' '}
            <span className="font-semibold text-white">
              {confirmDeleteTask?.title || 'this action item'}
            </span>
            ? This action cannot be undone.
          </div>

          {deleteError && (
            <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-xs text-rose-300">
              {deleteError}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-navy-800">
            <button
              type="button"
              onClick={() => setConfirmDeleteTask(null)}
              disabled={deleting}
              className="px-4 py-2 rounded-lg bg-navy-850 hover:bg-navy-800 text-xs text-slate-300 transition disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleDeleteConfirm}
              disabled={deleting}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-xs font-semibold text-white transition disabled:opacity-50"
            >
              <Trash2 size={13} />
              <span>{deleting ? 'Deleting...' : 'Delete Action Item'}</span>
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
