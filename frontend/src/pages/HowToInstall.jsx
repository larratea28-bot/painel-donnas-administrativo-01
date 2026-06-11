import React, { useState } from "react";
import { Copy, Check, X, Zap, ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";

const SNIPPET = `// ============================================================
// VAULT AUTO-LOGIN SNIPPET
// Cole isto no LoginPage do seu painel admin (dentro do componente).
// Funciona em qualquer LoginPage React, independente dos nomes dos states.
// ============================================================
useEffect(() => {
  const hash = new URLSearchParams(window.location.hash.slice(1));
  const u = hash.get("u");
  const p = hash.get("p");
  if (!u || !p) return;

  // Limpa o hash da URL imediatamente (segurança)
  window.history.replaceState(null, "", window.location.pathname + window.location.search);

  const nativeSetter = Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype, "value"
  ).set;

  const tryFill = (attempt = 0) => {
    if (attempt > 25) return;
    const passInput = document.querySelector('input[type="password"]');
    const form = passInput?.closest("form");
    const userInput = form?.querySelector(
      'input:not([type="password"]):not([type="hidden"]):not([type="checkbox"]):not([type="submit"])'
    );
    if (!passInput || !userInput) {
      setTimeout(() => tryFill(attempt + 1), 150);
      return;
    }
    nativeSetter.call(userInput, decodeURIComponent(u));
    userInput.dispatchEvent(new Event("input", { bubbles: true }));
    nativeSetter.call(passInput, decodeURIComponent(p));
    passInput.dispatchEvent(new Event("input", { bubbles: true }));
    setTimeout(() => {
      if (form) form.requestSubmit();
      else form?.querySelector('button[type="submit"], button')?.click();
    }, 120);
  };
  tryFill();
}, []);`;

export default function HowToInstall() {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(SNIPPET);
    setCopied(true);
    setTimeout(() => setCopied(false), 2200);
  };

  return (
    <div style={{ position: "relative", zIndex: 1, minHeight: "100vh", padding: "32px", maxWidth: 980, margin: "0 auto" }}>
      <Link to="/" style={{ color: "#52525b", fontSize: 12, textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 6, marginBottom: 24, letterSpacing: "0.18em", textTransform: "uppercase" }} data-testid="back-to-dashboard">
        <ArrowLeft size={12} /> voltar ao vault
      </Link>

      <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 8 }}>
        <Zap size={26} color="#10b981" />
        <h1 className="brutalist-h" style={{ fontSize: 28, margin: 0, letterSpacing: "0.02em" }}>AUTO-LOGIN // SETUP</h1>
      </div>
      <p style={{ color: "#a1a1aa", fontSize: 13, marginBottom: 28, lineHeight: 1.6 }}>
        Pra cada painel admin que você quiser entrar com 1 clique, cole o snippet abaixo no <code style={{ color: "#10b981" }}>LoginPage</code> do site. <br />
        <span style={{ color: "#52525b" }}>É uma vez só por painel. Painéis sem o snippet continuam funcionando normalmente — só não auto-logam.</span>
      </p>

      {/* Step 1 */}
      <Step n="01" title="Abra o LoginPage do seu painel admin">
        <p>No projeto Emergent, é geralmente o arquivo:</p>
        <pre className="code-block">/app/frontend/src/pages/LoginPage.jsx
