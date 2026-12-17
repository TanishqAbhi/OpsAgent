import { Suspense, lazy } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import {
  ProtectedRoute,
  PublicOnlyRoute,
  RoleHomeRedirect,
} from "./components/auth/ProtectedRoute";
import { AppLayout } from "./components/layout/AppLayout";
import { LoadingState } from "./components/ui";

const lazyPage = (importer, exportName) =>
  lazy(() => importer().then((mod) => ({ default: mod[exportName] })));

const LoginPage = lazyPage(() => import("./pages/LoginPage"), "LoginPage");
const RegisterPage = lazyPage(() => import("./pages/RegisterPage"), "RegisterPage");
const AdminDashboardPage = lazyPage(
  () => import("./pages/AdminDashboardPage"),
  "AdminDashboardPage"
);
const EmployeeDashboardPage = lazyPage(
  () => import("./pages/EmployeeDashboardPage"),
  "EmployeeDashboardPage"
);
const AIAssistantPage = lazyPage(
  () => import("./pages/AIAssistantPage"),
  "AIAssistantPage"
);
const CustomersPage = lazyPage(() => import("./pages/CustomersPage"), "CustomersPage");
const ProductsPage = lazyPage(() => import("./pages/ProductsPage"), "ProductsPage");
const SalesPage = lazyPage(() => import("./pages/SalesPage"), "SalesPage");
const EmployeesPage = lazyPage(() => import("./pages/EmployeesPage"), "EmployeesPage");
const TasksPage = lazyPage(() => import("./pages/TasksPage"), "TasksPage");
const ApprovalsPage = lazyPage(() => import("./pages/ApprovalsPage"), "ApprovalsPage");
const ReportsPage = lazyPage(() => import("./pages/ReportsPage"), "ReportsPage");
const ActivityLogsPage = lazyPage(
  () => import("./pages/ActivityLogsPage"),
  "ActivityLogsPage"
);
const SettingsPage = lazyPage(() => import("./pages/SettingsPage"), "SettingsPage");

function PageLoader() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <LoadingState message="Loading view..." />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense
          fallback={
            <div className="flex min-h-screen items-center justify-center bg-[#09090b]">
              <LoadingState message="Loading OpsAgent AI..." />
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<RoleHomeRedirect />} />

            {/* Public auth routes */}
            <Route element={<PublicOnlyRoute />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
            </Route>

            {/* Admin-only routes */}
            <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
              <Route element={<AppLayout />}>
                <Route
                  path="/admin-dashboard"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <AdminDashboardPage />
                    </Suspense>
                  }
                />
              </Route>
            </Route>

            {/* Authenticated employee & admin routes */}
            <Route element={<ProtectedRoute allowedRoles={["admin", "employee"]} />}>
              <Route element={<AppLayout />}>
                <Route
                  path="/employee-dashboard"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <EmployeeDashboardPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/ai-assistant"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <AIAssistantPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/customers"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <CustomersPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/products"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <ProductsPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/sales"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <SalesPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/employees"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <EmployeesPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/tasks"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <TasksPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/approvals"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <ApprovalsPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/reports"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <ReportsPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/activity-logs"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <ActivityLogsPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/settings"
                  element={
                    <Suspense fallback={<PageLoader />}>
                      <SettingsPage />
                    </Suspense>
                  }
                />
              </Route>
            </Route>

            <Route path="*" element={<RoleHomeRedirect />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
