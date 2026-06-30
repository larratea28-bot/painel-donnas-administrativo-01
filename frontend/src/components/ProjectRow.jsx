import React, { useState } from "react";
import { ExternalLink, KeyRound, Pencil, Trash2, RefreshCw, Copy, Eye, EyeOff, AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";

function timeAgo(iso) {
  if (!iso) return "—";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return `${Math.floor(diff)}s`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
  return `${Math.floor(diff / 86400)}d`;
}

function formatBR(iso) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-");
  if (!y || !m || !d) return iso;
  return `${d}/${m}/${y}`;
}

function deadlineStatus(days, expired) {
  if (days == null) return null;
  if (expired) return { label: "ENCERRADO", color: "#52525b", bg: "#27272a22" };
  if (days <= 2) return { label: "URGENTE", color: "#ef4444", bg: "#ef444422" };
  if (days <= 7) return { label: "PERTO", color: "#f59e0b", bg: "#f59e0b22" };
  return { label: "ABERTO", color: "#10b981", bg: "#10b98122" };
}

export default function ProjectRow({ project, onChanged, onEdit, onDelete }) {
  const [revealed, setRevealed] = useState(false);
  const [pinging, setPinging] = useState(false);
  const accent = project.color || "#10b981";

  const copy = async (text, label) => {
    if (!text) { toast.error(`> ${label} não definido`); return; }
    try { await navigator.clipboard.writeText(text); toast.success(`> ${label} copiado`); }
    catch { toast.error("> falha no clipboard"); }
  };

  const openAdmin = async () => {
    if (!project.admin_url) { toast.error("> URL do admin não cadastrada"); return; }
    window.open(project.admin_url, "_blank", "noopener,noreferrer");
    if (project.password) {
      try {
        await navigator.clipboard.writeText(project.password);
        toast.success("> senha copiada. cole no painel.", {
          description: project.username ? `user: ${project.username}` : undefined,
        });
      } catch { toast.warning("> aba aberta. (clipboard sem permissão)"); }
    } else { toast.message("> abrindo admin"); }
  };

  const openSite = () => {
    let url = project.site_url;
    if (!/^https?:\/\//i.test(url)) url = "https://" + url;
    window.open(url, "_blank", "noopener,noreferrer");
  };

  const copySiteUrl = async () => {
    let url = project.site_url;
    if (!/^https?:\/\//i.test(url)) url = "https://" + url;
    try { await navigator.clipboard.writeText(url); toast.success("> url do site copiada"); }
    catch { toast.error("> falha ao copiar url"); }
  };

  const ping = async () => {
    setPinging(true);
    try {
      const { data } = await api.post(`/projects/${project.id}/check`);
      onChanged && onChanged(data);
      toast.success(`> ${data.status === "online" ? "online" : "offline"} (${data.response_time_ms ?? "—"}ms)`);
    } catch { toast.error("> falha ao verificar"); }
    finally { setPinging(false); }
  };

  const remove = async () => {
    if (!window.confirm(`Excluir "${project.name}" da vault?`)) return;
    try {
      await api.delete(`/projects/${project.id}`);
      onDelete && onDelete(project.id);
      toast.success("> projeto removido");
    } catch { toast.error("> falha ao excluir"); }
  };

  const statusColor = project.status === "online" ? "#10b981" : project.status === "offline" ? "#ef4444" : "var(--text-3)";
  const statusLabel = project.status === "online" ? "ONLINE" : project.status === "offline" ? "OFFLINE" : "AGUARDANDO";

  return (
    <tr data-testid={`project-row-${project.id}`} style={{ borderTop: "1px solid var(--border)" }}>
      {/* Status + alerta */}
      <td style={td("center")}>
        <div style={{ display: "inline-flex", flexDirection: "column", alignItems: "center", gap: 2 }}>
          <span data-testid={`project-status-${project.id}`} style={{
            display: "inline-flex", alignItems: "center", gap: 6,
            color: statusColor, fontSize: 9, letterSpacing: "0.15em", fontFamily: "Space Mono", fontWeight: 700,
          }}>
            <span style={{
              width: 7, height: 7, background: statusColor,
              animation: project.status === "online" ? "pulse 1.6s ease-in-out infinite" : "none",
            }} />
            {statusLabel}
          </span>
          {project.status === "offline" && project.alert_3m_at && (
            <span data-testid={`alert-3m-${project.id}`} style={{ display: "inline-flex", alignItems: "center", gap: 3, color: "#ef4444", fontSize: 8, fontFamily: "Space Mono", fontWeight: 700, animation: "alert-pulse 1.2s ease-in-out infinite" }}>
              <AlertTriangle size={9} /> 3M
            </span>
          )}
          {project.status === "offline" && project.alert_1m_at && !project.alert_3m_at && (
            <span data-testid={`alert-1m-${project.id}`} style={{ display: "inline-flex", alignItems: "center", gap: 3, color: "#f59e0b", fontSize: 8, fontFamily: "Space Mono", fontWeight: 700 }}>
              <AlertTriangle size={9} /> OFF
            </span>
          )}
        </div>
      </td>

      {/* Nome + categoria */}
      <td style={td("left", "var(--text)")}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ width: 3, height: 22, background: accent, flexShrink: 0 }} />
          <div>
            <div style={{ fontWeight: 700, fontSize: 12 }}>{project.name}</div>
            {project.category && (
              <div style={{ fontSize: 9, color: "var(--text-3)", letterSpacing: "0.1em", textTransform: "uppercase", marginTop: 2 }}>{project.category}</div>
            )}
          </div>
        </div>
      </td>

      {/* URL site (truncada) */}
      <td style={td("left", "var(--text-2)")}>
        <div style={{ maxWidth: 240, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontSize: 11 }}>{project.site_url}</div>
      </td>

      {/* Último check + tempo de resposta */}
      <td style={td("center", "var(--text-3)")}>
        <div style={{ fontSize: 10 }}>{timeAgo(project.last_checked)}</div>
        {project.response_time_ms != null && project.status === "online" && (
          <div style={{ fontSize: 9, color: "var(--text-3)", marginTop: 2 }}>{project.response_time_ms}ms</div>
        )}
      </td>

      {/* Encerramento + dias */}
      <td style={td("center")}>
        {project.deadline ? (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
            <div style={{ fontSize: 10, color: "var(--text-2)" }}>{formatBR(project.deadline)}</div>
            {(() => {
              const st = deadlineStatus(project.days_remaining, project.expired);
              return st ? (
                <span style={{
                  display: "inline-block", padding: "2px 6px",
                  color: st.color, background: st.bg, border: `1px solid ${st.color}55`,
                  fontSize: 8, letterSpacing: "0.15em", fontWeight: 700,
                }}>
                  {project.expired ? "ENCERRADO" : `${project.days_remaining}d · ${st.label}`}
                </span>
              ) : null;
            })()}
          </div>
        ) : <span style={{ color: "var(--text-3)", fontSize: 11 }}>—</span>}
      </td>


      {/* Credenciais */}
      <td style={td("left")}>
        {(project.username || project.password) ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 11 }}>
            {project.username && (
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <span style={{ color: "var(--text-3)", fontSize: 9, width: 28 }}>user</span>
                <code style={{ color: "var(--text)" }}>{project.username}</code>
                <button onClick={() => copy(project.username, "usuário")} className="btn-ghost" style={{ padding: "1px 5px", fontSize: 9 }} data-testid={`copy-user-${project.id}`}>
                  <Copy size={9} />
                </button>
              </div>
            )}
            {project.password && (
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <span style={{ color: "var(--text-3)", fontSize: 9, width: 28 }}>pass</span>
                <code style={{ color: "var(--text)", fontFamily: "JetBrains Mono", letterSpacing: revealed ? "0.02em" : "0.2em" }}>
                  {revealed ? project.password : "••••••"}
                </code>
                <button onClick={() => setRevealed(!revealed)} className="btn-ghost" style={{ padding: "1px 5px", fontSize: 9 }} data-testid={`reveal-pass-${project.id}`}>
                  {revealed ? <EyeOff size={9} /> : <Eye size={9} />}
                </button>
                <button onClick={() => copy(project.password, "senha")} className="btn-ghost" style={{ padding: "1px 5px", fontSize: 9 }} data-testid={`copy-pass-${project.id}`}>
                  <Copy size={9} />
                </button>
              </div>
            )}
          </div>
        ) : <span style={{ color: "var(--text-3)", fontSize: 11 }}>—</span>}
      </td>

      {/* Ações */}
      <td style={td("center")}>
        <div style={{ display: "flex", gap: 4, justifyContent: "center", flexWrap: "wrap" }}>
          <button onClick={openAdmin} className="btn-primary" data-testid={`open-admin-${project.id}`} style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "5px 10px", fontSize: 10 }}>
            <KeyRound size={10} /> ADMIN
          </button>
          <button onClick={openSite} className="btn-ghost" data-testid={`open-site-${project.id}`} style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "5px 8px", fontSize: 10 }}>
            <ExternalLink size={10} /> SITE
          </button>
          <button onClick={copySiteUrl} className="btn-ghost" data-testid={`copy-site-${project.id}`} title="copiar URL" style={{ padding: "5px 6px" }}>
            <Copy size={10} />
          </button>
          <button onClick={ping} className="btn-ghost" disabled={pinging} data-testid={`ping-${project.id}`} title="verificar" style={{ padding: "5px 6px" }}>
            <RefreshCw size={10} className={pinging ? "spin" : ""} />
          </button>
          <button onClick={() => onEdit(project)} className="btn-ghost" data-testid={`edit-${project.id}`} title="editar" style={{ padding: "5px 6px" }}>
            <Pencil size={10} />
          </button>
          <button onClick={remove} className="btn-danger" data-testid={`delete-${project.id}`} title="excluir" style={{ padding: "5px 6px" }}>
            <Trash2 size={10} />
          </button>
        </div>
      </td>
    </tr>
  );
}

function td(align = "center", color = "var(--text-2)") {
  return { padding: "10px 12px", textAlign: align, color, verticalAlign: "middle" };
}
