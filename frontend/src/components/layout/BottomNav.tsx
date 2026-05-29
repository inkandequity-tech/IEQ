"use client";
import { MessageSquare, Image, Activity, Server } from "lucide-react";
import type { Section } from "@/app/page";

const NAV = [
  { id: "chat"     as Section, icon: MessageSquare, label: "Chat"     },
  { id: "images"   as Section, icon: Image,         label: "Images"   },
  { id: "activity" as Section, icon: Activity,      label: "Activity" },
  { id: "servers"  as Section, icon: Server,        label: "Servers"  },
];

export default function BottomNav({ active, onChange }: {
  active: Section; onChange: (s: Section) => void;
}) {
  return (
    <nav className="fixed bottom-0 left-0 right-0 safe-bottom flex"
      style={{ background: "var(--ieq-surface)", borderTop: "1px solid var(--ieq-border)", zIndex: 50 }}>
      {NAV.map(({ id, icon: Icon, label }) => (
        <button key={id} onClick={() => onChange(id)}
          className="flex-1 flex flex-col items-center justify-center py-2 gap-0.5 transition-colors"
          style={{ color: active === id ? "var(--ieq-accent)" : "var(--ieq-dim)" }}>
          <Icon size={20} />
          <span className="text-[10px]">{label}</span>
        </button>
      ))}
    </nav>
  );
}
