import React, { useState, useEffect, useRef, forwardRef, useImperativeHandle } from 'react';
import {
  Play,
  Pause,
  RotateCcw,
  RotateCw,
  Volume2,
  VolumeX,
  Gauge,
  AlertCircle,
  AlertTriangle,
  Loader2,
  CheckCircle2,
  RefreshCw
} from 'lucide-react';
import {
  formatTime,
  describeMediaError,
  describePlayError,
  shouldRunSilentTimeline
} from './audioPlayerUtils';

const AudioPlayer = forwardRef(function AudioPlayer(
  {
    currentTime = 0,
    duration = 60,
    onTimeUpdate,
    audioUrl,
    isPlaying,
    setIsPlaying
  },
  ref
) {
  const [playbackRate, setPlaybackRate] = useState(1);
  const [isMuted, setIsMuted] = useState(false);
  const [volume, setVolume] = useState(1);
  const [mediaDuration, setMediaDuration] = useState(null);
  const [isLoadingAudio, setIsLoadingAudio] = useState(Boolean(audioUrl));
  const [isReady, setIsReady] = useState(false);
  const [audioError, setAudioError] = useState(null);
  const audioRef = useRef(null);
  const intervalRef = useRef(null);
  const pendingSeekRef = useRef(null);

  const hasAudioUrl = Boolean(audioUrl);
  const hasPlayableAudio = hasAudioUrl && !audioError;
  const effectiveDuration = (hasPlayableAudio && mediaDuration) ? mediaDuration : (duration || 60);
  const useSilentTimeline = shouldRunSilentTimeline({ audioUrl, audioError });

  const applyPendingSeek = (audio, knownDuration) => {
    if (!audio || audio.readyState < 1 || pendingSeekRef.current === null) return;
    const target = pendingSeekRef.current;
    pendingSeekRef.current = null;
    const maxDur =
      Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : knownDuration;
    const clamped = Math.max(0, maxDur > 0 ? Math.min(maxDur, target) : target);
    audio.currentTime = clamped;
    onTimeUpdate(clamped);
  };

  // Trigger <audio> load when audioUrl changes
  useEffect(() => {
    const audio = audioRef.current;
    if (audioUrl && audio) {
      audio.load();
    }
  }, [audioUrl]);

  // Keep native <audio> rate/mute/volume properties synchronized
  useEffect(() => {
    const audio = audioRef.current;
    if (!hasAudioUrl || !audio) return;
    audio.playbackRate = playbackRate;
    audio.muted = isMuted;
    audio.volume = volume;
  }, [hasAudioUrl, playbackRate, isMuted, volume]);

  // Sync external time jumps cleanly, deferring seek if <audio> metadata is not yet loaded
  useEffect(() => {
    const audio = audioRef.current;
    if (!hasPlayableAudio || !audio) return;
    if (audio.readyState < 1) {
      if (currentTime > 0) {
        pendingSeekRef.current = currentTime;
      }
      return;
    }
    if (Math.abs(audio.currentTime - currentTime) > 0.6) {
      audio.currentTime = Math.max(0, Math.min(effectiveDuration, currentTime));
    }
  }, [currentTime, hasPlayableAudio, effectiveDuration]);

  // Silent timeline fallback ONLY when no real audio recording exists and no error occurred
  useEffect(() => {
    if (!useSilentTimeline) {
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }

    if (isPlaying) {
      intervalRef.current = setInterval(() => {
        onTimeUpdate((prev) => {
          if (prev >= effectiveDuration) {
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
  }, [useSilentTimeline, isPlaying, effectiveDuration, playbackRate, onTimeUpdate, setIsPlaying]);

  const startPlaybackDirectly = (targetTime = null) => {
    const audio = audioRef.current;
    if (!hasAudioUrl || !audio) return;

    setAudioError(null);
    if (audio.error) {
      audio.load();
    }

    audio.playbackRate = playbackRate;
    audio.muted = isMuted;
    audio.volume = volume;

    if (targetTime !== null && !Number.isNaN(targetTime)) {
      const clamped = Math.max(0, Math.min(effectiveDuration, targetTime));
      audio.currentTime = clamped;
      onTimeUpdate(clamped);
    } else if (audio.ended || (effectiveDuration > 0 && audio.currentTime >= effectiveDuration - 0.05)) {
      audio.currentTime = 0;
      onTimeUpdate(0);
    }

    try {
      const playPromise = audio.play();
      if (playPromise && typeof playPromise.then === 'function') {
        playPromise
          .then(() => {
            setIsPlaying(true);
          })
          .catch((err) => {
            setIsPlaying(false);
            setAudioError(describePlayError(err));
          });
      } else {
        setIsPlaying(true);
      }
    } catch (err) {
      setIsPlaying(false);
      setAudioError(describePlayError(err));
    }
  };

  useImperativeHandle(ref, () => ({
    seekTo(timeInSeconds) {
      const target = Math.max(0, Number(timeInSeconds) || 0);
      if (hasAudioUrl && audioRef.current) {
        const audio = audioRef.current;
        if (audio.readyState >= 1) {
          const maxDur =
            Number.isFinite(audio.duration) && audio.duration > 0
              ? audio.duration
              : effectiveDuration;
          const clamped = Math.max(0, maxDur > 0 ? Math.min(maxDur, target) : target);
          pendingSeekRef.current = null;
          audio.currentTime = clamped;
          onTimeUpdate(clamped);
        } else {
          pendingSeekRef.current = target;
          onTimeUpdate(target);
        }
      } else {
        onTimeUpdate(target);
      }
    },
    seekAndPlay(timeInSeconds) {
      const clamped = Math.max(0, Math.min(effectiveDuration, Number(timeInSeconds) || 0));
      pendingSeekRef.current = null;
      onTimeUpdate(clamped);
      if (hasAudioUrl && audioRef.current) {
        startPlaybackDirectly(clamped);
      } else if (useSilentTimeline) {
        setIsPlaying(true);
      }
    }
  }));

  const togglePlay = () => {
    if (hasAudioUrl && audioRef.current) {
      const audio = audioRef.current;
      if (!audio.paused) {
        audio.pause();
        setIsPlaying(false);
      } else {
        startPlaybackDirectly();
      }
      return;
    }

    if (useSilentTimeline) {
      setIsPlaying(!isPlaying);
    }
  };

  const handleSeek = (e) => {
    const newTime = parseFloat(e.target.value);
    if (hasAudioUrl && audioRef.current) {
      audioRef.current.currentTime = newTime;
    }
    onTimeUpdate(newTime);
  };

  const skipSeconds = (seconds) => {
    const baseTime = hasAudioUrl && audioRef.current ? audioRef.current.currentTime : currentTime;
    const nextTime = Math.max(0, Math.min(effectiveDuration, baseTime + seconds));
    if (hasAudioUrl && audioRef.current) {
      audioRef.current.currentTime = nextTime;
    }
    onTimeUpdate(nextTime);
  };

  const handleRateChange = () => {
    const rates = [0.75, 1, 1.25, 1.5, 2];
    const nextIdx = (rates.indexOf(playbackRate) + 1) % rates.length;
    setPlaybackRate(rates[nextIdx]);
  };

  const handleVolumeChange = (e) => {
    const nextVol = parseFloat(e.target.value);
    setVolume(nextVol);
    if (nextVol > 0 && isMuted) {
      setIsMuted(false);
    } else if (nextVol === 0 && !isMuted) {
      setIsMuted(true);
    }
    if (audioRef.current) {
      audioRef.current.volume = nextVol;
      audioRef.current.muted = nextVol === 0;
    }
  };

  const handleToggleMute = () => {
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    if (audioRef.current) {
      audioRef.current.muted = nextMuted;
    }
  };

  const handleRetryLoad = () => {
    if (!audioRef.current || !audioUrl) return;
    setAudioError(null);
    setIsReady(false);
    setIsLoadingAudio(true);
    audioRef.current.load();
  };

  return (
    <div className="glass-panel rounded-2xl p-4 lg:p-5 border border-brand-purple/30 shadow-glow-sm space-y-4">
      {/* Visible Error Alert Banner */}
      {audioError && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-between gap-3 text-xs text-rose-300">
          <div className="flex items-center gap-2">
            <AlertTriangle size={15} className="text-rose-400 shrink-0" />
            <span>{audioError}</span>
          </div>
          {hasAudioUrl && (
            <button
              type="button"
              onClick={handleRetryLoad}
              className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900 border border-rose-500/30 hover:border-rose-400 text-slate-200 shrink-0 transition"
            >
              <RefreshCw size={12} />
              <span>Reload</span>
            </button>
          )}
        </div>
      )}

      {/* Waveform / Progress Slider */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs font-mono text-slate-400">
          <span className="text-brand-glow font-bold">{formatTime(currentTime)}</span>

          <div className="flex items-center gap-2">
            {!hasAudioUrl && (
              <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-300">
                <AlertCircle size={11} />
                <span>No Audio Stream (Timeline Mode)</span>
              </span>
            )}
            {hasAudioUrl && isLoadingAudio && !audioError && (
              <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-brand-purple/15 border border-brand-purple/30 text-brand-glow">
                <Loader2 size={11} className="animate-spin" />
                <span>Loading Audio...</span>
              </span>
            )}
            {hasAudioUrl && !isLoadingAudio && isReady && !audioError && (
              <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
                <CheckCircle2 size={11} />
                <span>{isPlaying ? 'Playing Audio' : 'Audio Ready'}</span>
              </span>
            )}
            <span>{formatTime(effectiveDuration)}</span>
          </div>
        </div>

        <div className="relative group">
          <input
            type="range"
            min={0}
            max={effectiveDuration || 1}
            step={0.1}
            value={Math.min(currentTime, effectiveDuration || 1)}
            onChange={handleSeek}
            aria-label="Audio timeline position"
            className="w-full h-2 bg-navy-850 rounded-lg appearance-none cursor-pointer accent-brand-glow focus:outline-none focus:ring-2 focus:ring-brand-purple/50"
          />
          {/* Visual progress bar highlight */}
          <div
            className="absolute left-0 top-0 h-2 bg-gradient-to-r from-brand-violet to-brand-electric rounded-lg pointer-events-none transition-all duration-75"
            style={{ width: `${Math.min(100, (currentTime / (effectiveDuration || 1)) * 100)}%` }}
          />
        </div>
      </div>

      {/* Control Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* Playback Controls */}
        <div className="flex items-center gap-2">
          {/* Skip -10s */}
          <button
            type="button"
            onClick={() => skipSeconds(-10)}
            className="p-2 rounded-lg bg-navy-900 border border-navy-800 hover:border-brand-purple/40 text-slate-400 hover:text-white transition"
            title="Rewind 10 seconds"
          >
            <RotateCcw size={16} />
          </button>

          {/* Master Play/Pause */}
          <button
            type="button"
            onClick={togglePlay}
            aria-label={isPlaying ? 'Pause audio' : 'Play audio'}
            className="w-12 h-12 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple hover:to-brand-fuchsia text-white flex items-center justify-center shadow-glow-sm hover:shadow-glow-md transition-all active:scale-95"
          >
            {isPlaying ? <Pause size={20} /> : <Play size={20} className="ml-0.5" />}
          </button>

          {/* Skip +10s */}
          <button
            type="button"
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
            type="button"
            onClick={handleRateChange}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/20 text-xs font-mono font-semibold text-brand-glow hover:border-brand-purple/40 transition"
            title="Cycle playback speed"
          >
            <Gauge size={14} />
            <span>{playbackRate}x</span>
          </button>

          {/* Mute Toggle & Volume Slider */}
          <div className="flex items-center gap-2 px-2.5 py-1 rounded-lg bg-navy-900 border border-navy-800">
            <button
              type="button"
              onClick={handleToggleMute}
              className="text-slate-400 hover:text-white transition"
              title={isMuted ? 'Unmute audio' : 'Mute audio'}
            >
              {isMuted || volume === 0 ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={isMuted ? 0 : volume}
              onChange={handleVolumeChange}
              aria-label="Audio volume"
              className="w-16 sm:w-20 h-1.5 bg-navy-800 rounded-lg appearance-none cursor-pointer accent-brand-glow"
            />
          </div>
        </div>
      </div>

      {/* Compact Native Audio Controls Fallback */}
      {audioUrl && (
        <div className="pt-3 border-t border-navy-800/80 flex flex-col sm:flex-row sm:items-center gap-2">
          <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 shrink-0">
            Audio Stream:
          </span>
          <audio
            ref={audioRef}
            src={audioUrl}
            controls
            preload="metadata"
            onLoadStart={() => {
              setIsLoadingAudio(true);
            }}
            onLoadedMetadata={(e) => {
              const d = e.currentTarget.duration;
              const knownDur = Number.isFinite(d) && d > 0 ? d : (duration || 60);
              if (Number.isFinite(d) && d > 0) {
                setMediaDuration(d);
              }
              applyPendingSeek(e.currentTarget, knownDur);
              setIsReady(true);
              setIsLoadingAudio(false);
            }}
            onCanPlay={(e) => {
              applyPendingSeek(e.currentTarget, effectiveDuration);
              setIsReady(true);
              setIsLoadingAudio(false);
            }}
            onWaiting={() => {
              setIsLoadingAudio(true);
            }}
            onPlaying={() => {
              setIsLoadingAudio(false);
              setIsReady(true);
              setAudioError(null);
              setIsPlaying(true);
            }}
            onPlay={() => {
              setAudioError(null);
              setIsPlaying(true);
            }}
            onPause={() => {
              setIsPlaying(false);
            }}
            onTimeUpdate={(e) => {
              onTimeUpdate(e.currentTarget.currentTime);
            }}
            onVolumeChange={(e) => {
              setIsMuted(e.currentTarget.muted);
              setVolume(e.currentTarget.volume);
            }}
            onEnded={() => {
              setIsPlaying(false);
              onTimeUpdate(0);
            }}
            onError={(e) => {
              setIsLoadingAudio(false);
              setIsReady(false);
              setIsPlaying(false);
              setAudioError(describeMediaError(e.currentTarget.error));
            }}
            className="w-full h-8 opacity-90"
          />
        </div>
      )}
    </div>
  );
});

export default AudioPlayer;
