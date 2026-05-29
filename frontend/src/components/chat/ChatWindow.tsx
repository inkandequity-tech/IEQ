"use client";
import { useState, useRef, useEffect } from "react";
import { Send } from "lucide-react";
import type { Message, Conversation } from "@/hooks/useChat";
import type { ModelResource } from "@/lib/api";
import MessageBubble from "./MessageBubble";

interface Props {
  conversation: Conversation;
  messages: Message[];
  isStreaming: boolean;
  lmstudioModels: ModelResource[];
  onSendMessage: (modelKey: string, message: string, temperature: number, onToken?: (t: string) => void) => Promise<void>;
}

export default function ChatWindow({
  conversation,
  messages,
  isStreaming,
  lmstudioModels,
  onSendMessage,
}: Props) {
  const [input, setInput] = useState("");
  const [temperature, setTemperature] = useState(0.7);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || isStreaming) return;
    const msg = input;
    setInput("");
    await onSendMessage(conversation.model_key, msg, temperature);
  };

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* Header */}
      <div
        style={{ background: "var(--ieq-surface)", borderBottom: "1px solid var(--ieq-border)" }}
        className="px-4 py-3 flex items-center justify-between">
        <div>
          <h2 className="font-semibold text-sm">{conversation.title}</h2>
          <p className="text-xs" style={{ color: "var(--ieq-dim)" }}>
            {conversation.model_key.split("/").pop()}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-xs" style={{ color: "var(--ieq-dim)" }}>
            Temperature:
            <input
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={temperature}
              onChange={(e) => setTemperature(parseFloat(e.target.value))}
              disabled={isStreaming}
              className="w-16"
            />
            {temperature.toFixed(1)}
          </label>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-3">
        {messages.length === 0 ? (
          <div className="flex-1 flex items-center justify-center" style={{ color: "var(--ieq-muted)" }}>
            <p className="text-sm">Start a conversation...</p>
          </div>
        ) : (
          messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
        )}
        {isStreaming && (
          <div
            style={{ background: "var(--ieq-card)" }}
            className="rounded-lg px-3 py-2 text-xs"
            style={{ color: "var(--ieq-dim)" }}>
            Thinking...
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div style={{ background: "var(--ieq-surface)", borderTop: "1px solid var(--ieq-border)" }} className="p-4">
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), handleSend())}
            placeholder="Message..."
            disabled={isStreaming}
            style={{ background: "var(--ieq-card)", color: "var(--ieq-text)", borderColor: "var(--ieq-border)" }}
            className="flex-1 px-3 py-2 rounded-lg text-sm border disabled:opacity-50"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isStreaming}
            style={{
              background: input.trim() && !isStreaming ? "var(--ieq-accent)" : "var(--ieq-card)",
              color: input.trim() && !isStreaming ? "#fff" : "var(--ieq-dim)",
            }}
            className="px-3 py-2 rounded-lg disabled:opacity-50 flex items-center justify-center">
            <Send size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
