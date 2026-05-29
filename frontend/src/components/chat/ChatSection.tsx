"use client";
import { useState, useRef, useEffect } from "react";
import useSWR from "swr";
import { Plus, Send, Zap } from "lucide-react";
import { listConversations, createConversation, getConversation } from "@/lib/api";
import { useChatConversation } from "@/hooks/useChat";
import ChatWindow from "./ChatWindow";

export default function ChatSection() {
  const { data: convList, mutate: mutateList } = useSWR("/ieq/conversations", listConversations, {
    refreshInterval: 5000,
  });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [title, setTitle] = useState("");

  const {
    messages,
    isStreaming,
    currentConversation,
    setCurrentConversation,
    sendMessage,
    lmstudioModels,
  } = useChatConversation(selectedId ?? undefined);

  const defaultModel = lmstudioModels[0]?.key ?? "";

  useEffect(() => {
    if (selectedId && !currentConversation) {
      getConversation(selectedId).then(setCurrentConversation);
    }
  }, [selectedId, currentConversation]);

  const handleNewChat = async () => {
    if (!title.trim() || !defaultModel) return;
    try {
      const conv = await createConversation(title, "lmstudio", defaultModel);
      setTitle("");
      setIsCreating(false);
      mutateList();
      setSelectedId(conv.id);
    } catch (err) {
      console.error("Failed to create conversation:", err);
    }
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Conversations Sidebar */}
      <div style={{ background: "var(--ieq-surface)", borderRight: "1px solid var(--ieq-border)" }}
        className="hidden md:flex md:w-64 flex-col">
        <div className="p-4 border-b" style={{ borderColor: "var(--ieq-border)" }}>
          <button
            onClick={() => setIsCreating(!isCreating)}
            style={{
              background: isCreating ? "var(--ieq-accent)" : "var(--ieq-card)",
              color: isCreating ? "#fff" : "var(--ieq-text)",
            }}
            className="w-full py-2 rounded-lg flex items-center justify-center gap-2 text-sm font-medium transition-colors hover:opacity-90">
            <Plus size={16} />
            New Chat
          </button>
        </div>

        {isCreating && (
          <div className="p-3 border-b" style={{ borderColor: "var(--ieq-border)" }}>
            <input
              autoFocus
              placeholder="Chat title..."
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleNewChat()}
              style={{ background: "var(--ieq-card)", color: "var(--ieq-text)", borderColor: "var(--ieq-border)" }}
              className="w-full px-2 py-1 rounded text-sm border mb-2"
            />
            <div className="flex gap-2">
              <button
                onClick={handleNewChat}
                disabled={!title.trim()}
                className="flex-1 px-2 py-1 rounded text-xs font-medium disabled:opacity-50"
                style={{ background: "var(--ieq-accent)", color: "#fff" }}>
                Create
              </button>
              <button
                onClick={() => { setTitle(""); setIsCreating(false); }}
                className="flex-1 px-2 py-1 rounded text-xs font-medium"
                style={{ background: "var(--ieq-card)", color: "var(--ieq-dim)" }}>
                Cancel
              </button>
            </div>
          </div>
        )}

        <div className="flex-1 overflow-y-auto">
          {convList?.conversations.map((conv) => (
            <button
              key={conv.id}
              onClick={() => setSelectedId(conv.id)}
              style={{
                background: selectedId === conv.id ? "var(--ieq-card)" : "transparent",
                borderLeft: selectedId === conv.id ? "3px solid var(--ieq-accent)" : "3px solid transparent",
                color: selectedId === conv.id ? "var(--ieq-accent)" : "var(--ieq-dim)",
              }}
              className="w-full text-left px-4 py-3 text-sm transition-colors hover:bg-opacity-50"
              style={{ background: selectedId === conv.id ? "var(--ieq-card)" : "transparent" }}>
              <div className="truncate font-medium">{conv.title}</div>
              <div className="text-[11px] opacity-60">{conv.model_key.split("/").pop()}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Chat Window or Empty State */}
      {selectedId && currentConversation ? (
        <ChatWindow
          conversation={currentConversation}
          messages={messages}
          isStreaming={isStreaming}
          lmstudioModels={lmstudioModels}
          onSendMessage={sendMessage}
        />
      ) : (
        <div className="flex-1 flex flex-col items-center justify-center p-4 gap-3"
          style={{ color: "var(--ieq-muted)" }}>
          <Zap size={32} />
          <p className="text-sm text-center">
            {convList?.conversations.length === 0
              ? "No conversations yet. Create one to get started."
              : "Select a conversation or create a new one."}
          </p>
        </div>
      )}
    </div>
  );
}
