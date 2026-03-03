"use client";

import { useCallback, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Textarea } from "@/components/ui/textarea";
import {
  AlertCircle,
  CheckCircle2,
  Dices,
  Download,
  Loader2,
  Mic,
  Upload,
  Wand2,
} from "lucide-react";

const API_BASE = "http://localhost:8000";

const LANGUAGES = [
  "English", "Chinese", "Japanese", "Korean",
  "German", "French", "Russian", "Portuguese", "Spanish", "Italian",
];

const CLONE_MODES = [
  { value: "false", label: "Full Clone", description: "Uses transcript + voice (best quality)" },
  { value: "true",  label: "Voice Only", description: "Speaker timbre only, no transcript needed" },
];

function SliderRow({
  label,
  value,
  min,
  max,
  step,
  leftLabel,
  rightLabel,
  display,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  leftLabel: string;
  rightLabel: string;
  display: string;
  onChange: (v: number) => void;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className="text-xs text-zinc-500 uppercase tracking-wider">{label}</Label>
        <span className="text-xs font-mono text-zinc-300 tabular-nums">{display}</span>
      </div>
      <Slider
        min={min} max={max} step={step}
        value={[value]}
        onValueChange={([v]) => onChange(v)}
        className="py-1"
      />
      <div className="flex justify-between text-[11px] text-zinc-600">
        <span>{leftLabel}</span>
        <span>{rightLabel}</span>
      </div>
    </div>
  );
}

