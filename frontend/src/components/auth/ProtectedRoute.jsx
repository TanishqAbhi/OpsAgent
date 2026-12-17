import { Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { Button, LoadingState } from "../ui";

export function ProtectedRoute({ allowedRoles }) {
  const { user, loading, isAuthenticated } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090b]">
        <LoadingState message="Verifying session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const homePath = user.role === "admin" ? "/admin-dashboard" : "/employee-dashboard";
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090b] p-6">
        <div className="max-w-md rounded-xl border border-zinc-800 bg-[#111114] p-6 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-red-900/60 bg-red-950/40 text-red-400">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <h2 className="text-base font-semibold text-zinc-100">
            Access Restricted
          </h2>
          <p className="mt-1.5 text-sm text-zinc-400">
            Your account role ({user.role}) does not have permission to view this page.
          </p>
          <Button className="mt-5" onClick={() => navigate(homePath, { replace: true })}>
            Return to Dashboard
          </Button>
        </div>
      </div>
    );
  }

  return <Outlet />;
}

export function PublicOnlyRoute() {
  const { user, loading, isAuthenticated } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090b]">
        <LoadingState message="Loading..." />
      </div>
    );
  }

  if (isAuthenticated) {
    const target = user.role === "admin" ? "/admin-dashboard" : "/employee-dashboard";
    return <Navigate to={target} replace />;
  }

  return <Outlet />;
}

export function RoleHomeRedirect() {
  const { user, loading, isAuthenticated } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090b]">
        <LoadingState />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <Navigate
      to={user.role === "admin" ? "/admin-dashboard" : "/employee-dashboard"}
      replace
    />
  );
}
