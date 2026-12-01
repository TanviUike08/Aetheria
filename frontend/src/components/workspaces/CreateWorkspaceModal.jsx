import React, { useState, useEffect } from 'react';
import { Layers, Plus, AlertTriangle } from 'lucide-react';
import Modal from '../common/Modal';

function toSlug(name) {
  return name
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s-]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
}

export default function CreateWorkspaceModal({ isOpen, onClose, onCreate }) {
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [slugEdited, setSlugEdited] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      setName('');
      setSlug('');
      setSlugEdited(false);
      setError('');
      setSubmitting(false);
    }
  }, [isOpen]);

  const handleNameChange = (value) => {
    setName(value);
    if (!slugEdited) {
      setSlug(toSlug(value));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanName = name.trim();
    const cleanSlug = toSlug(slug || cleanName);

    if (cleanName.length < 2) {
      setError('Workspace name must be at least 2 characters.');
      return;
    }
    if (cleanSlug.length < 2) {
      setError('Workspace slug must contain at least 2 alphanumeric characters.');
      return;
    }

    setSubmitting(true);
    setError('');
    try {
      await onCreate({ name: cleanName, slug: cleanSlug });
      onClose();
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to create workspace.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={() => !submitting && onClose()}
      title="Create New Workspace"
      subtitle="Establish an isolated multi-tenant workspace with dedicated meetings, decisions, and ChromaDB memory."
      maxWidth="max-w-md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-300">
            <AlertTriangle size={14} className="text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            Workspace Name *
          </label>
          <input
            type="text"
            required
            minLength={2}
            value={name}
            onChange={(e) => handleNameChange(e.target.value)}
            placeholder="e.g. Platform Architecture Team"
            className="w-full px-3.5 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            URL Slug *
          </label>
          <div className="flex items-center rounded-lg bg-navy-900 border border-navy-800 focus-within:border-brand-purple overflow-hidden">
            <span className="px-3 py-2 text-[11px] font-mono text-slate-500 bg-navy-950 border-r border-navy-800">
              <Layers size={12} className="inline mr-1 text-brand-glow" />
              ws/
            </span>
            <input
              type="text"
              required
              minLength={2}
              value={slug}
              onChange={(e) => {
                setSlugEdited(true);
                setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ''));
              }}
              placeholder="platform-architecture"
              className="flex-1 px-3 py-2 bg-transparent text-xs font-mono text-slate-100 placeholder-slate-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 pt-3 border-t border-navy-800">
          <button
            type="button"
            disabled={submitting}
            onClick={onClose}
            className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-xs font-semibold text-slate-300 transition disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-xs font-semibold text-white shadow-glow-sm disabled:opacity-50 transition"
          >
            <Plus size={14} />
            <span>{submitting ? 'Creating...' : 'Create Workspace'}</span>
          </button>
        </div>
      </form>
    </Modal>
  );
}
