import { ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import { LayoutDashboard, Upload, History, Activity, Brain, Network, Settings, LogOut, ShieldCheck } from "lucide-react";

const NAV = [
  { to: "/dashboard",  label: "Dashboard",       icon: LayoutDashboard },
  { to: "/upload",     label: "Upload Bill",      icon: Upload },
  { to: "/history",    label: "Bill History",     icon: History },
  { to: "/analysis",   label: "Fraud Analysis",   icon: Activity },
  { to: "/reasoning",  label: "Agent Reasoning",  icon: Brain },
];

const ADMIN_NAV = [
  { to: "/network", label: "Fraud Network", icon: Network },
  { to: "/admin",   label: "Admin Panel",   icon: Settings },
];

export default function AppLayout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => { logout(); navigate("/login"); };

  return (
    <div className="flex h-screen bg-bg-base overflow-hidden">
      {/* Sidebar */}
      <aside className="w-60 bg-bg-surface border-r border-border flex flex-col flex-shrink-0">
        <div className="p-5 border-b border-border">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="text-accent-cyan" size={22} />
            <span className="font-display font-bold text-text-primary text-lg">MedAudit AI</span>
          </div>
          <p className="text-text-muted text-[10px] mt-0.5 font-mono uppercase tracking-widest">Fraud Detection System</p>
        </div>

        <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all ${
                  isActive ? "bg-accent-cyan/10 text-accent-cyan font-medium" : "text-text-muted hover:text-text-primary hover:bg-bg-overlay"
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}

          {user?.role === "admin" && (
            <>
              <div className="pt-3 pb-1 px-3">
                <span className="text-[10px] font-mono uppercase tracking-widest text-text-muted">Admin</span>
              </div>
              {ADMIN_NAV.map(({ to, label, icon: Icon }) => (
                <NavLink key={to} to={to}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all ${
                      isActive ? "bg-accent-red/10 text-accent-red font-medium" : "text-text-muted hover:text-text-primary hover:bg-bg-overlay"
                    }`
                  }
                >
                  <Icon size={16} />
                  {label}
                </NavLink>
              ))}
            </>
          )}
        </nav>

        <div className="p-3 border-t border-border">
          <div className="flex items-center justify-between px-3 py-2">
            <div>
              <p className="text-text-primary text-sm font-medium truncate max-w-[120px]">{user?.full_name || user?.email}</p>
              <p className="text-text-muted text-xs capitalize">{user?.role}</p>
            </div>
            <button onClick={handleLogout} className="text-text-muted hover:text-accent-red transition-colors p-1.5 rounded-lg hover:bg-accent-red/10">
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">{children}</main>
    </div>
  );
}
