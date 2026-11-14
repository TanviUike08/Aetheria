import React, { useState, useEffect, useRef } from 'react';
import {
  Play,
  Pause,
  RotateCcw,
  RotateCw,
  Volume2,
  VolumeX,
  Gauge
} from 'lucide-react';

function formatTime(seconds) {
  if (isNaN(seconds) || seconds < 0) return '00:00';
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

export default function AudioPlayer({
  currentTime = 0,
  duration = 60,
  onTimeUpdate,
  audioUrl,
  isPlaying,
  setIsPlaying
}) {
  const [playbackRate, setPlaybackRate] = useState(1);
  const [isMuted, setIsMuted] = useState(false);
  const [volume, setVolume] = useState(1);
  const audioRef = useRef(null);
  const intervalRef = useRef(null);

  // Synchronize playback if using synthetic audio simulation
  useEffect(() => {
    if (isPlaying) {
      intervalRef.current = setInterval(() => {
        onTimeUpdate((prev) => {
          if (prev >= duration) {
            setIsPlaying(false);
            return 0;
          }
          return prev + 0.25 * playbackRate;
        });
      }, 250);
    } else {
      if (intervalRef.current) clearInterval(intervalRef.current);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [isPlaying, duration, playbackRate, onTimeUpdate, setIsPlaying]);

  const togglePlay = () => {
    setIsPlaying(!isPlaying);
  };

  const handleSeek = (e) => {
    const newTime = parseFloat(e.target.value);
    onTimeUpdate(newTime);
  };

  const skipSeconds = (seconds) => {
    onTimeUpdate((prev) => {
      const nextTime = Math.max(0, Math.min(duration, prev + seconds));
      return nextTime;
    });
  };

  const handleRateChange = () => {
    const rates = [0.75, 1, 1.25, 1.5, 2];
    const nextIdx = (rates.indexOf(playbackRate) + 1) % rates.length;
    setPlaybackRate(rates[nextIdx]);
  };

  return (
    <div className="glass-panel rounded-2xl p-4 lg:p-5 border border-brand-purple/30 shadow-glow-sm">
      {/* Waveform / Progress Slider */}
      <div className="space-y-1.5 mb-4">
        <div className="flex items-center justify-between text-xs font-mono text-slate-400">
          <span className="text-brand-glow font-bold">{formatTime(currentTime)}</span>
          <span>{formatTime(duration)}</span>
        </div>

        <div className="relative group">
          <input
            type="range"
            min={0}
            max={duration || 1}
            step={0.1}
            value={currentTime}
            onChange={handleSeek}
            className="w-full h-2 bg-navy-850 rounded-lg appearance-none cursor-pointer accent-brand-glow focus:outline-none focus:ring-2 focus:ring-brand-purple/50"
          />
          {/* Visual progress bar highlight */}
          <div
            className="absolute left-0 top-0 h-2 bg-gradient-to-r from-brand-violet to-brand-electric rounded-lg pointer-events-none transition-all duration-75"
            style={{ width: `${(currentTime / (duration || 1)) * 100}%` }}
          />
        </div>
      </div>

      {/* Control Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* Playback Controls */}
        <div className="flex items-center gap-2">
          {/* Skip -10s */}
          <button
            onClick={() => skipSeconds(-10)}
            className="p-2 rounded-lg bg-navy-900 border border-navy-800 hover:border-brand-purple/40 text-slate-400 hover:text-white transition"
            title="Rewind 10 seconds"
          >
            <RotateCcw size={16} />
          </button>

          {/* Master Play/Pause */}
          <button
            onClick={togglePlay}
            className="w-12 h-12 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple hover:to-brand-fuchsia text-white flex items-center justify-center shadow-glow-sm hover:shadow-glow-md transition-all active:scale-95"
          >
            {isPlaying ? <Pause size={20} /> : <Play size={20} className="ml-0.5" />}
          </button>

          {/* Skip +10s */}
          <button
            onClick={() => skipSeconds(10)}
            className="p-2 rounded-lg bg-navy-900 border border-navy-800 hover:border-brand-purple/40 text-slate-400 hover:text-white transition"
            title="Forward 10 seconds"
          >
            <RotateCw size={16} />
          </button>
        </div>

        {/* Speed & Volume Controls */}
        <div className="flex items-center gap-3">
          {/* Speed Toggle */}
          <button
            onClick={handleRateChange}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/20 text-xs font-mono font-semibold text-brand-glow hover:border-brand-purple/40 transition"
          >
            <Gauge size={14} />
            <span>{playbackRate}x</span>
          </button>

          {/* Mute Toggle */}
          <button
            onClick={() => setIsMuted(!isMuted)}
            className="p-2 rounded-lg bg-navy-900 border border-navy-800 text-slate-400 hover:text-white transition"
          >
            {isMuted ? <VolumeX size={16} /> : <Volume2 size={16} />}
          </button>
        </div>
      </div>
    </div>
  );
}
