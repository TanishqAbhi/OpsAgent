import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bot, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractApiError } from "../api/client";
import { Button, ErrorAlert, Input } from "../components/ui";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    username: "",
    email: "",
    first_name: "",
    last_name: "",
    department: "",
    job_title: "",
    phone: "",
    password: "",
    password_confirm: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleChange = (field) => (e) => {
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (form.password !== form.password_confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register(form);
      navigate("/employee-dashboard", { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Registration failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#09090b] px-4 py-10">
      <div className="w-full max-w-xl rounded-2xl border border-zinc-800 bg-[#111114] p-7 shadow-2xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-red-500/40 bg-red-600/15 text-red-500">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-zinc-100">
              Create Employee Account
            </h1>
            <p className="text-xs text-zinc-400">
              Public sign-up provisions an employee role. Admins can adjust roles later.
            </p>
          </div>
        </div>

        {error && (
          <div className="mb-4">
            <ErrorAlert message={error} onDismiss={() => setError("")} />
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Username *"
              value={form.username}
              onChange={handleChange("username")}
              required
            />
            <Input
              label="Email *"
              type="email"
              value={form.email}
              onChange={handleChange("email")}
              required
            />
            <Input
              label="First Name"
              value={form.first_name}
              onChange={handleChange("first_name")}
            />
            <Input
              label="Last Name"
              value={form.last_name}
              onChange={handleChange("last_name")}
            />
            <Input
              label="Department"
              placeholder="Sales, Operations..."
              value={form.department}
              onChange={handleChange("department")}
            />
            <Input
              label="Job Title"
              placeholder="Account Executive"
              value={form.job_title}
              onChange={handleChange("job_title")}
            />
          </div>

          <Input
            label="Phone"
            value={form.phone}
            onChange={handleChange("phone")}
          />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Password *"
              type="password"
              value={form.password}
              onChange={handleChange("password")}
              required
            />
            <Input
              label="Confirm Password *"
              type="password"
              value={form.password_confirm}
              onChange={handleChange("password_confirm")}
              required
            />
          </div>

          <Button type="submit" className="w-full" disabled={submitting}>
            <UserPlus className="h-4 w-4" />
            {submitting ? "Creating account..." : "Register"}
          </Button>
        </form>

        <div className="mt-6 border-t border-zinc-800/80 pt-4 text-center text-xs text-zinc-400">
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-red-400 hover:text-red-300">
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
}
