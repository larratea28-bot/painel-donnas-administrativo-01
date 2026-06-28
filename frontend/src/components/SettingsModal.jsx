import React, { useEffect, useState } from "react";
import { Send, Save, CheckCircle2, AlertCircle, Bot, Eye, EyeOff } from "lucide-react";
import { api } from "@/lib/api";
import { toast } from "sonner";

export default function SettingsModal({ open, onClose }) {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [botToken, setBotToken] = useState("");
  const [chatId, setChatId] = useState("");
  const [hasToken, setHasToken] = useState(false);
  const [showToken, setShowToken] = useState(false);

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setShowToken(false);
    api.get("/settings/telegram").then(({ data }) => {
      setEnabled(!!data.enabled);
      setChatId(data.chat_id || "");
      setHasToken(!!data.has_token);
      setBotToken(data.bot_token || "");
    }).catch(() => {}).finally(() => setLoading(false));
  }, [open]);

  if (!open) return null;

  const handleTest = async () => {
    setTesting(true);
    try {
      const payload = {};
      if (botToken.trim()) payload.bot_token = botToken.trim();
      if (chatId.trim()) payload.chat_id = chatId.trim();
      await api.post("/settings/telegram/test", payload);
      toast.success("> mensagem de teste enviada ao telegram", { description: "verifique o grupo" });
    } catch (e) {
      const msg = e?.response?.data?.detail || "falha ao testar";
      toast.error(`> ${msg}`);
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const payload = { enabled, chat_id: chatId.trim() || null };
      if (botToken.trim()) payload.bot_token = botToken.trim();
      const { data } = await api.put("/settings/telegram", payload);
      setHasToken(!!data.has_token);
      setBotToken("");
      toast.success("> configurações salvas");
    } catch (e) {
      const msg = e?.response?.data?.detail || "falha ao salvar";
      toast.error(`> ${msg}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()} data-testid="settings-modal">
      <div className="modal-panel fade-up">
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
          <Bot size={22} color="#10b981" />
          <h2 className="brutalist-h" style={{ fontSize: 20, margin: 0 }}>CONFIGURAÇÕES</h2>
        </div>
        <p style={{ color: "var(--text-2)", fontSize: 11, marginBottom: 22, letterSpacing: "0.1em" }}>
          {`> integrações & alertas externos`}
        </p>

        {/* ---------- Telegram ---------- */}
        <div style={{ border: "1px solid var(--border)", padding: "18px 20px", background: "var(--surface)", position: "relative" }}>
          <div style={{ position: "absolute", top: 0, left: 0, bottom: 0, width: 2, background: "#10b981" }} />
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
            <div className="brutalist-h" style={{ fontSize: 14, letterSpacing: "0.06em" }}>TELEGRAM BOT</div>
            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 10, color: "var(--text-3)", letterSpacing: "0.2em", textTransform: "uppercase", cursor: "pointer" }} data-testid="tg-enabled-toggle">
              <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} style={{ width: 16, height: 16, accentColor: "#10b981", cursor: "pointer" }} />
              {enabled ? "ATIVO" : "DESLIGADO"}
            </label>
          </div>

          {loading ? (
            <div style={{ color: "var(--text-3)", fontSize: 11, padding: 12 }}>{"> carregando…"}</div>
          ) : (
            <>
              <div style={{ display: "grid", gap: 14 }}>
                <div className="field">
                  <label>
                    Bot Token
                    {hasToken && (
                      <span style={{ marginLeft: 10, color: "#10b981", display: "inline-flex", alignItems: "center", gap: 4, fontSize: 9 }}>
                        <CheckCircle2 size={10} /> CONFIGURADO
                      </span>
                    )}
                  </label>
                  <div style={{ position: "relative" }}>
                    <input
                      type={showToken ? "text" : "password"}
                      value={botToken}
                      onChange={(e) => setBotToken(e.target.value)}
                      placeholder={hasToken ? "•••••••••••••••• (já configurado)" : "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"}
                      data-testid="tg-token-input"
                      autoComplete="off"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                      name={`tg-bot-token-${Math.random().toString(36).slice(2, 8)}`}
                      data-lpignore="true"
                      data-form-type="other"
                      readOnly
                      onFocus={(e) => e.target.removeAttribute("readonly")}
                      style={{ paddingRight: 40 }}
                    />
                    <button
                      type="button"
                      onClick={() => setShowToken(!showToken)}
                      data-testid="tg-token-toggle"
                      title={showToken ? "Esconder" : "Mostrar"}
                      style={{
                        position: "absolute", right: 8, top: "50%", transform: "translateY(-50%)",
                        background: "transparent", border: "none", color: "var(--text-3)", cursor: "pointer",
                        padding: 4, display: "flex", alignItems: "center",
                      }}
                    >
                      {showToken ? <EyeOff size={14} /> : <Eye size={14} />}
                    </button>
                  </div>
                </div>
                <div className="field">
                  <label>Chat ID do grupo</label>
                  <input
                    value={chatId}
                    onChange={(e) => setChatId(e.target.value)}
                    placeholder="-1001234567890"
                    data-testid="tg-chatid-input"
                    autoComplete="off"
                    spellCheck={false}
                  />
                </div>
              </div>

              <div style={{ marginTop: 14, padding: 12, background: "var(--bg-2)", border: "1px dashed var(--border)", fontSize: 11, color: "var(--text-2)", lineHeight: 1.6 }}>
                <div style={{ display: "flex", alignItems: "flex-start", gap: 8 }}>
                  <AlertCircle size={12} style={{ marginTop: 2, flexShrink: 0, color: "var(--text-3)" }} />
                  <div>
                    <strong style={{ color: "var(--text)" }}>Como obter:</strong>
                    <br />• Token: crie um bot em <code>@BotFather</code> → comando <code>/newbot</code>
                    <br />• Chat ID: adicione o bot ao grupo, mande qualquer msg lá, então acesse:
                    <br /><code style={{ fontSize: 10, wordBreak: "break-all" }}>https://api.telegram.org/bot&lt;TOKEN&gt;/getUpdates</code>
                    <br />→ procure por <code>"chat":{`{"id": -100...}`}</code>
                  </div>
                </div>
              </div>

              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end", marginTop: 18 }}>
                <button onClick={handleTest} className="btn-ghost" disabled={testing || (!chatId.trim() || (!botToken.trim() && !hasToken))} data-testid="tg-test-btn" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Send size={12} /> {testing ? "ENVIANDO…" : "TESTAR"}
                </button>
                <button onClick={handleSave} className="btn-primary" disabled={saving} data-testid="tg-save-btn" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Save size={12} /> {saving ? "SALVANDO…" : "SALVAR"}
                </button>
              </div>
            </>
          )}
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 18 }}>
          <button onClick={onClose} className="btn-ghost" data-testid="settings-close">FECHAR</button>
        </div>
      </div>
    </div>
  );
}
