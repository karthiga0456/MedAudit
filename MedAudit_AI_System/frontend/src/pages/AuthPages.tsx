import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import { authApi } from "@/services/api";
import { Button, Spinner } from "@/components/ui";
import { ShieldCheck } from "lucide-react";

function AuthCard({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-bg-base flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="flex items-center gap-2.5 justify-center mb-8">
          <ShieldCheck className="text-accent-cyan" size={28} />
          <span className="font-display font-bold text-text-primary text-2xl">MedAudit AI</span>
        </div>
        <div className="bg-bg-surface border border-border rounded-2xl p-8">
          <h1 className="font-display font-bold text-xl text-text-primary mb-1">{title}</h1>
          <p className="text-text-muted text-sm mb-6">{subtitle}</p>
          {children}
        </div>
      </div>
    </div>
  );
}

function Input({ label, type = "text", value, onChange, placeholder }: {
  label: string; type?: string; value: string; onChange: (v: string) => void; placeholder?: string;
}) {
  return (
    <div>
      <label className="block text-text-muted text-xs font-mono uppercase tracking-wider mb-1.5">{label}</label>
      <input
        type={type}
        value={value}
        onChange={e => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full bg-bg-elevated border border-border rounded-xl px-4 py-2.5 text-text-primary text-sm outline-none focus:border-accent-cyan transition-colors placeholder:text-text-muted"
      />
    </div>
  );
}

export function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async () => {
    setLoading(true); setError("");
    try {
      await login(email, password);
      navigate("/dashboard");
    } catch {
      setError("Invalid email or password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCard title="Welcome back" subtitle="Sign in to your MedAudit AI account">
      <div className="space-y-4">
        <Input label="Email" type="email" value={email} onChange={setEmail} placeholder="you@example.com" />
        <Input label="Password" type="password" value={password} onChange={setPassword} placeholder="••••••••" />
        {error && <p className="text-accent-red text-xs">{error}</p>}
        <Button onClick={handleSubmit} disabled={loading} className="w-full justify-center">
          {loading ? <Spinner size="sm" /> : "Sign In"}
        </Button>
        <p className="text-text-muted text-xs text-center">
          No account? <Link to="/register" className="text-accent-cyan hover:underline">Register here</Link>
        </p>
      </div>
    </AuthCard>
  );
}

export function RegisterPage() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async () => {
    setLoading(true); setError("");
    try {
      await authApi.register(email, password, name);
      await login(email, password);
      navigate("/dashboard");
    } catch (e: any) {
      setError(e.response?.data?.detail || "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCard title="Create account" subtitle="Start detecting medical billing fraud">
      <div className="space-y-4">
        <Input label="Full Name" value={name} onChange={setName} placeholder="Priya Sharma" />
        <Input label="Email" type="email" value={email} onChange={setEmail} placeholder="you@example.com" />
        <Input label="Password" type="password" value={password} onChange={setPassword} placeholder="Min. 8 characters" />
        {error && <p className="text-accent-red text-xs">{error}</p>}
        <Button onClick={handleSubmit} disabled={loading} className="w-full justify-center">
          {loading ? <Spinner size="sm" /> : "Create Account"}
        </Button>
        <p className="text-text-muted text-xs text-center">
          Already registered? <Link to="/login" className="text-accent-cyan hover:underline">Sign in</Link>
        </p>
      </div>
    </AuthCard>
  );
}
