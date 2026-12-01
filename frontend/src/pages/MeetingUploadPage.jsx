import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Upload,
  FileAudio,
  FileVideo,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  ArrowRight,
  HardDrive
} from 'lucide-react';
import { meetingService } from '../services/meetingService';

const ALLOWED_EXTENSIONS = ['.mp3', '.wav', '.m4a', '.aac', '.mp4', '.webm', '.mov'];
const MAX_FILE_SIZE_BYTES = 250 * 1024 * 1024; // 250MB

export default function MeetingUploadPage({ activeWorkspace, onUploadSuccess }) {
  const navigate = useNavigate();
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [status, setStatus] = useState('idle'); // idle | uploading | processing | success | error
  const [errorMessage, setErrorMessage] = useState('');
  const [processingStage, setProcessingStage] = useState('Uploading recording...');
  const fileInputRef = useRef(null);
  const pollIntervalRef = useRef(null);

  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, []);

  const validateFile = (selectedFile) => {
    if (!selectedFile) return false;
    const name = selectedFile.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext));

    if (!hasValidExt) {
      setErrorMessage(
        `Invalid file type. Supported formats: ${ALLOWED_EXTENSIONS.join(', ')}`
      );
      setStatus('error');
      return false;
    }

    if (selectedFile.size > MAX_FILE_SIZE_BYTES) {
      setErrorMessage('File size exceeds the 250MB maximum limit.');
      setStatus('error');
      return false;
    }

    setErrorMessage('');
    setStatus('idle');
    return true;
  };

  const handleFileDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const droppedFile = e.dataTransfer.files[0];
      if (validateFile(droppedFile)) {
        setFile(droppedFile);
        if (!title) {
          setTitle(droppedFile.name.replace(/\.[^/.]+$/, '').replace(/_/g, ' '));
        }
      }
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      const selectedFile = e.target.files[0];
      if (validateFile(selectedFile)) {
        setFile(selectedFile);
        if (!title) {
          setTitle(selectedFile.name.replace(/\.[^/.]+$/, '').replace(/_/g, ' '));
        }
      }
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file || !title.trim()) return;

    if (!activeWorkspace?.id) {
      setStatus('error');
      setErrorMessage('Please select an active workspace before uploading a meeting recording.');
      return;
    }

    setStatus('uploading');
    setUploadProgress(10);
    setProcessingStage('Uploading recording to secure Supabase Storage...');

    try {
      const formData = new FormData();
      formData.append('title', title);
      formData.append('file', file);
      formData.append('workspace_id', activeWorkspace.id);
      if (description.trim()) {
        formData.append('description', description.trim());
      }

      const result = await meetingService.uploadMeeting(formData, (percent) => {
        setUploadProgress(percent);
      });

      setStatus('processing');
      setProcessingStage('Uploaded to storage. Whisper speech-to-text transcribing audio...');
      setUploadProgress(40);

      const meetingId = result?.meeting?.id;
      if (!meetingId) {
        setStatus('success');
        setProcessingStage('Meeting uploaded and queued for processing.');
        if (onUploadSuccess && result.meeting) {
          onUploadSuccess(result.meeting);
        } else {
          setTimeout(() => navigate('/meetings'), 1200);
        }
        return;
      }

      // Poll every 2 seconds until status is Completed or Failed
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
      pollIntervalRef.current = setInterval(async () => {
        try {
          const detail = await meetingService.getMeetingDetail(meetingId);
          const currentStatus = detail?.status;
          const job = detail?.processing_job;

          if (job?.status_message) {
            setProcessingStage(job.status_message);
          }
          if (job?.progress_percent) {
            setUploadProgress(job.progress_percent);
          }

          if (currentStatus === 'completed') {
            if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
            setStatus('success');
            setProcessingStage('Meeting transcribed, analyzed with Gemini, and indexed in ChromaDB successfully!');
            setUploadProgress(100);
            if (onUploadSuccess) {
              setTimeout(() => onUploadSuccess(detail), 1200);
            } else {
              setTimeout(() => navigate(`/meetings/${meetingId}`), 1200);
            }
          } else if (currentStatus === 'failed') {
            if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
            setStatus('error');
            setErrorMessage(job?.status_message || job?.error_details || detail?.error_message || 'Meeting processing failed during transcription or analysis.');
          }
        } catch (pollErr) {
          console.warn('Error polling meeting detail:', pollErr);
        }
      }, 2000);
    } catch (err) {
      setStatus('error');
      setErrorMessage(err?.response?.data?.detail || err.message || 'Meeting upload failed.');
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8 animate-fadeIn">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">
          Upload Meeting Recording
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Upload audio or video files to trigger Whisper speech-to-text, Gemini NLP analysis, and cross-meeting memory indexing.
        </p>
      </div>

      {/* Main Upload Card */}
      <form onSubmit={handleSubmit} className="glass-panel rounded-2xl p-6 lg:p-8 space-y-6">
        {/* Drag and Drop Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleFileDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all duration-300 relative overflow-hidden ${
            isDragging
              ? 'border-brand-glow bg-brand-violet/10 shadow-glow-sm'
              : file
              ? 'border-emerald-500/50 bg-emerald-500/5'
              : 'border-navy-800 hover:border-brand-purple/40 bg-navy-900/40 hover:bg-navy-900/70'
          }`}
        >
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileSelect}
            accept={ALLOWED_EXTENSIONS.join(',')}
            className="hidden"
          />

          <div className="flex flex-col items-center justify-center gap-3">
            <div className="w-14 h-14 rounded-2xl bg-navy-800 border border-brand-purple/30 flex items-center justify-center text-brand-glow shadow-glow-sm">
              {file && file.type.includes('video') ? (
                <FileVideo size={28} />
              ) : (
                <FileAudio size={28} />
              )}
            </div>

            {file ? (
              <div>
                <span className="text-sm font-bold text-white block">
                  {file.name}
                </span>
                <span className="text-xs font-mono text-emerald-400 mt-0.5 block">
                  {(file.size / (1024 * 1024)).toFixed(2)} MB • Ready for ingestion
                </span>
              </div>
            ) : (
              <div>
                <span className="text-sm font-semibold text-slate-200 block">
                  Click to select or drag and drop recording here
                </span>
                <span className="text-xs text-slate-400 mt-1 block">
                  Supported formats: MP3, WAV, M4A, AAC, MP4, WebM (up to 250MB)
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Meeting Metadata */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              Meeting Title *
            </label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Sprint 6 Architecture & Security Review"
              className="w-full px-4 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              Target Workspace
            </label>
            <div className="px-4 py-2.5 rounded-xl bg-navy-900/60 border border-navy-800 text-xs text-slate-400 font-mono">
              {activeWorkspace?.name || 'No Workspace Selected'}
            </div>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1.5">
            Agenda / Context Notes (Optional)
          </label>
          <textarea
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Key discussion points, planned attendees, or goals..."
            className="w-full px-4 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
          />
        </div>

        {/* Status / Error Banner */}
        {status === 'error' && (
          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2.5 text-xs text-rose-300 animate-shake">
            <AlertTriangle size={16} className="shrink-0 text-rose-400" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Processing Progress Bar */}
        {(status === 'uploading' || status === 'processing') && (
          <div className="p-4 rounded-xl bg-navy-900/80 border border-brand-purple/30 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-brand-glow flex items-center gap-2">
                <Sparkles size={14} className="animate-spin" />
                <span>{processingStage}</span>
              </span>
              <span className="font-mono text-slate-400">{uploadProgress}%</span>
            </div>
            <div className="h-2 w-full bg-navy-950 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-brand-violet to-brand-electric transition-all duration-300"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {/* Success State */}
        {status === 'success' && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between gap-3 text-xs text-emerald-300">
            <div className="flex items-center gap-2">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0" />
              <span>{processingStage}</span>
            </div>
          </div>
        )}

        {/* Submit CTA */}
        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            type="submit"
            disabled={!file || !title.trim() || !activeWorkspace?.id || status === 'uploading' || status === 'processing'}
            className="flex items-center gap-2 px-6 py-2.5 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md disabled:opacity-40 transition-all active:scale-95"
          >
            <Upload size={16} />
            <span>Start Intelligent Processing</span>
          </button>
        </div>
      </form>
    </div>
  );
}
