import React, { useState } from 'react';
import {
  CheckSquare,
  Clock,
  User,
  Calendar,
  AlertCircle,
  ShieldCheck,
  MoreVertical,
  ArrowRight
} from 'lucide-react';
import StatusBadge from '../components/common/StatusBadge';
import { taskService } from '../services/taskService';

const COLUMNS = [
  { id: 'pending', title: 'Pending', bg: 'border-amber-500/30' },
  { id: 'in_progress', title: 'In Progress', bg: 'border-sky-500/30' },
  { id: 'completed', title: 'Completed', bg: 'border-emerald-500/30' },
  { id: 'blocked', title: 'Blocked', bg: 'border-rose-500/30' },
];

export default function TaskBoardPage({ tasks = [], onTaskUpdate, onVerifyTask }) {
  const [draggedTaskId, setDraggedTaskId] = useState(null);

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
    if (!taskId) return;

    try {
      // Optimistic update
      const updated = await taskService.updateTask(taskId, { status: targetStatus });
      if (onTaskUpdate) {
        onTaskUpdate(taskId, { status: targetStatus });
      }
    } catch (err) {
      console.error('Failed to update task status:', err);
    } finally {
      setDraggedTaskId(null);
    }
  };

  const moveTaskDirect = async (taskId, newStatus) => {
    try {
      await taskService.updateTask(taskId, { status: newStatus });
      if (onTaskUpdate) {
        onTaskUpdate(taskId, { status: newStatus });
      }
    } catch (err) {
      console.error('Failed to move task:', err);
    }
  };

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Action Items Kanban Board
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Track commitments extracted from meeting transcripts. Drag cards between columns to update status.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-mono px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/20 text-slate-300">
            Total Tasks: {tasks.length}
          </span>
        </div>
      </div>

      {/* Kanban Columns Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {COLUMNS.map((col) => {
          const colTasks = tasks.filter((t) => t.status === col.id);
          return (
            <div
              key={col.id}
              onDragOver={handleDragOver}
              onDrop={(e) => handleDrop(e, col.id)}
              className={`rounded-2xl glass-panel p-4 flex flex-col min-h-[500px] border ${col.bg}`}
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
                  <div className="h-32 border border-dashed border-navy-800/80 rounded-xl flex items-center justify-center text-[11px] text-slate-600">
                    Drop tasks here
                  </div>
                ) : (
                  colTasks.map((task) => (
                    <div
                      key={task.id}
                      draggable
                      onDragStart={(e) => handleDragStart(e, task.id)}
                      className="p-4 rounded-xl bg-navy-900/90 border border-navy-800 hover:border-brand-purple/50 shadow-sm hover:shadow-glow-sm transition-all duration-200 cursor-grab active:cursor-grabbing space-y-3 group"
                    >
                      {/* Priority & Verification Badge */}
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] uppercase font-mono font-bold px-2 py-0.5 rounded bg-navy-800 text-brand-glow border border-brand-purple/30">
                          {task.priority || 'medium'}
                        </span>

                        {task.is_confirmed ? (
                          <span className="flex items-center gap-1 text-[10px] text-emerald-400 font-medium">
                            <ShieldCheck size={12} />
                            Verified
                          </span>
                        ) : (
                          <button
                            onClick={() => onVerifyTask && onVerifyTask(task)}
                            className="flex items-center gap-1 text-[10px] text-amber-300 bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 rounded-full font-medium hover:bg-amber-500/20 transition"
                          >
                            <AlertCircle size={11} />
                            Verify Task
                          </button>
                        )}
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

                      {/* Evidence Quote Preview */}
                      {task.quote_text && (
                        <div className="p-2 rounded bg-navy-950 border-l-2 border-brand-purple text-[10px] text-slate-400 italic font-mono line-clamp-2">
                          "{task.quote_text}"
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
                      <div className="flex items-center justify-between pt-1 border-t border-navy-850 text-[10px]">
                        <span className="text-slate-500">Move to:</span>
                        <div className="flex items-center gap-1">
                          {COLUMNS.filter((c) => c.id !== col.id).map((target) => (
                            <button
                              key={target.id}
                              onClick={() => moveTaskDirect(task.id, target.id)}
                              className="px-1.5 py-0.5 rounded bg-navy-850 hover:bg-navy-800 text-slate-400 hover:text-brand-glow transition text-[9px] uppercase font-mono"
                            >
                              {target.title.split(' ')[0]}
                            </button>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
