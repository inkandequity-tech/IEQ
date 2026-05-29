"use client";
import { X, Download, RotateCw } from "lucide-react";
import type { Generation } from "@/hooks/useGenerate";
import { cancelGeneration } from "@/lib/api";

interface Props {
  generation: Generation;
  imageUrl: string;
}

const STATUS_COLOR: Record<string, string> = {
  queued: "var(--ieq-muted)",
  running: "var(--ieq-accent)",
  completed: "var(--ieq-online)",
  cancelled: "var(--ieq-offline)",
  failed: "var(--ieq-offline)",
};

const STATUS_ICON: Record<string, React.ElementType> = {
  queued: RotateCw,
  running: RotateCw,
};

export default function GenerationCard({ generation, imageUrl }: Props) {
  const handleCancel = async () => {
    if (confirm("Cancel this generation?")) {
      await cancelGeneration(generation.id);
    }
  };

  const handleDownload = () => {
    const a = document.createElement("a");
    a.href = imageUrl;
    a.download = `generation-${generation.id}.png`;
    a.click();
  };

  return (
    <div
      style={{ background: "var(--ieq-card)", borderColor: "var(--ieq-border)" }}
      className="rounded-lg border overflow-hidden flex flex-col h-full">
      {/* Image */}
      {generation.image_path ? (
        <div className="aspect-square bg-black overflow-hidden">
          <img src={imageUrl} alt={generation.prompt} className="w-full h-full object-cover" />
        </div>
      ) : (
        <div
          className="aspect-square flex items-center justify-center"
          style={{ background: "var(--ieq-surface)" }}>
          {generation.status === "running" || generation.status === "queued" ? (
            <div className="flex flex-col items-center gap-2">
              <div
                className="w-6 h-6 border-2 rounded-full animate-spin"
                style={{ borderColor: "var(--ieq-border)", borderTopColor: "var(--ieq-accent)" }}
              />
              <p className="text-xs capitalize" style={{ color: "var(--ieq-dim)" }}>
                {generation.status}
              </p>
            </div>
          ) : (
            <p className="text-xs text-center px-2" style={{ color: "var(--ieq-muted)" }}>
              {generation.error_message || "Failed"}
            </p>
          )}
        </div>
      )}

      {/* Info */}
      <div className="flex-1 p-3 flex flex-col">
        <p className="text-xs line-clamp-2 mb-2">{generation.prompt}</p>
        <div className="text-[10px] mb-2" style={{ color: "var(--ieq-dim)" }}>
          {generation.model_key.split("/").pop()}
        </div>

        {/* Status badge */}
        <div className="flex items-center gap-1 mb-2">
          <div
            className="w-2 h-2 rounded-full"
            style={{ background: STATUS_COLOR[generation.status] }}
          />
          <span className="text-[10px] capitalize" style={{ color: "var(--ieq-dim)" }}>
            {generation.status}
          </span>
        </div>

        {/* Actions */}
        <div className="flex gap-1 mt-auto">
          {generation.status === "completed" && (
            <button
              onClick={handleDownload}
              className="flex-1 px-2 py-1 rounded text-xs flex items-center justify-center gap-1"
              style={{ background: "var(--ieq-surface)", color: "var(--ieq-accent)" }}>
              <Download size={12} />
              Download
            </button>
          )}
          {["queued", "running"].includes(generation.status) && (
            <button
              onClick={handleCancel}
              className="flex-1 px-2 py-1 rounded text-xs"
              style={{ background: "var(--ieq-surface)", color: "var(--ieq-offline)" }}>
              Cancel
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
