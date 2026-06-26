import React, { useEffect, useMemo, useState } from "react";
import { Plus, Search, LogOut, Sun, Moon, Settings, Pencil, Trash2, ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { toast } from "sonner";
import SettingsModal from "@/components/SettingsModal";

function formatBR(iso) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-");
  if (!y || !m || !d) return iso;
  return `${d}/${m}/${y}`;
}
function isoFromBR(br) {
  if (!br) return "";
  // accept dd/mm/yyyy or dd-mm-yyyy or ddmmyyyy
  const digits = br.replace(/\D/g, "");
  if (digits.length !== 8) return "";
  const d = digits.slice(0, 2);
  const m = digits.slice(2, 4);
  const y = digits.slice(4, 8);
  return `${y}-${m}-${d}`;
}
function maskBRDate(input) {
  // Accepts any string, returns dd/mm/yyyy formatted (up to current input length)
  const digits = (input || "").replace(/\D/g, "").slice(0, 8);
  if (digits.length <= 2) return digits;
  if (digits.length <= 4) return `${digits.slice(0, 2)}/${digits.slice(2)}`;
  return `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4)}`;
}

function statusFor(days, expired) {
  if (expired) return { label: "ENCERRADO", color: "#52525b", bg: "#27272a22" };
  if (days <= 2) return { label: "URGENTE", color: "#ef4444", bg: "#ef444422" };
  if (days <= 7) return { label: "PERTO", color: "#f59e0b", bg: "#f59e0b22" };
  return { label: "ABERTO", color: "#10b981", bg: "#10b98122" };
}