ou
/app/frontend/src/components/Login.jsx</pre>
        <p style={{ marginTop: 8 }}>Garanta que <code>useEffect</code> está importado do React:</p>
        <pre className="code-block">{`import { useEffect } from "react";`}</pre>
      </Step>

      {/* Step 2 */}
      <Step n="02" title="Cole o snippet dentro do componente">
        <p>Dentro do componente da tela de login (ex.: <code>function LoginPage() {`{ ... }`}</code>), antes do <code>return</code>, cole:</p>
        <div style={{ position: "relative", marginTop: 10 }}>
          <button onClick={copy} className={copied ? "btn-primary" : "btn-ghost"} data-testid="copy-snippet-btn" style={{ position: "absolute", top: 10, right: 10, fontSize: 10, padding: "6px 10px", display: "flex", alignItems: "center", gap: 6, zIndex: 2 }}>
            {copied ? <><Check size={12} /> COPIADO</> : <><Copy size={12} /> COPIAR</>}
          </button>
          <pre className="code-block" style={{ maxHeight: 420, overflow: "auto", paddingRight: 100 }}>{SNIPPET}</pre>
        </div>
      </Step>

      {/* Step 3 */}
      <Step n="03" title="Salve e reinicie o frontend">
        <p>Se o site usa hot-reload (qualquer projeto Emergent), basta salvar. Senão:</p>
        <pre className="code-block">sudo supervisorctl restart frontend</pre>
      </Step>

      {/* Step 4 */}
      <Step n="04" title="Teste no Vault">
        <p>Volta ao dashboard, clica em <strong style={{ color: "#10b981" }}>ADMIN</strong> no card do projeto. A aba abre, os campos preenchem sozinhos e o login acontece automaticamente. ⚡</p>
      </Step>

      {/* How it works */}
      <div style={{ marginTop: 36, padding: 20, border: "1px solid #27272a", background: "#0a0a0a" }}>
        <div className="brutalist-h" style={{ fontSize: 14, marginBottom: 12, color: "#10b981" }}>{`> como funciona`}</div>
        <ul style={{ color: "#a1a1aa", fontSize: 12, lineHeight: 1.9, paddingLeft: 18, margin: 0 }}>
          <li>O Vault abre <code>/admin#u=USER&p=SENHA</code> em nova aba.</li>
          <li>O que vem depois do <code style={{ color: "#10b981" }}>#</code> (URL hash) <strong>nunca é enviado pro servidor</strong> — fica só no navegador.</li>
          <li>O snippet lê o hash, preenche os <code>inputs</code> usando o setter nativo (pra React reagir) e dispara o submit do form.</li>
          <li>Logo após ler, o hash é limpo da URL — não fica nem no histórico.</li>
          <li>Se você abrir o admin sem o hash, ele se comporta normal (login manual).</li>
        </ul>
      </div>

      <div style={{ marginTop: 24, padding: 16, border: "1px dashed #f59e0b66", background: "#1a1306", display: "flex", gap: 10 }}>
        <X size={16} color="#f59e0b" style={{ flexShrink: 0, marginTop: 2 }} />
        <div style={{ fontSize: 12, color: "#fbbf24", lineHeight: 1.6 }}>
          <strong>Painéis sem o snippet:</strong> o botão ADMIN ainda funciona — a aba abre na tela de login e a senha é copiada pro clipboard automaticamente. Aí é só Ctrl+V.
        </div>
      </div>

      <style>{`
        .code-block {
          background: #050505;
          border: 1px solid #27272a;
          color: #e4e4e7;
          font-family: "JetBrains Mono", monospace;
          font-size: 12px;
          padding: 14px 16px;
          margin: 6px 0;
          white-space: pre-wrap;
          word-break: break-word;
          line-height: 1.55;
        }
        code {
          background: #050505;
          padding: 1px 6px;
          border: 1px solid #27272a;
          color: #fff;
          font-size: 11px;
        }
      `}</style>
    </div>
  );
}

function Step({ n, title, children }) {
  return (
    <div style={{ marginBottom: 22, padding: "18px 20px", border: "1px solid #27272a", background: "#121212", position: "relative" }}>
      <div style={{ position: "absolute", top: 0, left: 0, bottom: 0, width: 2, background: "#10b981" }} />
      <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 10 }}>
        <div className="brutalist-h" style={{ fontSize: 18, color: "#10b981" }}>{n}</div>
        <div className="brutalist-h" style={{ fontSize: 14, color: "#fff", letterSpacing: "0.04em" }}>{title}</div>
      </div>
      <div style={{ color: "#a1a1aa", fontSize: 12.5, lineHeight: 1.7 }}>{children}</div>
    </div>
  );
}
