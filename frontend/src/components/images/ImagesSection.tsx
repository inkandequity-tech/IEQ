"use client";
import { useState } from "react";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import { useGenerate } from "@/hooks/useGenerate";
import { imageUrl } from "@/lib/api";
import GenerationForm from "./GenerationForm";
import GenerationCard from "./GenerationCard";

export default function ImagesSection() {
  const { generations, startGeneration, swarmModels, swarmLoras } = useGenerate();
  const [isFormOpen, setIsFormOpen] = useState(false);

  const handleGenerate = async (
    modelKey: string,
    prompt: string,
    negativePrompt: string,
    options: any,
  ) => {
    try {
      await startGeneration(modelKey, prompt, negativePrompt, options);
      setIsFormOpen(false);
    } catch (err) {
      console.error("Generation failed:", err);
    }
  };

  return (
    <div className="flex h-full overflow-hidden flex-col">
      {/* Header */}
      <div style={{ background: "var(--ieq-surface)", borderBottom: "1px solid var(--ieq-border)" }} className="px-4 py-3">
        <button
          onClick={() => setIsFormOpen(!isFormOpen)}
          style={{
            background: isFormOpen ? "var(--ieq-accent)" : "var(--ieq-card)",
            color: isFormOpen ? "#fff" : "var(--ieq-text)",
          }}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors hover:opacity-90">
          <Plus size={16} />
          Generate Image
        </button>
      </div>

      {/* Generation Form */}
      {isFormOpen && (
        <GenerationForm
          models={swarmModels}
          loras={swarmLoras}
          onGenerate={handleGenerate}
          onClose={() => setIsFormOpen(false)}
        />
      )}

      {/* Gallery */}
      <div className="flex-1 overflow-y-auto p-4">
        {generations.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full gap-3" style={{ color: "var(--ieq-muted)" }}>
            <Sparkles size={32} />
            <p className="text-sm">No images yet. Generate one to get started.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {generations.map((gen) => (
              <GenerationCard key={gen.id} generation={gen} imageUrl={imageUrl(gen.id)} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
