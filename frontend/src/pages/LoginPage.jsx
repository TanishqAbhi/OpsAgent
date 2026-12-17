import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bot, Lock } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractApiError } from "../api/client";
import { Button, ErrorAlert, Input } from "../components/ui";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({ username: "", password: "" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login(form);
      navigate(
        user.role === "admin" ? "/admin-dashboard" : "/employee-dashboard",
        { replace: true }
      );
    } catch (err) {
      setError(extractApiError(err, "Invalid credentials. Please try again."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#09090b] px-4 py-10">
      <div className="w-full max-w-md rounded-2xl border border-zinc-800 bg-[#111114] p-7 shadow-2xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-red-500/40 bg-red-600/15 text-red-500">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-zinc-100">
              OpsAgent AI
            </h1>
            <p className="text-xs text-zinc-400">
              Enterprise Business Operations Platform
            </p>
          </div>
        </div>

        <div className="mb-5">
          <h2 className="text-base font-medium text-zinc-100">Sign in to your workspace</h2>
          <p className="mt-1 text-xs text-zinc-400">
            Use your username or company email to continue.
          </p>
        </div>

        {error && (
          <div className="mb-4">
            <ErrorAlert message={error} onDismiss={() => setError("")} />
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Username or Email"
            name="username"
            autoComplete="username"
            placeholder="admin_user or name@company.com"
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            required
          />
          <Input
            label="Password"
            type="password"
            name="password"
            autoComplete="current-password"
            placeholder="••••••••"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            required
          />
          <Button type="submit" className="w-full" disabled={submitting}>
            <Lock className="h-4 w-4" />
            {submitting ? "Signing in..." : "Sign In"}
          </Button>
        </form>

        <div className="mt-6 border-t border-zinc-800/80 pt-4 text-center text-xs text-zinc-400">
          Need an employee account?{" "}
          <Link to="/register" className="font-medium text-red-400 hover:text-red-300">
            Register here
          </Link>
        </div>
      </div>
    </div>
  );
}
