"use client";
import { useState } from "react";
import { X } from "lucide-react";
import type { ModelResource, LoRAResource } from "@/lib/api";

interface Props {
  models: ModelResource[];
  loras: LoRAResource[];
  onGenerate: (modelKey: string, prompt: string, negPrompt: string, options: any) => Promise<void>;
  onClose: () => void;
}

export default function GenerationForm({ models, loras, onGenerate, onClose }: Props) {
  const [modelKey, setModelKey] = useState(models[0]?.key || "");
  const [prompt, setPrompt] = useState("");
  const [negativePrompt, setNegativePrompt] = useState("");
  const [width, setWidth] = useState(1024);
  const [height, setHeight] = useState(1024);
  const [steps, setSteps] = useState(20);
  const [seed, setSeed] = useState(-1);
  const [selectedLoras, setSelectedLoras] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  const lorasString = selectedLoras.length > 0
    ? selectedLoras.map((lora, i) => `<lora:${lora}:${0.8}>`).join(" ")
    : "";

  const handleGenerate = async () => {
    if (!prompt.trim()) return;
    setIsLoading(true);
    try {
      await onGenerate(modelKey, prompt, negativePrompt, {
        width,
        height,
        steps,
        seed: seed === -1 ? -1 : seed,
        loras: lorasString || undefined,
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div style={{ background: "var(--ieq-card)", borderBottom: "1px solid var(--ieq-border)" }} className="px-4 py-4 max-h-96 overflow-y-auto">
      <div className="space-y-3 max-w-2xl">
        {/* Model selector */}
        <div>
          <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
            Model
          </label>
          <select
            value={modelKey}
            onChange={(e) => setModelKey(e.target.value)}
            style={{ background: "var(--ieq-surface)", color: "var(--ieq-text)", borderColor: "var(--ieq-border)" }}
            className="w-full px-2 py-1 rounded text-sm border">
            {models.map((m) => (
              <option key={m.key} value={m.key}>
                {m.display_name}
                {m.loaded ? " (loaded)" : ""}
              </option>
            ))}
          </select>
        </div>

        {/* Prompt */}
        <div>
          <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
            Prompt
          </label>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="A beautiful landscape..."
            style={{ background: "var(--ieq-surface)", color: "var(--ieq-text)", borderColor: "var(--ieq-border)" }}
            className="w-full px-2 py-1 rounded text-sm border resize-none"
            rows={2}
          />
        </div>

        {/* Negative prompt */}
        <div>
          <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
            Negative Prompt
          </label>
          <input
            value={negativePrompt}
            onChange={(e) => setNegativePrompt(e.target.value)}
            placeholder="blurry, low quality"
            style={{ background: "var(--ieq-surface)", color: "var(--ieq-text)", borderColor: "var(--ieq-border)" }}
            className="w-full px-2 py-1 rounded text-sm border"
          />
        </div>

        {/* LoRAs */}
        {loras.length > 0 && (
          <div>
            <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
              LoRAs
            </label>
            <div className="flex flex-wrap gap-2">
              {loras.map((lora) => (
                <button
                  key={lora.key}
                  onClick={() =>
                    setSelectedLoras((prev) =>
                      prev.includes(lora.key)
                        ? prev.filter((l) => l !== lora.key)
                        : [...prev, lora.key],
                    )
                  }
                  style={{
                    background: selectedLoras.includes(lora.key) ? "var(--ieq-accent)" : "var(--ieq-surface)",
                    color: selectedLoras.includes(lora.key) ? "#fff" : "var(--ieq-dim)",
                    borderColor: "var(--ieq-border)",
                  }}
                  className="px-2 py-1 rounded text-xs border transition-colors">
                  {lora.display_name}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Size */}
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
              Width: {width}
            </label>
            <input
              type="range"
              min="512"
              max="2048"
              step="64"
              value={width}
              onChange={(e) => setWidth(parseInt(e.target.value))}
              className="w-full"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
              Height: {height}
            </label>
            <input
              type="range"
              min="512"
              max="2048"
              step="64"
              value={height}
              onChange={(e) => setHeight(parseInt(e.target.value))}
              className="w-full"
            />
          </div>
        </div>

        {/* Steps */}
        <div>
          <label className="block text-xs font-medium mb-1" style={{ color: "var(--ieq-dim)" }}>
            Steps: {steps}
          </label>
          <input
            type="range"
            min="1"
            max="100"
            value={steps}
            onChange={(e) => setSteps(parseInt(e.target.value))}
            className="w-full"
          />
        </div>

        {/* Buttons */}
        <div className="flex gap-2 pt-2">
          <button
            onClick={handleGenerate}
            disabled={!prompt.trim() || isLoading}
            style={{
              background: prompt.trim() && !isLoading ? "var(--ieq-accent)" : "var(--ieq-card)",
              color: prompt.trim() && !isLoading ? "#fff" : "var(--ieq-dim)",
            }}
            className="flex-1 px-3 py-2 rounded text-sm font-medium disabled:opacity-50">
            {isLoading ? "Generating..." : "Generate"}
          </button>
          <button
            onClick={onClose}
            style={{ background: "var(--ieq-surface)", color: "var(--ieq-dim)" }}
            className="px-3 py-2 rounded text-sm">
            <X size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
