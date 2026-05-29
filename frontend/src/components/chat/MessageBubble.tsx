"use client";
import type { Message } from "@/hooks/useChat";

const MarkdownRenderer = ({ text }: { text: string }) => {
  // Simple markdown rendering
  const lines = text.split("\n");
  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {lines.map((line, i) => {
        if (line.startsWith("```")) {
          return null;
        }
        if (line.startsWith("# ")) {
          return (
            <h3 key={i} className="font-bold text-base">
              {line.slice(2)}
            </h3>
          );
        }
        if (line.startsWith("## ")) {
          return (
            <h4 key={i} className="font-semibold">
              {line.slice(3)}
            </h4>
          );
        }
        if (line.startsWith("- ")) {
          return (
            <li key={i} className="ml-4">
              {line.slice(2)}
            </li>
          );
        }
        if (line.startsWith("> ")) {
          return (
            <blockquote key={i} className="border-l-2 pl-3" style={{ borderColor: "var(--ieq-accent)" }}>
              {line.slice(2)}
            </blockquote>
          );
        }
        return line.trim() ? (
          <p key={i}>{line}</p>
        ) : (
          <div key={i} className="h-2" />
        );
      })}
    </div>
  );
};

export default function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        style={{
          background: isUser ? "var(--ieq-accent)" : "var(--ieq-card)",
          color: isUser ? "#fff" : "var(--ieq-text)",
          maxWidth: "80%",
        }}
        className="rounded-lg px-3 py-2">
        {isUser ? (
          <p className="text-sm">{message.content}</p>
        ) : (
          <MarkdownRenderer text={message.content} />
        )}
      </div>
    </div>
  );
}
