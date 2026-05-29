"use client";
import useSWR from "swr";
import { getActivity } from "@/lib/api";
import { MessageSquare, Image, Upload, Zap } from "lucide-react";

const ICON: Record<string, React.ElementType> = {
  chat_message:    MessageSquare,
  image_generated: Image,
  file_uploaded:   Upload,
};

function fmt(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export default function ActivitySection() {
  const { data } = useSWR("/ieq/activity", getActivity, { refreshInterval: 5000 });

  return (
    <div className="flex-1 overflow-y-auto p-4 pb-20 md:pb-4">
      <h1 className="text-lg font-semibold mb-4" style={{ color: "var(--ieq-text)" }}>Activity</h1>

      <div className="flex flex-col gap-2">
        {data?.events.length === 0 && (
          <p className="text-sm" style={{ color: "var(--ieq-muted)" }}>No activity yet.</p>
        )}
        {data?.events.map(ev => {
          const Icon = ICON[ev.event_type] ?? Zap;
          return (
            <div key={ev.id} className="flex items-start gap-3 py-2">
              <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0"
                style={{ background: "var(--ieq-card)", color: "var(--ieq-accent)" }}>
                <Icon size={14} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm truncate">{ev.title}</p>
                {ev.service_id && (
                  <p className="text-[11px]" style={{ color: "var(--ieq-muted)" }}>{ev.service_id}</p>
                )}
              </div>
              <span className="text-[11px] flex-shrink-0" style={{ color: "var(--ieq-muted)" }}>
                {fmt(ev.created_at)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
