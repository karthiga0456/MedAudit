import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "@/hooks/useAuth";
import AppLayout from "@/components/layout/AppLayout";
import { LoginPage, RegisterPage } from "@/pages/AuthPages";
import Dashboard from "@/pages/Dashboard";
import UploadBill from "@/pages/UploadBill";
import BillHistory from "@/pages/BillHistory";
import FraudAnalysis from "@/pages/FraudAnalysis";
import AgentReasoning from "@/pages/AgentReasoning";
import FraudNetwork from "@/pages/FraudNetwork";
import AdminDashboard from "@/pages/AdminDashboard";

function ProtectedRoute({ children, adminOnly = false }: { children: React.ReactNode; adminOnly?: boolean }) {
  const { isAuthenticated, user } = useAuth();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (adminOnly && user?.role !== "admin") return <Navigate to="/dashboard" replace />;
  return <AppLayout>{children}</AppLayout>;
}

function AppRoutes() {
  const { isAuthenticated } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={isAuthenticated ? <Navigate to="/dashboard" /> : <LoginPage />} />
      <Route path="/register" element={isAuthenticated ? <Navigate to="/dashboard" /> : <RegisterPage />} />
      <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
      <Route path="/upload" element={<ProtectedRoute><UploadBill /></ProtectedRoute>} />
      <Route path="/history" element={<ProtectedRoute><BillHistory /></ProtectedRoute>} />
      <Route path="/analysis" element={<ProtectedRoute><FraudAnalysis /></ProtectedRoute>} />
      <Route path="/reasoning" element={<ProtectedRoute><AgentReasoning /></ProtectedRoute>} />
      <Route path="/network" element={<ProtectedRoute adminOnly><FraudNetwork /></ProtectedRoute>} />
      <Route path="/admin" element={<ProtectedRoute adminOnly><AdminDashboard /></ProtectedRoute>} />
      <Route path="*" element={<Navigate to={isAuthenticated ? "/dashboard" : "/login"} replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
