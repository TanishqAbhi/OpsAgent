import { useEffect, useMemo, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Bot,
  CheckSquare,
  ChevronDown,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  ShieldCheck,
  ShoppingCart,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { notificationsApi } from "../../api/services";
import { Badge } from "../ui";
import { formatDateTime } from "../../utils/formatters";

export function AppLayout() {
  const { user, isAdmin, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchInput, setSearchInput] = useState("");
  const [notifications, setNotifications] = useState([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const navItems = useMemo(
    () => [
      {
        label: "Overview",
        to: isAdmin ? "/admin-dashboard" : "/employee-dashboard",
        icon: LayoutDashboard,
      },
      { label: "AI Assistant", to: "/ai-assistant", icon: Bot },
      { label: "Customers", to: "/customers", icon: Users },
      { label: "Products", to: "/products", icon: Package },
      { label: "Sales", to: "/sales", icon: ShoppingCart },
      { label: "Employees", to: "/employees", icon: UserCheck },
      { label: "Tasks", to: "/tasks", icon: CheckSquare },
      { label: "Approvals", to: "/approvals", icon: ShieldCheck },
      { label: "Reports", to: "/reports", icon: FileBarChart2 },
      { label: "Activity Logs", to: "/activity-logs", icon: Activity },
      { label: "Settings", to: "/settings", icon: Settings },
    ],
    [isAdmin]
  );

  const pageTitle = useMemo(() => {
    const match = navItems.find((item) => location.pathname.startsWith(item.to));
    return match ? match.label : "OpsAgent AI";
  }, [location.pathname, navItems]);

  useEffect(() => {
    setMobileOpen(false);
    setNotifOpen(false);
    setProfileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    notificationsApi
      .list()
      .then((res) => {
        if (active) {
          setNotifications(res.data?.results || []);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [location.pathname]);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const handleMarkRead = async (id) => {
    try {
      await notificationsApi.markRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      // Ignore silent read error
    }
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const q = searchInput.trim();
    if (!q) return;
    navigate(`/customers?search=${encodeURIComponent(q)}`);
    setSearchInput("");
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0c0c0f]">
      <div className="flex h-16 items-center justify-between border-b border-zinc-800/80 px-4">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-red-500/40 bg-red-600/15 text-red-500">
            <Bot className="h-4 w-4" />
          </div>
          {!collapsed && (
            <div className="truncate">
              <p className="text-sm font-semibold tracking-tight text-zinc-100">
                OpsAgent AI
              </p>
              <p className="text-[11px] text-zinc-500">Business Operations</p>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="hidden rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100 lg:inline-flex"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100 lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-4">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "border border-red-500/30 bg-red-600/10 text-zinc-100"
                    : "border border-transparent text-zinc-400 hover:bg-zinc-900 hover:text-zinc-100"
                }`
              }
              title={collapsed ? item.label : undefined}
            >
              {({ isActive }) => (
                <>
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? "text-red-500" : "text-zinc-400"
                    }`}
                  />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-zinc-800/80 p-2.5">
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-zinc-400 transition-colors hover:bg-red-950/40 hover:text-red-300"
          title={collapsed ? "Logout" : undefined}
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && <span>Logout</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#09090b] text-zinc-100">
      {/* Desktop sidebar */}
      <aside
        className={`hidden shrink-0 border-r border-zinc-800/80 transition-all duration-200 lg:block ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-64 border-r border-zinc-800 bg-[#0c0c0f]">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-zinc-800/80 bg-[#09090b]/95 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-zinc-800 p-2 text-zinc-400 hover:bg-zinc-900 hover:text-zinc-100 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <h2 className="text-sm font-semibold text-zinc-100 sm:text-base">
              {pageTitle}
            </h2>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <form onSubmit={handleSearchSubmit} className="hidden md:block">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-500" />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search customers..."
                  className="w-56 rounded-lg border border-zinc-800 bg-[#111114] py-1.5 pl-8 pr-3 text-xs text-zinc-200 placeholder-zinc-500 focus:border-red-500/60 focus:outline-none"
                />
              </div>
            </form>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  setProfileOpen(false);
                }}
                className="relative rounded-lg border border-zinc-800 bg-[#111114] p-2 text-zinc-300 hover:border-zinc-700 hover:text-white"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-zinc-800 bg-[#111114] shadow-2xl">
                  <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-3">
                    <span className="text-xs font-semibold text-zinc-200">
                      Notifications
                    </span>
                    <span className="text-[11px] text-zinc-400">
                      {unreadCount} unread
                    </span>
                  </div>
                  <div className="max-h-72 divide-y divide-zinc-800/70 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <p className="px-4 py-6 text-center text-xs text-zinc-500">
                        No notifications yet.
                      </p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          className={`px-4 py-3 text-xs ${
                            n.is_read ? "opacity-65" : "bg-zinc-900/40"
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="font-medium text-zinc-200">{n.title}</p>
                            {!n.is_read && (
                              <button
                                type="button"
                                onClick={() => handleMarkRead(n.id)}
                                className="shrink-0 text-[11px] text-red-400 hover:text-red-300"
                              >
                                Mark read
                              </button>
                            )}
                          </div>
                          <p className="mt-1 text-zinc-400">{n.message}</p>
                          <p className="mt-1 text-[10px] text-zinc-500">
                            {formatDateTime(n.created_at)}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Profile menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((o) => !o);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#111114] px-2.5 py-1.5 text-left hover:border-zinc-700"
              >
                <div className="flex h-6 w-6 items-center justify-center rounded-md bg-red-600/20 text-xs font-semibold text-red-400">
                  {(user?.full_name || user?.username || "U")[0].toUpperCase()}
                </div>
                <div className="hidden sm:block">
                  <p className="max-w-[120px] truncate text-xs font-medium text-zinc-200">
                    {user?.full_name || user?.username}
                  </p>
                </div>
                <Badge className="hidden sm:inline-flex">{user?.role}</Badge>
                <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-52 rounded-xl border border-zinc-800 bg-[#111114] p-1.5 shadow-2xl">
                  <div className="border-b border-zinc-800 px-3 py-2">
                    <p className="truncate text-xs font-medium text-zinc-100">
                      {user?.full_name || user?.username}
                    </p>
                    <p className="truncate text-[11px] text-zinc-400">
                      {user?.email}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate("/settings")}
                    className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs text-zinc-300 hover:bg-zinc-800"
                  >
                    <Settings className="h-3.5 w-3.5" />
                    Profile & Settings
                  </button>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs text-red-300 hover:bg-red-950/50"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl space-y-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
