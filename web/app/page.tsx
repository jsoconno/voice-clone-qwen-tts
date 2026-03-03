"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Slider } from "@/components/ui/slider";
import {
  AlertCircle,
  CheckCircle2,
  Dices,
  Download,
  Loader2,
  Mic,
  Settings2,
  Upload,
  Wand2,
  X,
} from "lucide-react";

const API_BASE = "http://localhost:8000";

const MODELS = [
  { value: "Qwen/Qwen3-TTS-12Hz-0.6B-Base", label: "0.6B" },
  { value: "Qwen/Qwen3-TTS-12Hz-1.7B-Base",  label: "1.7B" },
];

const LANGUAGES = [
  "English", "Chinese", "Japanese", "Korean",
  "German", "French", "Russian", "Portuguese", "Spanish", "Italian",
];

function SliderRow({ label, value, min, max, step, display, onChange }: {
  label: string; value: number; min: number; max: number;
  step: number; display: string; onChange: (v: number) => void;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-xs text-zinc-500">{label}</span>
        <span className="font-mono text-xs text-zinc-400 tabular-nums">{display}</span>
      </div>
      <Slider min={min} max={max} step={step} value={[value]} onValueChange={([v]) => onChange(v)} />
    </div>
  );
}

export default function Home() {
  const [refAudio, setRefAudio]       = useState<File | null>(null);
  const [refAudioUrl, setRefAudioUrl] = useState<string | null>(null);
  const [transcript, setTranscript]   = useState("");
  const [targetText, setTargetText]   = useState("");
  const [modelName, setModelName]     = useState(MODELS[0].value);
  const [language, setLanguage]       = useState("English");
  const [cloneMode, setCloneMode]     = useState("false");
  const [speed, setSpeed]             = useState(1.0);
  const [pitch, setPitch]             = useState(0.0);
  const [temperature, setTemperature] = useState(0.9);
  const [seed, setSeed]               = useState("");
  const [trayOpen, setTrayOpen]       = useState(false);
  const [isDragging, setIsDragging]   = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isGenerating, setIsGenerating]     = useState(false);
  const [outputUrl, setOutputUrl]     = useState<string | null>(null);
  const [error, setError]             = useState<string | null>(null);

  const fileInputRef  = useRef<HTMLInputElement>(null);
  const outputRef     = useRef<HTMLAudioElement>(null);
  const voiceOnly     = cloneMode === "true";

  // Clean up object URLs on unmount
  useEffect(() => {
    return () => {
      if (refAudioUrl) URL.revokeObjectURL(refAudioUrl);
      if (outputUrl)   URL.revokeObjectURL(outputUrl);
    };
  }, []);

  const handleFileSelect = useCallback((file: File) => {
    if (refAudioUrl) URL.revokeObjectURL(refAudioUrl);
    const url = URL.createObjectURL(file);
    setRefAudio(file);
    setRefAudioUrl(url);
    setTranscript("");
    setOutputUrl(null);
    setError(null);
  }, [refAudioUrl]);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file?.type.startsWith("audio/")) handleFileSelect(file);
    else setError("Please drop an audio file.");
  }, [handleFileSelect]);

  const clearRef = () => {
    if (refAudioUrl) URL.revokeObjectURL(refAudioUrl);
    setRefAudio(null);
    setRefAudioUrl(null);
    setTranscript("");
  };

  const handleTranscribe = async () => {
    if (!refAudio) return;
    setIsTranscribing(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("audio", refAudio);
      form.append("language", "Auto");
      const res = await fetch(`${API_BASE}/api/transcribe`, { method: "POST", body: form });
      if (!res.ok) throw new Error((await res.json()).detail ?? "Transcription failed");
      setTranscript((await res.json()).transcript);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Transcription failed");
    } finally {
      setIsTranscribing(false);
    }
  };

  const handleGenerate = async () => {
    if (!refAudio || (!voiceOnly && !transcript.trim()) || !targetText.trim()) return;
    setIsGenerating(true);
    setError(null);
    if (outputUrl) URL.revokeObjectURL(outputUrl);
    setOutputUrl(null);
    try {
      const form = new FormData();
      form.append("ref_audio", refAudio);
      form.append("ref_text", transcript.trim());
      form.append("text", targetText.trim());
      form.append("language", language);
      form.append("speed", speed.toString());
      form.append("pitch", pitch.toString());
      form.append("temperature", temperature.toString());
      form.append("x_vector_only_mode", cloneMode);
      form.append("model_name", modelName);
      if (seed.trim()) form.append("seed", seed.trim());
      const res = await fetch(`${API_BASE}/api/clone`, { method: "POST", body: form });
      if (!res.ok) throw new Error((await res.json()).detail ?? "Generation failed");
      const url = URL.createObjectURL(await res.blob());
      setOutputUrl(url);
      setTimeout(() => outputRef.current?.play(), 100);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setIsGenerating(false);
    }
  };

  const canGenerate =
    !!refAudio && (voiceOnly || !!transcript.trim()) && !!targetText.trim() && !isGenerating;

  return (
    <div
      className="h-screen bg-[#0c0c0c] text-zinc-100 flex flex-col overflow-hidden"
      onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setIsDragging(false); }}
      onDrop={handleDrop}
    >
      <input
        ref={fileInputRef}
        type="file"
        accept="audio/*"
        className="hidden"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFileSelect(f); }}
      />

      {/* ── Drag overlay ──────────────────────────────────────────── */}
      {isDragging && (
        <div className="fixed inset-0 z-50 flex items-center justify-center pointer-events-none"
          style={{ background: "rgba(12,12,12,0.88)" }}>
          <div className="flex flex-col items-center gap-4 text-zinc-400">
            <div className="w-20 h-20 rounded-full border-2 border-dashed border-zinc-600 flex items-center justify-center">
              <Upload className="w-8 h-8" strokeWidth={1} />
            </div>
            <p className="text-xl font-medium">Drop to set as reference voice</p>
          </div>
        </div>
      )}

      {/* ── Settings panel (slide-in, no overlay) ─────────────────── */}
      <div className={[
        "fixed top-0 right-0 bottom-0 w-80 z-40",
        "bg-[#111] border-l border-white/5 flex flex-col",
        "transition-transform duration-300 ease-in-out",
        trayOpen ? "translate-x-0" : "translate-x-full",
      ].join(" ")}>
        <div className="flex items-center justify-between px-5 py-5 border-b border-white/5">
          <p className="text-sm font-medium text-zinc-300">Settings</p>
          <button onClick={() => setTrayOpen(false)} className="text-zinc-600 hover:text-zinc-300 transition-colors">
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-5 space-y-7">
          <div className="space-y-5">
            <p className="text-[10px] font-semibold uppercase tracking-widest text-zinc-600">Generation</p>
            <SliderRow label="Speed" value={speed} min={0.5} max={1.5} step={0.05}
              display={`${speed.toFixed(2)}×`} onChange={setSpeed} />
            <SliderRow label="Pitch" value={pitch} min={-6} max={6} step={0.5}
              display={pitch === 0 ? "0 st" : `${pitch > 0 ? "+" : ""}${pitch.toFixed(1)} st`}
              onChange={setPitch} />
            <SliderRow label="Expressiveness" value={temperature} min={0.3} max={1.5} step={0.05}
              display={temperature.toFixed(2)} onChange={setTemperature} />
          </div>
          <div className="border-t border-white/5" />
          <div className="space-y-4">
            <p className="text-[10px] font-semibold uppercase tracking-widest text-zinc-600">Voice</p>
            <div className="space-y-1.5">
              <p className="text-xs text-zinc-600">Language</p>
              <select value={language} onChange={(e) => setLanguage(e.target.value)}
                className="w-full bg-white/5 rounded-xl px-3 py-2 text-xs text-zinc-300 focus:outline-none cursor-pointer appearance-none">
                {LANGUAGES.map((l) => <option key={l} value={l} className="bg-zinc-900">{l}</option>)}
              </select>
            </div>
            <div className="space-y-1.5">
              <p className="text-xs text-zinc-600">Cloning Mode</p>
              <select value={cloneMode} onChange={(e) => setCloneMode(e.target.value)}
                className="w-full bg-white/5 rounded-xl px-3 py-2 text-xs text-zinc-300 focus:outline-none cursor-pointer appearance-none">
                <option value="false" className="bg-zinc-900">Full Clone</option>
                <option value="true"  className="bg-zinc-900">Voice Only</option>
              </select>
              <p className="text-[11px] text-zinc-700">
                {voiceOnly ? "Speaker timbre only · no transcript needed" : "Transcript + voice · best quality"}
              </p>
            </div>
            <div className="space-y-1.5">
              <p className="text-xs text-zinc-600">Seed</p>
              <div className="flex gap-2">
                <input type="number" placeholder="Random" value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                  className="flex-1 min-w-0 bg-white/5 rounded-xl px-3 py-2 text-xs text-zinc-300 placeholder:text-zinc-700 focus:outline-none focus:ring-1 focus:ring-white/10 [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none" />
                <button onClick={() => setSeed(String(Math.floor(Math.random() * 1_000_000)))}
                  className="w-9 h-9 flex items-center justify-center rounded-xl bg-white/5 hover:bg-white/10 text-zinc-600 hover:text-zinc-300 transition-colors shrink-0">
                  <Dices className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ── Page body (shifts left when panel opens) ───────────────── */}
      <div className={[
        "flex flex-col flex-1 min-h-0 transition-all duration-300 ease-in-out",
        trayOpen ? "mr-80" : "mr-0",
      ].join(" ")}>

        {/* ── Top bar ─────────────────────────────────────────────── */}
        <header className="flex items-center justify-between px-6 py-4 border-b border-white/5 shrink-0">
          <div className="flex items-center gap-2">
            <Mic className="w-3.5 h-3.5 text-zinc-700" strokeWidth={1.5} />
            <span className="text-xs text-zinc-600 tracking-wide">Voice Clone Studio</span>
          </div>
          <div className="flex gap-1 p-1 rounded-xl bg-white/5">
            {MODELS.map((m) => (
              <button key={m.value} onClick={() => setModelName(m.value)}
                className={[
                  "px-4 py-1 rounded-lg text-xs font-medium transition-all",
                  modelName === m.value ? "bg-zinc-700 text-zinc-100" : "text-zinc-600 hover:text-zinc-400",
                ].join(" ")}>
                {m.label}
              </button>
            ))}
          </div>
          <button onClick={() => setTrayOpen((o) => !o)}
            className={[
              "flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs transition-all",
              trayOpen ? "text-zinc-200 bg-white/10" : "text-zinc-600 hover:text-zinc-300 hover:bg-white/5",
            ].join(" ")}>
            <Settings2 className="w-3.5 h-3.5" />
            Settings
          </button>
        </header>

        {/* ── Main two-column area ─────────────────────────────────── */}
        <div className="flex flex-1 min-h-0">

          {/* Left: Reference Voice (~30%) */}
          <div className="w-[30%] shrink-0 border-r border-white/5 flex flex-col">
            {refAudio && refAudioUrl ? (
              /* Loaded state */
              <div className="flex flex-col flex-1 p-6 gap-5">
                {/* File info */}
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-widest text-zinc-600 mb-1.5">
                      Reference Voice
                    </p>
                    <p className="text-sm font-medium text-zinc-200 break-all leading-snug">
                      {refAudio.name}
                    </p>
                    <p className="text-xs text-zinc-600 mt-0.5">
                      {(refAudio.size / 1024).toFixed(0)} KB
                    </p>
                  </div>
                  <button onClick={clearRef}
                    className="text-zinc-700 hover:text-zinc-400 transition-colors shrink-0 mt-1">
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                {/* Reference audio player */}
                <div className="space-y-1.5">
                  <p className="text-[10px] font-semibold uppercase tracking-widest text-zinc-600">
                    Original
                  </p>
                  <audio controls src={refAudioUrl} className="w-full h-8"
                    style={{ colorScheme: "dark" }} />
                </div>

                {/* Transcribe */}
                <button onClick={handleTranscribe} disabled={isTranscribing || isGenerating}
                  className="flex items-center justify-center gap-2 py-2.5 rounded-xl text-xs text-zinc-400 bg-white/5 hover:bg-white/10 hover:text-zinc-200 disabled:opacity-30 transition-all">
                  {isTranscribing
                    ? <><Loader2 className="w-3 h-3 animate-spin" />Transcribing…</>
                    : <><Mic className="w-3 h-3" />Auto-Transcribe</>
                  }
                </button>

                {/* Transcript */}
                <div className="flex-1 flex flex-col gap-1.5 min-h-0">
                  <p className="text-[10px] font-semibold uppercase tracking-widest text-zinc-600">
                    Transcript
                    {voiceOnly && <span className="normal-case ml-1 text-zinc-700">(unused)</span>}
                  </p>
                  <textarea
                    value={transcript}
                    onChange={(e) => setTranscript(e.target.value)}
                    placeholder={voiceOnly ? "Not needed in Voice Only mode." : "What's spoken in the reference…"}
                    disabled={voiceOnly}
                    className="flex-1 w-full bg-white/5 rounded-xl px-4 py-3 text-xs text-zinc-300 placeholder:text-zinc-700 font-mono leading-relaxed resize-none focus:outline-none focus:ring-1 focus:ring-white/10 disabled:opacity-30 min-h-[100px]"
                  />
                </div>

                {/* Replace */}
                <button onClick={() => fileInputRef.current?.click()}
                  className="text-xs text-zinc-700 hover:text-zinc-500 transition-colors text-center py-1">
                  Replace audio
                </button>
              </div>
            ) : (
              /* Empty state */
              <button
                onClick={() => fileInputRef.current?.click()}
                className="flex-1 flex flex-col items-center justify-center gap-5 text-zinc-700 hover:text-zinc-500 transition-all group"
              >
                <div className="w-16 h-16 rounded-full border-2 border-dashed border-zinc-800 group-hover:border-zinc-600 flex items-center justify-center transition-colors">
                  <Upload className="w-6 h-6" strokeWidth={1.5} />
                </div>
                <div className="text-center space-y-1">
                  <p className="text-sm">Drop a voice here</p>
                  <p className="text-xs text-zinc-800">or click to upload</p>
                  <p className="text-xs text-zinc-800">WAV · MP3 · M4A · FLAC</p>
                </div>
              </button>
            )}
          </div>

          {/* Right: Script (~70%) */}
          <div className="flex-1 overflow-y-auto px-12 pt-12 pb-4">
            <textarea
              value={targetText}
              onChange={(e) => setTargetText(e.target.value)}
              placeholder="What do you want them to say?"
              className="w-full h-full min-h-[50vh] bg-transparent text-[2.5rem] leading-[1.5] text-zinc-100 placeholder:text-zinc-800 resize-none focus:outline-none"
              style={{ caretColor: "white" }}
            />
          </div>
        </div>

        {/* ── Bottom bar ───────────────────────────────────────────── */}
        <div className="border-t border-white/5 shrink-0">

          {/* Error */}
          {error && (
            <div className="flex items-center gap-2 px-6 py-2.5 border-b border-white/5 text-red-400">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
              <p className="text-xs flex-1">{error}</p>
              <button onClick={() => setError(null)} className="text-zinc-700 hover:text-zinc-400">
                <X className="w-3 h-3" />
              </button>
            </div>
          )}

          {/* Output player */}
          {outputUrl && (
            <div className="flex items-center gap-4 px-6 py-3 border-b border-white/5">
              <div className="flex items-center gap-2 shrink-0">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" strokeWidth={1.5} />
                <span className="text-xs text-zinc-500">Output</span>
              </div>
              <audio ref={outputRef} controls src={outputUrl} className="flex-1 h-8"
                style={{ colorScheme: "dark" }} />
              <a href={outputUrl} download="cloned.wav"
                className="flex items-center gap-1.5 text-xs text-zinc-600 hover:text-zinc-300 transition-colors shrink-0">
                <Download className="w-3.5 h-3.5" />WAV
              </a>
            </div>
          )}

          {/* Generate */}
          <div className="px-6 py-4">
            <button onClick={handleGenerate} disabled={!canGenerate}
              className="w-full flex items-center justify-center gap-2.5 py-4 rounded-2xl text-base font-semibold text-zinc-950 bg-zinc-50 hover:bg-white disabled:opacity-20 disabled:cursor-not-allowed transition-all">
              {isGenerating
                ? <><Loader2 className="w-4 h-4 animate-spin" />Generating…</>
                : <><Wand2 className="w-4 h-4" />Generate</>
              }
            </button>
          </div>
        </div>

      </div>{/* end page body */}
    </div>
  );
}
