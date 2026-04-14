import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  PlayCircle,
  Building2,
  Scale,
  Settings2,
  GitBranch,
  ShieldAlert,
  SlidersHorizontal,
  History,
  CheckCircle2,
  BarChart3,
  Activity,
  BrainCircuit,
  TrendingUp,
  BookOpen,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface NavGroup {
  title: string;
  items: NavItem[];
}

const groups: NavGroup[] = [
  {
    title: "",
    items: [
      { to: "/", label: "Why GUHMM Exists", icon: LayoutDashboard },
    ],
  },
  {
    title: "Part I: The Architecture",
    items: [
      { to: "/ontology", label: "1. Institutions", icon: Building2 },
      { to: "/ontology/parameters", label: "2. Parameters", icon: Settings2 },
      { to: "/legal", label: "3. Legal Bases", icon: Scale },
      { to: "/network", label: "4. Network", icon: GitBranch },
    ],
  },
  {
    title: "Part II: The Dynamics",
    items: [
      { to: "/simulation", label: "5. Simulation Lab", icon: SlidersHorizontal },
      { to: "/scenarios", label: "6. 23 Crises", icon: History },
      { to: "/risk", label: "7. Systemic Risk", icon: ShieldAlert },
    ],
  },
  {
    title: "Part III: The Intelligence",
    items: [
      { to: "/monitoring", label: "8. Live Monitor", icon: Activity },
      { to: "/early-warning-ml", label: "9. Crisis Warning", icon: BrainCircuit },
      { to: "/opportunities", label: "10. Opportunities", icon: TrendingUp },
    ],
  },
  {
    title: "Part IV: The Evidence",
    items: [
      { to: "/validation", label: "11. Validation", icon: CheckCircle2 },
      { to: "/accuracy", label: "12. Accuracy", icon: BarChart3 },
    ],
  },
  {
    title: "Appendices",
    items: [
      { to: "/runs", label: "A. Run Registry", icon: PlayCircle },
      { to: "/glossary", label: "Glossary", icon: BookOpen },
    ],
  },
];

export function NavSidebar() {
  return (
    <aside className="flex w-56 flex-col border-r bg-card p-4 overflow-y-auto">
      <div className="mb-6">
        <h1 className="text-lg font-bold tracking-tight">GUHMM</h1>
        <p className="text-xs text-muted-foreground">Interactive Evidence System</p>
      </div>
      <nav className="flex flex-col gap-0.5">
        {groups.map((group) => (
          <div key={group.title || "intro"} className={group.title ? "mt-3" : ""}>
            {group.title && (
              <div className="mb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/60">
                {group.title}
              </div>
            )}
            {group.items.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2 rounded-md px-3 py-1.5 text-sm transition-colors",
                    isActive
                      ? "bg-primary/10 text-primary"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground",
                  )
                }
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">{label}</span>
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
    </aside>
  );
}
