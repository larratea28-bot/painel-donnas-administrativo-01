import React, { useEffect, useMemo, useRef, useState } from "react";
import { Plus, RefreshCw, Search, LogOut, Activity, Power, Bell, BellOff, Sun, Moon, Settings } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { toast } from "sonner";
import ProjectRow from "@/components/ProjectRow";
import ProjectModal from "@/components/ProjectModal";
import SettingsModal from "@/components/SettingsModal";
import { ensureNotificationPermission, playAlertBeep, showNotification } from "@/lib/alerts";

const SEEN_ALERTS_KEY = "donnas_seen_alerts_v1";

function loadSeen() {
  try { return new Set(JSON.parse(localStorage.getItem(SEEN_ALERTS_KEY) || "[]")); }
  catch { return new Set(); }
}
function saveSeen(set) {
  try { localStorage.setItem(SEEN_ALERTS_KEY, JSON.stringify([...set])); } catch {}
}

export default function Dashboard() {
  const { user, logout } = useAuth();
  const { theme, toggle: toggleTheme } = useTheme();
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [modalOpen, setModalOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [notifPerm, setNotifPerm] = useState(typeof Notification !== "undefined" ? Notification.permission : "unsupported");
  const [notifDisabled, setNotifDisabled] = useState(() => {
    try { return localStorage.getItem("donnas_notif_disabled") === "1"; } catch { return false; }
  });
  const seenAlertsRef = useRef(loadSeen());

  const fetchProjects = async () => {
    try {
      const { data } = await api.get("/projects");
      setProjects((prev) => {
        // Detect new alerts BEFORE replacing state
        checkForNewAlerts(data);
        return data;
      });
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const checkForNewAlerts = (incoming) => {
    if (notifDisabled) return; // usuário desligou alertas
    const seen = seenAlertsRef.current;
    let changed = false;
    incoming.forEach((p) => {
      [["alert_1m_at", "fora do ar", 1], ["alert_3m_at", "ainda offline há 3 min", 2]].forEach(([field, label, severity]) => {
        const ts = p[field];
        if (!ts) return;
        const key = `${p.id}:${field}:${ts}`;
        if (seen.has(key)) return;
        seen.add(key);
        changed = true;
        playAlertBeep(severity);
        const title = severity >= 2 ? `🚨 ${p.name} ainda offline` : `⚠️ ${p.name} caiu`;
        const body = `${p.site_url} — ${label}`;
        showNotification(title, body, { tag: `${p.id}-${field}` });
        toast.error(title, { description: body, duration: 8000 });
      });
    });
    if (changed) saveSeen(seen);
  };

  const toggleNotifications = async () => {
    if (notifDisabled) {
      // re-habilitar: precisa de permissão ainda
      const perm = await ensureNotificationPermission();
      setNotifPerm(perm);
      if (perm !== "granted") {
        toast.error("> permissão do navegador negada. ative nas configurações do site.");
        return;
      }
      localStorage.setItem("donnas_notif_disabled", "0");
      setNotifDisabled(false);
      toast.success("> alertas religados");
    } else {
      // desligar (mantém permissão do browser mas não dispara nada)
      localStorage.setItem("donnas_notif_disabled", "1");
      setNotifDisabled(true);
      toast.message("> alertas desligados neste painel");
    }
  };

  useEffect(() => {
    fetchProjects();
    const interval = setInterval(fetchProjects, 10000); // refresh status display + check for alerts
    return () => clearInterval(interval);
  }, []);

  const enableNotifications = async () => {
    const perm = await ensureNotificationPermission();
    setNotifPerm(perm);
    if (perm === "granted") {
      playAlertBeep(1);
      toast.success("> alertas ativados — você será avisado quando algo cair");
    } else if (perm === "denied") {
      toast.error("> permissão negada. ative manualmente nas configurações do navegador.");
    } else if (perm === "unsupported") {
      toast.error("> navegador não suporta notificações nativas");
    }
  };

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return projects.filter((p) => {
      if (filter === "online" && p.status !== "online") return false;
      if (filter === "offline" && p.status !== "offline") return false;
      if (!q) return true;
      return (
        p.name?.toLowerCase().includes(q) ||
        p.site_url?.toLowerCase().includes(q) ||
        p.category?.toLowerCase().includes(q) ||
        p.notes?.toLowerCase().includes(q)
      );
    });
  }, [projects, search, filter]);

  const onlineCount = projects.filter(p => p.status === "online").length;
  const offlineCount = projects.filter(p => p.status === "offline").length;
  const unknownCount = projects.filter(p => p.status !== "online" && p.status !== "offline").length;

  const refreshAll = async () => {
    setRefreshing(true);
    try {
      await api.post("/projects/check-all");
      await fetchProjects();
      toast.success("> varredura completa");
    } catch {
      toast.error("> falha na varredura");
    } finally {
      setRefreshing(false);
    }
  };

  const onSave = async (form) => {
    if (editing) {
      const { data } = await api.put(`/projects/${editing.id}`, form);
      setProjects((prev) => prev.map((p) => (p.id === data.id ? data : p)));
      toast.success("> projeto atualizado");
    } else {
      const { data } = await api.post("/projects", form);
      setProjects((prev) => [data, ...prev]);
      toast.success("> projeto registrado");
    }
  };

  return (
    <div style={{ position: "relative", zIndex: 1, minHeight: "100vh" }}>
      {/* ---------- HEADER ---------- */}
      <header style={{ borderBottom: "1px solid var(--border)", padding: "20px 32px", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 16 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <img src="/donnas-logo.png" alt="Donnas" style={{ height: 42, objectFit: "contain", filter: "drop-shadow(0 0 12px rgba(16,185,129,0.35))" }} />
          <div>
            <div className="brutalist-h" style={{ fontSize: 16, letterSpacing: "0.06em" }}>ADMINISTRATIVO DONNAS</div>
            <div style={{ fontSize: 10, color: "var(--text-3)", letterSpacing: "0.2em", textTransform: "uppercase" }}>
              user: {user?.username || "—"} · session active
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <button onClick={toggleTheme} className="btn-ghost" data-testid="theme-toggle-btn" title={theme === "dark" ? "Modo claro" : "Modo escuro"} style={{ padding: "8px 10px" }}>
            {theme === "dark" ? <Sun size={12} /> : <Moon size={12} />}
          </button>
          <button onClick={() => setSettingsOpen(true)} className="btn-ghost" data-testid="settings-btn" title="Configurações" style={{ padding: "8px 10px" }}>
            <Settings size={12} />
          </button>
          {notifPerm !== "granted" ? (
            <button onClick={enableNotifications} className="btn-ghost" data-testid="enable-alerts-btn" style={{ display: "flex", alignItems: "center", gap: 6, color: "#f59e0b", borderColor: "#3f2c0a" }} title="Ativar notificações de queda">
              <BellOff size={12} /> ATIVAR ALERTAS
            </button>
          ) : (
            <span className="btn-ghost" data-testid="alerts-on-indicator" style={{ display: "flex", alignItems: "center", gap: 6, color: "#10b981", borderColor: "#0d3a2c", cursor: "default" }} title="Notificações ativas">
              <Bell size={12} /> ALERTAS ATIVOS
            </span>
          )}
          <button onClick={refreshAll} disabled={refreshing} className="btn-ghost" data-testid="refresh-all-btn" style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <RefreshCw size={12} className={refreshing ? "spin" : ""} /> {refreshing ? "VARRENDO…" : "REFRESH ALL"}
          </button>
          <button onClick={() => { setEditing(null); setModalOpen(true); }} className="btn-primary" data-testid="new-project-btn" style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <Plus size={14} /> NOVO PROJETO
          </button>
          <button onClick={logout} className="btn-ghost" data-testid="logout-btn" title="Logout" style={{ padding: "8px 10px" }}>
            <LogOut size={12} />
          </button>
        </div>
      </header>

      {/* ---------- STATS BAR ---------- */}
      <section style={{ padding: "20px 32px", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12, borderBottom: "1px solid var(--border)" }}>
        <Stat label="TOTAL" value={projects.length} icon={<Activity size={14} />} color="var(--text)" testId="stat-total" />
        <Stat label="ONLINE" value={onlineCount} icon={<Activity size={14} />} color="#10b981" testId="stat-online" />
        <Stat label="OFFLINE" value={offlineCount} icon={<Power size={14} />} color="#ef4444" testId="stat-offline" />
        <Stat label="AGUARDANDO" value={unknownCount} icon={<RefreshCw size={14} />} color="var(--text-3)" testId="stat-unknown" />
      </section>

      {/* ---------- TOOLBAR ---------- */}
      <section style={{ padding: "20px 32px 14px", display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <div style={{ position: "relative", flex: 1, minWidth: 220, maxWidth: 480 }}>
          <Search size={14} style={{ position: "absolute", top: 12, left: 12, color: "var(--text-3)" }} />
          <input
            data-testid="search-input"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="buscar projeto, url, categoria..."
            style={{
              background: "var(--bg-2)", border: "1px solid var(--border)", color: "var(--text)",
              fontFamily: "JetBrains Mono", fontSize: 12, padding: "10px 12px 10px 36px", width: "100%", outline: "none"
            }}
            onFocus={(e) => { e.target.style.borderColor = "#10b981"; }}
            onBlur={(e) => { e.target.style.borderColor = "var(--border)"; }}
          />
        </div>
        <div style={{ display: "flex", gap: 4 }}>
          {[
            { k: "all", l: "TODOS" },
            { k: "online", l: "ONLINE" },
            { k: "offline", l: "OFFLINE" },
          ].map((f) => (
            <button
              key={f.k}
              onClick={() => setFilter(f.k)}
              className={filter === f.k ? "btn-primary" : "btn-ghost"}
              data-testid={`filter-${f.k}`}
              style={{ fontSize: 10, padding: "8px 12px" }}
            >
              {f.l}
            </button>
          ))}
        </div>
      </section>

      {/* ---------- GRID ---------- */}
      <main style={{ padding: "12px 32px 48px" }}>
        {loading ? (
          <div style={{ color: "var(--text-3)", padding: 40, textAlign: "center", fontFamily: "JetBrains Mono" }}>
            <span>{`> carregando inventário`}</span><span className="caret" />
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState onAdd={() => { setEditing(null); setModalOpen(true); }} hasProjects={projects.length > 0} />
        ) : (
          <div data-testid="projects-grid" style={{ border: "1px solid var(--border)", background: "var(--surface)", overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontFamily: "JetBrains Mono", fontSize: 12 }}>
              <thead>
                <tr style={{ background: "var(--bg-2)", textTransform: "uppercase", letterSpacing: "0.15em", fontSize: 9, color: "var(--text-3)" }}>
                  <th style={{ padding: "10px 12px", textAlign: "center", fontWeight: 700, width: 110 }}>Status</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 700 }}>Projeto</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 700 }}>URL</th>
                  <th style={{ padding: "10px 12px", textAlign: "center", fontWeight: 700, width: 90 }}>Check</th>
                  <th style={{ padding: "10px 12px", textAlign: "center", fontWeight: 700, width: 110 }}>Encerra</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 700, width: 240 }}>Credenciais</th>
                  <th style={{ padding: "10px 12px", textAlign: "center", fontWeight: 700, width: 280 }}>Ações</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((p) => (
                  <ProjectRow
                    key={p.id}
                    project={p}
                    onChanged={(updated) => setProjects((prev) => prev.map((x) => x.id === updated.id ? updated : x))}
                    onEdit={(proj) => { setEditing(proj); setModalOpen(true); }}
                    onDelete={(id) => setProjects((prev) => prev.filter((x) => x.id !== id))}
                  />
                ))}
              </tbody>
            </table>
            <style>{`
              .spin { animation: spin 0.9s linear infinite; }
              @keyframes spin { to { transform: rotate(360deg); } }
              @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
              }
              @keyframes alert-pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.4; }
              }
            `}</style>
          </div>
        )}
      </main>

      <footer style={{ borderTop: "1px solid var(--border)", padding: "16px 32px", fontSize: 10, color: "var(--text-3)", letterSpacing: "0.18em", textTransform: "uppercase", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <span>vault // health monitor running · check every 30s</span>
        <span>encrypted at rest · fernet aes-128</span>
      </footer>

      <ProjectModal
        open={modalOpen}
        initial={editing}
        onClose={() => setModalOpen(false)}
        onSave={onSave}
      />
      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
      />
    </div>
  );
}

