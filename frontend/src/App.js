import React from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "sonner";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import LoginPage from "@/pages/LoginPage";
import Dashboard from "@/pages/Dashboard";
import ConcursosPage from "@/pages/ConcursosPage";

function ProtectedRoute({ children }) {
  const { user } = useAuth();
  if (user === null) {
    return (
      <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text-3)", fontFamily: "JetBrains Mono", fontSize: 12 }}>
        <span>{"> verificando sessão"}</span><span className="caret" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function HomeRoute() {
  const { user } = useAuth();
  if (user === null) return null;
  if (!user) return <Navigate to="/login" replace />;
  return user.module === "concursos" ? <ConcursosPage /> : <Dashboard />;
}

function App() {
  return (
    <div className="App">
      <ThemeProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/" element={<ProtectedRoute><HomeRoute /></ProtectedRoute>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
          <Toaster
            position="bottom-right"
            theme="dark"
            toastOptions={{
              style: {
                background: "var(--bg-2)",
                border: "1px solid #10b981",
                borderRadius: 0,
                color: "var(--text)",
                fontFamily: "JetBrains Mono",
                fontSize: "12px",
                letterSpacing: "0.02em",
              },
              className: "sonner-toast",
            }}
          />
        </AuthProvider>
      </ThemeProvider>
    </div>
  );
}

export default App;