export default function Home() {
  const [refAudio, setRefAudio] = useState<File | null>(null);
  const [transcript, setTranscript] = useState("");
  const [targetText, setTargetText] = useState("");
  const [language, setLanguage] = useState("English");
  const [cloneMode, setCloneMode] = useState("false"); // "false" = ICL, "true" = x-vector only
  const [speed, setSpeed] = useState(1.0);
  const [pitch, setPitch] = useState(0.0);
  const [temperature, setTemperature] = useState(0.9);
  const [seed, setSeed] = useState<string>("");
  const [isDragging, setIsDragging] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);

  const voiceOnlyMode = cloneMode === "true";

  const handleFileSelect = (file: File) => {
    setRefAudio(file);
    setTranscript("");
    setAudioUrl(null);
    setError(null);
  };

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith("audio/")) {
      handleFileSelect(file);
    } else {
      setError("Please drop an audio file (WAV, MP3, M4A, FLAC).");
    }
  }, []);

  const handleTranscribe = async () => {
    if (!refAudio) return;
    setIsTranscribing(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("audio", refAudio);
      form.append("language", "Auto");
      const res = await fetch(`${API_BASE}/api/transcribe`, { method: "POST", body: form });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail ?? "Transcription failed");
      }
      const data = await res.json();
      setTranscript(data.transcript);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Transcription failed");
    } finally {
      setIsTranscribing(false);
    }
  };

  const randomiseSeed = () => setSeed(String(Math.floor(Math.random() * 1_000_000)));

  const handleGenerate = async () => {
    if (!refAudio) return;
    if (!voiceOnlyMode && !transcript.trim()) return;
    if (!targetText.trim()) return;

    setIsGenerating(true);
    setError(null);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl(null);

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
      if (seed.trim()) form.append("seed", seed.trim());

      const res = await fetch(`${API_BASE}/api/clone`, { method: "POST", body: form });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail ?? "Generation failed");
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      setAudioUrl(url);
      setTimeout(() => audioRef.current?.play(), 100);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setIsGenerating(false);
    }
  };

  const canTranscribe = !!refAudio && !isTranscribing && !isGenerating;
  const canGenerate =
    !!refAudio &&
    (voiceOnlyMode || !!transcript.trim()) &&
    !!targetText.trim() &&
    !isGenerating;

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50">
      <div className="max-w-5xl mx-auto px-6 py-10 space-y-8">

        {/* Header */}
        <header className="flex items-center gap-3">
          <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-zinc-800 border border-zinc-700">
            <Mic className="w-5 h-5 text-zinc-300" />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Voice Clone Studio</h1>
            <p className="text-sm text-zinc-500">Zero-shot voice cloning · Qwen3-TTS</p>
          </div>
        </header>

        {/* Two-column workspace */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

          {/* ── Left: Reference Voice ───────────────────────────────── */}
          <section className="space-y-4">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-medium text-zinc-300 uppercase tracking-wider">Reference Voice</h2>
              <Badge variant="outline" className="text-xs text-zinc-500 border-zinc-700 py-0">10–20 sec</Badge>
            </div>

            {/* Drop zone */}
            <div
              role="button"
              tabIndex={0}
              aria-label="Upload reference audio"
              className={[
                "relative flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-10 text-center transition-all cursor-pointer select-none",
                isDragging
                  ? "border-zinc-400 bg-zinc-800/60 scale-[1.01]"
                  : refAudio
                  ? "border-emerald-700/60 bg-emerald-950/20 hover:border-emerald-600/60"
                  : "border-zinc-700 hover:border-zinc-500 hover:bg-zinc-900/40",
              ].join(" ")}
              onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="audio/*"
                className="hidden"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFileSelect(f); }}
              />
              {refAudio ? (
                <>
                  <CheckCircle2 className="w-9 h-9 text-emerald-400" />
                  <div>
                    <p className="text-sm font-medium text-zinc-200">{refAudio.name}</p>
                    <p className="text-xs text-zinc-500 mt-0.5">{(refAudio.size / 1024).toFixed(0)} KB · click to replace</p>
                  </div>
                </>
              ) : (
                <>
                  <div className="flex items-center justify-center w-12 h-12 rounded-full bg-zinc-800 border border-zinc-700">
                    <Upload className="w-5 h-5 text-zinc-500" />
                  </div>
                  <div>
                    <p className="text-sm text-zinc-400">Drop audio here or click to upload</p>
                    <p className="text-xs text-zinc-600 mt-0.5">WAV · MP3 · M4A · FLAC</p>
                  </div>
                </>
              )}
            </div>

            {/* Transcribe */}
            <Button
              variant="outline"
              className="w-full border-zinc-700 bg-zinc-900 hover:bg-zinc-800 text-zinc-200 hover:text-zinc-100 disabled:opacity-40"
              onClick={handleTranscribe}
              disabled={!canTranscribe}
            >
              {isTranscribing ? (
                <><Loader2 className="w-4 h-4 mr-2 animate-spin" />Transcribing…</>
              ) : (
                <><Mic className="w-4 h-4 mr-2" />Auto-Transcribe with Whisper</>
              )}
            </Button>

            {/* Transcript */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label className="text-xs text-zinc-500 uppercase tracking-wider">Reference Transcript</Label>
                {voiceOnlyMode && (
                  <span className="text-xs text-zinc-600 italic">Not used in Voice Only mode</span>
                )}
              </div>
              <Textarea
                placeholder={
                  voiceOnlyMode
                    ? "Transcript not needed in Voice Only mode."
                    : "Transcription will appear here — or paste manually."
                }
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                rows={7}
                disabled={voiceOnlyMode}
                className="bg-zinc-900 border-zinc-700 text-zinc-200 placeholder:text-zinc-600 resize-none focus-visible:ring-zinc-600 font-mono text-[13px] leading-relaxed disabled:opacity-40"
              />
              {!voiceOnlyMode && (
                <p className="text-xs text-zinc-600">Must match exactly what is spoken in the reference.</p>
              )}
            </div>
          </section>

          {/* ── Right: Script + All Controls ───────────────────────── */}
          <section className="space-y-4">
            <h2 className="text-sm font-medium text-zinc-300 uppercase tracking-wider">What to Say</h2>

            <div className="space-y-1.5">
              <Label className="text-xs text-zinc-500 uppercase tracking-wider">Script</Label>
              <Textarea
                placeholder="Enter the text you want synthesised in the reference voice…"
                value={targetText}
                onChange={(e) => setTargetText(e.target.value)}
                rows={8}
                className="bg-zinc-900 border-zinc-700 text-zinc-200 placeholder:text-zinc-600 resize-none focus-visible:ring-zinc-600 leading-relaxed"
              />
              <p className="text-xs text-zinc-600">
                Tip: use <code className="text-zinc-500">...</code> for pauses, short sentences for natural pacing.
              </p>
            </div>

            {/* Settings grid */}
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-4 space-y-5">
              <p className="text-xs text-zinc-500 uppercase tracking-wider font-medium">Settings</p>

              {/* Row 1: Language | Cloning Mode */}
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs text-zinc-500 uppercase tracking-wider">Language</Label>
                  <Select value={language} onValueChange={setLanguage}>
                    <SelectTrigger className="bg-zinc-900 border-zinc-700 text-zinc-200 hover:bg-zinc-800 h-9">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent className="bg-zinc-900 border-zinc-700">
                      {LANGUAGES.map((l) => (
                        <SelectItem key={l} value={l} className="text-zinc-200 focus:bg-zinc-800 focus:text-zinc-100">{l}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs text-zinc-500 uppercase tracking-wider">Cloning Mode</Label>
                  <Select value={cloneMode} onValueChange={setCloneMode}>
                    <SelectTrigger className="bg-zinc-900 border-zinc-700 text-zinc-200 hover:bg-zinc-800 h-9">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent className="bg-zinc-900 border-zinc-700">
                      {CLONE_MODES.map((m) => (
                        <SelectItem key={m.value} value={m.value} className="text-zinc-200 focus:bg-zinc-800 focus:text-zinc-100">
                          {m.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="text-[11px] text-zinc-600 leading-tight">
                    {CLONE_MODES.find((m) => m.value === cloneMode)?.description}
                  </p>
                </div>
              </div>

              {/* Row 2: Speed | Expressiveness */}
              <div className="grid grid-cols-2 gap-4">
                <SliderRow
                  label="Speed"
                  value={speed}
                  min={0.5} max={1.5} step={0.05}
                  leftLabel="Slower" rightLabel="Faster"
                  display={`${speed.toFixed(2)}×`}
                  onChange={setSpeed}
                />
                <SliderRow
                  label="Expressiveness"
                  value={temperature}
                  min={0.3} max={1.5} step={0.05}
                  leftLabel="Stable" rightLabel="Varied"
                  display={temperature.toFixed(2)}
                  onChange={setTemperature}
                />
              </div>

              {/* Row 3: Pitch | Seed */}
              <div className="grid grid-cols-2 gap-4">
                <SliderRow
                  label="Pitch"
                  value={pitch}
                  min={-6} max={6} step={0.5}
                  leftLabel="Lower" rightLabel="Higher"
                  display={pitch === 0 ? "0 st" : `${pitch > 0 ? "+" : ""}${pitch.toFixed(1)} st`}
                  onChange={setPitch}
                />

                <div className="space-y-2">
                  <Label className="text-xs text-zinc-500 uppercase tracking-wider">Seed</Label>
                  <div className="flex gap-2">
                    <input
                      type="number"
                      placeholder="Random"
                      value={seed}
                      onChange={(e) => setSeed(e.target.value)}
                      className="flex-1 min-w-0 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:ring-1 focus:ring-zinc-600 [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none"
                    />
                    <Button
                      variant="outline"
                      size="icon"
                      className="shrink-0 border-zinc-700 bg-zinc-900 hover:bg-zinc-800 h-9 w-9"
                      onClick={randomiseSeed}
                      title="Randomise seed"
                    >
                      <Dices className="w-4 h-4 text-zinc-400" />
                    </Button>
                  </div>
                  <p className="text-[11px] text-zinc-600 leading-tight">Set for reproducible results.</p>
                </div>
              </div>
            </div>
          </section>
        </div>

        {/* Error */}
        {error && (
          <div className="flex items-start gap-3 rounded-xl border border-red-900/50 bg-red-950/30 px-4 py-3 text-red-300">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <p className="text-sm">{error}</p>
          </div>
        )}

        {/* Generate */}
        <Button
          size="lg"
          className="w-full h-12 bg-zinc-100 hover:bg-white text-zinc-900 font-semibold text-base disabled:opacity-30 transition-all"
          onClick={handleGenerate}
          disabled={!canGenerate}
        >
          {isGenerating ? (
            <><Loader2 className="w-5 h-5 mr-2 animate-spin" />Generating voice clone…</>
          ) : (
            <><Wand2 className="w-5 h-5 mr-2" />Generate</>
          )}
        </Button>

        {/* Result */}
        {audioUrl && (
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <p className="text-sm font-medium text-zinc-200">Voice clone ready</p>
              </div>
              <a
                href={audioUrl}
                download="cloned.wav"
                className="flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-200 transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                Download WAV
              </a>
            </div>
            <audio ref={audioRef} controls src={audioUrl} className="w-full" style={{ colorScheme: "dark" }} />
          </div>
        )}
      </div>
    </main>
  );
}
