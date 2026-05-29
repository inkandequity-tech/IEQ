"use client";
import useSWR from "swr";
import { getServices, rediscover } from "@/lib/api";
import { RefreshCw } from "lucide-react";

const STATUS_COLOR: Record<string, string> = {
  online:   "var(--ieq-online)",
  offline:  "var(--ieq-offline)",
  degraded: "var(--ieq-degraded)",
};

export default function ServersSection() {
  const { data, mutate } = useSWR("/ieq/services", getServices, { refreshInterval: 15000 });

  return (
    <div className="flex-1 overflow-y-auto p-4 pb-20 md:pb-4">
      <h1 className="text-lg font-semibold mb-4" style={{ color: "var(--ieq-text)" }}>Servers</h1>

      <div className="flex flex-col gap-3">
        {data?.services.map(svc => (
          <div key={svc.service_id}
            style={{ background: "var(--ieq-card)", border: "1px solid var(--ieq-border)", borderRadius: 10 }}
            className="p-4">

            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 rounded-full"
                  style={{ background: STATUS_COLOR[svc.status] ?? "var(--ieq-muted)" }} />
                <span className="font-medium text-sm">{svc.display_name}</span>
                <span className="text-xs capitalize px-1.5 py-0.5 rounded"
                  style={{ background: "var(--ieq-surface)", color: "var(--ieq-dim)" }}>
                  {svc.status}
                </span>
              </div>
              <button onClick={() => rediscover(svc.service_id).then(() => mutate())}
                className="p-1.5 rounded hover:opacity-80 transition-opacity"
                style={{ color: "var(--ieq-dim)" }} title="Rediscover">
                <RefreshCw size={14} />
              </button>
            </div>

            <div className="text-xs" style={{ color: "var(--ieq-dim)" }}>
              {svc.models.length} models · {svc.loras.length} LoRAs
            </div>

            {Object.keys(svc.capabilities).length > 0 && (
              <div className="flex flex-wrap gap-1 mt-2">
                {Object.keys(svc.capabilities).map(cap => (
                  <span key={cap} className="text-[10px] px-1.5 py-0.5 rounded"
                    style={{ background: "var(--ieq-surface)", color: "var(--ieq-accent)" }}>
                    {cap}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