function Stat({ label, value, icon, color, testId }) {
  return (
    <div data-testid={testId} style={{
      background: "var(--bg-2)", border: "1px solid var(--border)", padding: "14px 16px",
      display: "flex", alignItems: "center", justifyContent: "space-between",
    }}>
      <div>
        <div style={{ fontSize: 10, letterSpacing: "0.22em", color: "var(--text-3)", textTransform: "uppercase" }}>{label}</div>
        <div className="brutalist-h" style={{ fontSize: 26, color, marginTop: 2 }}>{String(value).padStart(2, "0")}</div>
      </div>
      <div style={{ color, opacity: 0.7 }}>{icon}</div>
    </div>
  );
}

function EmptyState({ onAdd, hasProjects }) {
  return (
    <div style={{ border: "1px dashed var(--border)", padding: 64, textAlign: "center", display: "flex", flexDirection: "column", gap: 14, alignItems: "center" }}>
      <div style={{ fontSize: 12, color: "var(--text-3)", letterSpacing: "0.2em", textTransform: "uppercase" }}>
        {hasProjects ? "> nenhum projeto corresponde aos filtros" : "> o vault está vazio. comece registrando seu primeiro projeto."}
      </div>
      {!hasProjects && (
        <button onClick={onAdd} className="btn-primary" data-testid="empty-add-btn" style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <Plus size={14} /> REGISTRAR PROJETO
        </button>
      )}
    </div>
  );
}
