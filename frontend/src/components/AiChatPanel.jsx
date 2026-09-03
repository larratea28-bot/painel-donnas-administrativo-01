import React, { useEffect, useRef, useState } from "react";
import { X, Trash2, Send, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { toast } from "sonner";

const SESSION_KEY = "concursos_ai_session";

function getSessionId() {
  let s = localStorage.getItem(SESSION_KEY);
  if (!s) {
    s = `s_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    localStorage.setItem(SESSION_KEY, s);
  }
  return s;
}

const SUGGESTIONS = [
  "Quais encerram esta semana?",
  "Quantos concursos abertos em MG?",
  "Qual tem mais vagas?",
  "Quais são urgentes (≤ 2 dias)?",
];

export default function AiChatPanel({ open, onClose }) {
  const [sessionId] = useState(getSessionId);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const scrollRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    (async () => {
      try {
        const { data } = await api.get(`/ai/history`, { params: { session_id: sessionId } });
        setMessages(data.messages || []);
      } catch {
        // ignore
      }
    })();
  }, [open, sessionId]);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages, sending]);

  const send = async (text) => {
    const msg = (text ?? input).trim();
    if (!msg || sending) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: msg }]);
    setSending(true);
    try {
      const { data } = await api.post(`/ai/chat`, { session_id: sessionId, message: msg });
      setMessages((prev) => [...prev, { role: "assistant", content: data.reply }]);
    } catch (e) {
      const detail = e?.response?.data?.detail || "falha no assistente";
      setMessages((prev) => [...prev, { role: "assistant", content: `[erro] ${detail}` }]);
    } finally {
      setSending(false);
    }
  };

  const clearHistory = async () => {
    if (!window.confirm("Limpar todo o histórico da conversa?")) return;
    try {
      await api.delete(`/ai/history`, { params: { session_id: sessionId } });
      setMessages([]);
      toast.success("> histórico limpo");
    } catch {
      toast.error("> falha ao limpar");
    }
  };

  if (!open) return null;

  return (
    <>
      <div
        onClick={onClose}
        style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.55)", backdropFilter: "blur(2px)", zIndex: 50 }}
        data-testid="ai-panel-backdrop"
      />
      <aside
        data-testid="ai-panel"
        style={{
          position: "fixed", top: 0, right: 0, height: "100vh", width: "min(460px, 100vw)",
          background: "var(--surface)", borderLeft: "1px solid var(--border)", zIndex: 51,
          display: "flex", flexDirection: "column", boxShadow: "-8px 0 40px rgba(16,185,129,0.08)",
        }}
      >
        <header style={{ padding: "18px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <Sparkles size={16} style={{ color: "#10b981" }} />
            <div>
              <div className="brutalist-h" style={{ fontSize: 14, color: "var(--text)", letterSpacing: "0.08em" }}>ASSISTENTE IA</div>
              <div style={{ fontSize: 9, color: "var(--text-3)", letterSpacing: "0.2em", textTransform: "uppercase" }}>gemini 3.1 pro · lê seus concursos</div>
            </div>
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <button onClick={clearHistory} className="btn-ghost" data-testid="ai-clear-btn" title="limpar histórico" style={{ padding: "6px 8px" }}>
              <Trash2 size={12} />
            </button>
            <button onClick={onClose} className="btn-ghost" data-testid="ai-close-btn" title="fechar" style={{ padding: "6px 8px" }}>
              <X size={12} />
            </button>
          </div>
        </header>

        <div ref={scrollRef} data-testid="ai-messages" style={{ flex: 1, overflowY: "auto", padding: "18px 20px", display: "flex", flexDirection: "column", gap: 12, fontFamily: "JetBrains Mono", fontSize: 12 }}>
          {messages.length === 0 && !sending && (
            <div style={{ color: "var(--text-3)", fontSize: 11, letterSpacing: "0.05em", lineHeight: 1.6 }}>
              <p>{`> pergunte sobre seus concursos cadastrados. exemplos:`}</p>
              <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 12 }}>
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => send(s)}
                    data-testid={`ai-suggest-${s.slice(0, 8)}`}
                    style={{
                      textAlign: "left", padding: "8px 10px", border: "1px solid var(--border)",
                      background: "var(--bg-2)", color: "var(--text-2)", fontFamily: "inherit", fontSize: 11,
                      cursor: "pointer", letterSpacing: "0.02em",
                    }}
                  >
                    {`> ${s}`}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div
              key={i}
              data-testid={`ai-msg-${m.role}-${i}`}
              style={{
                alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                maxWidth: "88%",
                background: m.role === "user" ? "#10b98122" : "var(--bg-2)",
                border: `1px solid ${m.role === "user" ? "#10b98155" : "var(--border)"}`,
                color: "var(--text)",
                padding: "10px 12px",
                whiteSpace: "pre-wrap",
                lineHeight: 1.5,
                wordBreak: "break-word",
              }}
            >
              <div style={{ fontSize: 9, letterSpacing: "0.2em", color: "var(--text-3)", marginBottom: 4, textTransform: "uppercase" }}>
                {m.role === "user" ? "você" : "ia"}
              </div>
              {m.content}
            </div>
          ))}
          {sending && (
            <div data-testid="ai-typing" style={{ alignSelf: "flex-start", color: "var(--text-3)", fontSize: 11, letterSpacing: "0.15em" }}>
              {"> pensando"}<span className="dots-pulse">...</span>
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => { e.preventDefault(); send(); }}
          style={{ padding: "14px 16px", borderTop: "1px solid var(--border)", display: "flex", gap: 8 }}
        >
          <input
            data-testid="ai-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="pergunte sobre seus concursos…"
            disabled={sending}
            style={{
              flex: 1, background: "var(--bg-2)", border: "1px solid var(--border)", color: "var(--text)",
              fontFamily: "JetBrains Mono", fontSize: 12, padding: "10px 12px", outline: "none",
            }}
          />
          <button type="submit" disabled={sending || !input.trim()} className="btn-primary" data-testid="ai-send-btn" style={{ padding: "8px 14px", display: "flex", alignItems: "center", gap: 6 }}>
            <Send size={12} /> {sending ? "…" : "ENVIAR"}
          </button>
        </form>
      </aside>
    </>
  );
}