export default function ConcursosPage() {
  const { user, logout } = useAuth();
  const { theme, toggle: toggleTheme } = useTheme();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("abertos"); // todos|abertos|encerrados
  const [editing, setEditing] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const fetchAll = async () => {
    try {
      const { data } = await api.get("/concursos");
      setItems(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
    const t = setInterval(fetchAll, 60000);
    return () => clearInterval(t);
  }, []);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((c) => {
      if (filter === "abertos" && c.expired) return false;
      if (filter === "encerrados" && !c.expired) return false;
      if (!q) return true;
      return (
        c.name.toLowerCase().includes(q) ||
        (c.uf || "").toLowerCase().includes(q)
      );
    });
  }, [items, search, filter]);

  const counts = useMemo(() => {
    const abertos = items.filter((c) => !c.expired).length;
    const urgentes = items.filter((c) => !c.expired && c.days_remaining <= 2).length;
    const tela_ok = items.filter((c) => c.tela_feita).length;
    return { abertos, urgentes, tela_ok, total: items.length };
  }, [items]);

  const onSave = async (form) => {
    if (editing) {
      const { data } = await api.put(`/concursos/${editing.id}`, form);
      setItems((prev) => prev.map((x) => (x.id === data.id ? data : x)));
      toast.success("> concurso atualizado");
    } else {
      const { data } = await api.post("/concursos", form);
      setItems((prev) => [data, ...prev]);
      toast.success("> concurso adicionado");
    }
    setModalOpen(false);
  };

  const onDelete = async (c) => {
    if (!window.confirm(`Excluir "${c.name}"?`)) return;
    try {
      await api.delete(`/concursos/${c.id}`);
      setItems((prev) => prev.filter((x) => x.id !== c.id));
      toast.success("> concurso removido");
    } catch {
      toast.error("> falha ao excluir");
    }
  };

  const toggleTela = async (c) => {
    try {
      const { data } = await api.put(`/concursos/${c.id}`, { tela_feita: !c.tela_feita });
      setItems((prev) => prev.map((x) => (x.id === data.id ? data : x)));
    } catch {
      toast.error("> falha ao atualizar");
    }
  };

  return (
    <div style={{ position: "relative", zIndex: 1, minHeight: "100vh" }}>
      {/* HEADER */}
      <header style={{ borderBottom: "1px solid var(--border)", padding: "20px 32px", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 16 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <img src="/donnas-logo.png" alt="Donnas" style={{ height: 42, objectFit: "contain", filter: "drop-shadow(0 0 12px rgba(16,185,129,0.35))" }} />
          <div>
            <div className="brutalist-h" style={{ fontSize: 16, letterSpacing: "0.06em", color: "var(--text)" }}>CONCURSOS DONNAS</div>
            <div style={{ fontSize: 10, color: "var(--text-3)", letterSpacing: "0.2em", textTransform: "uppercase" }}>
              user: {user?.username || "—"} · módulo concursos
            </div>
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <button onClick={toggleTheme} className="btn-ghost" data-testid="theme-toggle-btn" title="Tema" style={{ padding: "8px 10px" }}>
            {theme === "dark" ? <Sun size={12} /> : <Moon size={12} />}
          </button>
          <button onClick={() => setSettingsOpen(true)} className="btn-ghost" data-testid="settings-btn" title="Configurações" style={{ padding: "8px 10px" }}>
            <Settings size={12} />
          </button>
          <button onClick={() => { setEditing(null); setModalOpen(true); }} className="btn-primary" data-testid="new-concurso-btn" style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <Plus size={14} /> NOVO CONCURSO
          </button>
          <button onClick={logout} className="btn-ghost" data-testid="logout-btn" title="Logout" style={{ padding: "8px 10px" }}>
            <LogOut size={12} />
          </button>
        </div>
      </header>

      {/* STATS */}
      <section style={{ padding: "20px 32px", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px,1fr))", gap: 12, borderBottom: "1px solid var(--border)" }}>
        <Stat label="TOTAL" value={counts.total} color="var(--text)" testId="stat-total" />
        <Stat label="ABERTOS" value={counts.abertos} color="#10b981" testId="stat-open" />
        <Stat label="URGENTES (≤2D)" value={counts.urgentes} color="#ef4444" testId="stat-urgent" />
        <Stat label="TELA FEITA" value={counts.tela_ok} color="#10b981" testId="stat-tela" />
      </section>

      {/* TOOLBAR */}
      <section style={{ padding: "20px 32px 14px", display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <div style={{ position: "relative", flex: 1, minWidth: 220, maxWidth: 480 }}>
          <Search size={14} style={{ position: "absolute", top: 12, left: 12, color: "var(--text-3)" }} />
          <input
            data-testid="search-input"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="buscar por nome ou UF..."
            style={{ background: "var(--bg-2)", border: "1px solid var(--border)", color: "var(--text)", fontFamily: "JetBrains Mono", fontSize: 12, padding: "10px 12px 10px 36px", width: "100%", outline: "none" }}
          />
        </div>
        <div style={{ display: "flex", gap: 4 }}>
          {[
            { k: "todos", l: "TODOS" },
            { k: "abertos", l: "ABERTOS" },
            { k: "encerrados", l: "ENCERRADOS" },
          ].map((f) => (
            <button key={f.k} onClick={() => setFilter(f.k)} className={filter === f.k ? "btn-primary" : "btn-ghost"} data-testid={`filter-${f.k}`} style={{ fontSize: 10, padding: "8px 12px" }}>{f.l}</button>
          ))}
        </div>
      </section>

      {/* TABLE */}
      <main style={{ padding: "12px 32px 48px" }}>
        {loading ? (
          <div style={{ color: "var(--text-3)", padding: 40, textAlign: "center" }}>{`> carregando concursos`}</div>
        ) : filtered.length === 0 ? (
          <div style={{ border: "1px dashed var(--border)", padding: 50, textAlign: "center", color: "var(--text-3)", fontSize: 12, letterSpacing: "0.2em", textTransform: "uppercase" }}>
            {items.length === 0 ? "> nenhum concurso. clique em novo concurso." : "> nenhum resultado pros filtros atuais"}
          </div>
        ) : (
          <div style={{ border: "1px solid var(--border)", background: "var(--surface)", overflowX: "auto" }} data-testid="concursos-table">
            <table style={{ width: "100%", borderCollapse: "collapse", fontFamily: "JetBrains Mono", fontSize: 12 }}>
              <thead>
                <tr style={{ background: "var(--bg-2)", textTransform: "uppercase", letterSpacing: "0.15em", fontSize: 9, color: "var(--text-3)" }}>
                  <th style={th()}>#</th>
                  <th style={{ ...th(), textAlign: "left" }}>Concurso</th>
                  <th style={th()}>UF</th>
                  <th style={th()}>Início</th>
                  <th style={th()}>Encerra</th>
                  <th style={th()}>Dias</th>
                  <th style={th()}>Tela</th>
                  <th style={th()}>Valor</th>
                  <th style={th()}>Ações</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((c, idx) => {
                  const st = statusFor(c.days_remaining, c.expired);
                  return (
                    <tr key={c.id} data-testid={`concurso-row-${c.id}`} style={{ borderTop: "1px solid var(--border)" }}>
                      <td style={td("center", "var(--text-3)")}>{String(idx + 1).padStart(2, "0")}</td>
                      <td style={td("left", "var(--text)")}>
                        <div style={{ fontWeight: 700 }}>{c.name}</div>
                      </td>
                      <td style={td("center", "var(--text-2)")}>{c.uf || "—"}</td>
                      <td style={td("center", "var(--text-3)")}>{c.start_date ? formatBR(c.start_date) : "—"}</td>
                      <td style={td("center", "var(--text-2)")}>{formatBR(c.deadline)}</td>
                      <td style={td("center")}>
                        <span data-testid={`status-${c.id}`} style={{
                          display: "inline-block", padding: "3px 8px",
                          color: st.color, background: st.bg, border: `1px solid ${st.color}55`,
                          fontSize: 9, letterSpacing: "0.15em", fontWeight: 700,
                        }}>
                          {c.expired ? "ENCERRADO" : `${c.days_remaining}d · ${st.label}`}
                        </span>
                      </td>
                      <td style={td("center")}>
                        <button onClick={() => toggleTela(c)} data-testid={`tela-${c.id}`} title="alternar 'tela feita'" style={{
                          background: c.tela_feita ? "#10b98133" : "transparent",
                          border: `1px solid ${c.tela_feita ? "#10b981" : "var(--border)"}`,
                          color: c.tela_feita ? "#10b981" : "var(--text-3)",
                          padding: "3px 10px", fontSize: 10, fontFamily: "Space Mono", fontWeight: 700, cursor: "pointer", letterSpacing: "0.1em",
                        }}>
                          {c.tela_feita ? "✓ SIM" : "NÃO"}
                        </button>
                      </td>
                      <td style={td("right", "var(--text-2)")}>
                        {c.valor != null ? `R$ ${Number(c.valor).toFixed(2)}` : "—"}
                      </td>
                      <td style={td("center")}>
                        <div style={{ display: "flex", gap: 4, justifyContent: "center" }}>
                          <button onClick={() => { setEditing(c); setModalOpen(true); }} className="btn-ghost" data-testid={`edit-${c.id}`} title="editar" style={{ padding: "4px 6px" }}>
                            <Pencil size={11} />
                          </button>
                          <button onClick={() => onDelete(c)} className="btn-danger" data-testid={`delete-${c.id}`} title="excluir" style={{ padding: "4px 6px" }}>
                            <Trash2 size={11} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </main>

      <footer style={{ borderTop: "1px solid var(--border)", padding: "16px 32px", fontSize: 10, color: "var(--text-3)", letterSpacing: "0.18em", textTransform: "uppercase", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <span>concursos donnas · alertas diários ≤ 2 dias</span>
        <span>ordenado por data de encerramento ↑</span>
      </footer>

      <ConcursoModal open={modalOpen} initial={editing} onClose={() => setModalOpen(false)} onSave={onSave} />
      <SettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}

function th() {
  return { padding: "10px 12px", textAlign: "center", fontWeight: 700 };
}
function td(align = "center", color = "var(--text-2)") {
  return { padding: "10px 12px", textAlign: align, color, verticalAlign: "middle" };
}

function Stat({ label, value, color, testId }) {
  return (
    <div data-testid={testId} style={{ background: "var(--bg-2)", border: "1px solid var(--border)", padding: "14px 16px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
      <div>
        <div style={{ fontSize: 10, letterSpacing: "0.22em", color: "var(--text-3)", textTransform: "uppercase" }}>{label}</div>
        <div className="brutalist-h" style={{ fontSize: 26, color, marginTop: 2 }}>{String(value).padStart(2, "0")}</div>
      </div>
    </div>
  );
}

function ConcursoModal({ open, initial, onClose, onSave }) {
  const empty = { name: "", uf: "", deadline: "", tela_feita: false, valor: "" };
  const [form, setForm] = useState(empty);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!open) return;
    setErr("");
    if (initial) {
      setForm({
        ...empty,
        ...initial,
        // converte ISO (yyyy-mm-dd) -> BR (dd/mm/yyyy) só pra exibição no input
        start_date: initial.start_date ? formatBR(initial.start_date) : "",
        deadline: initial.deadline ? formatBR(initial.deadline) : "",
        valor: initial.valor != null ? String(initial.valor) : "",
      });
    } else {
      setForm(empty);
    }
  }, [open, initial]);

  if (!open) return null;
  const set = (k, v) => setForm({ ...form, [k]: v });

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    if (!form.name.trim() || !form.deadline) {
      setErr("Nome e data de encerramento são obrigatórios");
      return;
    }
    const deadline = isoFromBR(form.deadline);
    if (!deadline) {
      setErr("Data de encerramento inválida — use o formato dd/mm/aaaa");
      return;
    }
    let start_date = null;
    if (form.start_date && form.start_date.trim()) {
      start_date = isoFromBR(form.start_date);
      if (!start_date) {
        setErr("Data de início inválida — use o formato dd/mm/aaaa");
        return;
      }
    }
    setSaving(true);
    try {
      await onSave({
        name: form.name.trim(),
        uf: (form.uf || "").trim(),
        deadline,
        start_date,
        tela_feita: !!form.tela_feita,
        valor: form.valor ? parseFloat(form.valor) : null,
      });
    } catch (e2) {
      setErr(e2?.response?.data?.detail || "Erro ao salvar");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()} data-testid="concurso-modal">
      <div className="modal-panel fade-up">
        <h2 className="brutalist-h" style={{ fontSize: 20, margin: 0, marginBottom: 4 }}>
          {initial ? "EDITAR CONCURSO" : "NOVO CONCURSO"}
        </h2>
        <p style={{ color: "var(--text-2)", fontSize: 11, marginBottom: 22, letterSpacing: "0.1em" }}>
          {initial ? "> mutate registry entry" : "> register a new concurso"}
        </p>

        <form onSubmit={submit} style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label>Nome do Concurso<span className="req">*</span></label>
            <input data-testid="cn-name" value={form.name} onChange={(e) => set("name", e.target.value)} placeholder="ex: Prefeitura de Ipatinga" />
          </div>
          <div className="field">
            <label>UF</label>
            <input data-testid="cn-uf" value={form.uf} onChange={(e) => set("uf", e.target.value)} placeholder="MG / Nacional" />
          </div>
          <div className="field">
            <label>Início das Inscrições</label>
            <input
              data-testid="cn-start"
              type="text"
              inputMode="numeric"
              value={form.start_date}
              onChange={(e) => set("start_date", maskBRDate(e.target.value))}
              onPaste={(e) => {
                e.preventDefault();
                const txt = (e.clipboardData || window.clipboardData).getData("text");
                set("start_date", maskBRDate(txt));
              }}
              placeholder="dd/mm/aaaa"
              maxLength={10}
            />
          </div>
          <div className="field">
            <label>Encerramento<span className="req">*</span></label>
            <input
              data-testid="cn-deadline"
              type="text"
              inputMode="numeric"
              value={form.deadline}
              onChange={(e) => set("deadline", maskBRDate(e.target.value))}
              onPaste={(e) => {
                e.preventDefault();
                const txt = (e.clipboardData || window.clipboardData).getData("text");
                set("deadline", maskBRDate(txt));
              }}
              placeholder="dd/mm/aaaa"
              maxLength={10}
            />
          </div>
          <div className="field">
            <label>Valor da Inscrição (R$)</label>
            <input data-testid="cn-valor" type="number" step="0.01" min="0" value={form.valor} onChange={(e) => set("valor", e.target.value)} placeholder="0,00" />
          </div>
          <div className="field">
            <label>Tela Feita?</label>
            <button type="button" onClick={() => set("tela_feita", !form.tela_feita)} data-testid="cn-tela" style={{
              padding: "10px 12px", border: `1px solid ${form.tela_feita ? "#10b981" : "var(--border)"}`,
              background: form.tela_feita ? "#10b98133" : "var(--bg)",
              color: form.tela_feita ? "#10b981" : "var(--text-3)",
              fontFamily: "Space Mono", fontWeight: 700, fontSize: 12, letterSpacing: "0.1em", textTransform: "uppercase", cursor: "pointer", textAlign: "left",
            }}>
              {form.tela_feita ? "✓ SIM" : "NÃO"}
            </button>
          </div>

          {err && (
            <div data-testid="cn-error" style={{ gridColumn: "1 / -1", color: "#ef4444", fontSize: 12, borderLeft: "2px solid #ef4444", paddingLeft: 10 }}>
              [error] {err}
            </div>
          )}

          <div style={{ gridColumn: "1 / -1", display: "flex", gap: 10, justifyContent: "flex-end", marginTop: 8 }}>
            <button type="button" className="btn-ghost" onClick={onClose} data-testid="cn-cancel">CANCELAR</button>
            <button type="submit" className="btn-primary" disabled={saving} data-testid="cn-save">
              {saving ? "SALVANDO…" : initial ? "ATUALIZAR" : "CRIAR"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
