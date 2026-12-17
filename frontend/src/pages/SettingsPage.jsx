import { useEffect, useState } from "react";
import { KeyRound, Plus, Save, UserCog } from "lucide-react";
import { authApi } from "../api/services";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataTable,
  ErrorAlert,
  Input,
  Modal,
  PageHeader,
  Select,
  SuccessAlert,
} from "../components/ui";

export function SettingsPage() {
  const { user, isAdmin, refreshProfile } = useAuth();

  const [profileForm, setProfileForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    department: "",
    job_title: "",
  });
  const [savingProfile, setSavingProfile] = useState(false);

  const [passwordForm, setPasswordForm] = useState({
    current_password: "",
    new_password: "",
    new_password_confirm: "",
  });
  const [savingPassword, setSavingPassword] = useState(false);

  const [usersList, setUsersList] = useState([]);
  const [newUserModal, setNewUserModal] = useState(false);
  const [newUserForm, setNewUserForm] = useState({
    username: "",
    email: "",
    password: "",
    first_name: "",
    last_name: "",
    role: "employee",
    department: "",
    job_title: "",
  });

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (user) {
      setProfileForm({
        first_name: user.first_name || "",
        last_name: user.last_name || "",
        email: user.email || "",
        phone: user.phone || "",
        department: user.department || "",
        job_title: user.job_title || "",
      });
    }
  }, [user]);

  const loadUsers = async () => {
    if (!isAdmin) return;
    try {
      const res = await authApi.listUsers();
      setUsersList(res.data?.results || []);
    } catch {
      // Ignore silent failure
    }
  };

  useEffect(() => {
    loadUsers();
  }, [isAdmin]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    setError("");
    setSuccess("");
    try {
      await authApi.updateProfile(profileForm);
      await refreshProfile();
      setSuccess("Profile updated successfully.");
    } catch (err) {
      setError(extractApiError(err, "Failed to update profile."));
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setSavingPassword(true);
    setError("");
    setSuccess("");
    try {
      await authApi.changePassword(passwordForm);
      setPasswordForm({
        current_password: "",
        new_password: "",
        new_password_confirm: "",
      });
      setSuccess("Password changed successfully.");
    } catch (err) {
      setError(extractApiError(err, "Failed to change password."));
    } finally {
      setSavingPassword(false);
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await authApi.createUser(newUserForm);
      setNewUserModal(false);
      setNewUserForm({
        username: "",
        email: "",
        password: "",
        first_name: "",
        last_name: "",
        role: "employee",
        department: "",
        job_title: "",
      });
      setSuccess("User account created.");
      loadUsers();
    } catch (err) {
      setError(extractApiError(err, "Failed to create user."));
    }
  };

  const handleToggleRole = async (targetUser) => {
    const nextRole = targetUser.role === "admin" ? "employee" : "admin";
    setError("");
    setSuccess("");
    try {
      await authApi.updateUser(targetUser.id, { role: nextRole });
      setSuccess(`Updated ${targetUser.username} role to ${nextRole}.`);
      loadUsers();
    } catch (err) {
      setError(extractApiError(err, "Failed to update user role."));
    }
  };

  const handleToggleActive = async (targetUser) => {
    const nextActive = !targetUser.is_active;
    setError("");
    setSuccess("");
    try {
      await authApi.updateUser(targetUser.id, { is_active: nextActive });
      setSuccess(
        `${targetUser.username} has been ${nextActive ? "activated" : "disabled"}.`
      );
      loadUsers();
    } catch (err) {
      setError(extractApiError(err, "Failed to update user status."));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Profile & Settings"
        description="Manage your account details, password, and role permissions."
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}
      {success && <SuccessAlert message={success} onDismiss={() => setSuccess("")} />}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle subtitle={`Signed in as ${user?.username} (${user?.role})`}>
              Profile Information
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Input
                  label="First Name"
                  value={profileForm.first_name}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, first_name: e.target.value })
                  }
                />
                <Input
                  label="Last Name"
                  value={profileForm.last_name}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, last_name: e.target.value })
                  }
                />
                <Input
                  label="Email"
                  type="email"
                  value={profileForm.email}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, email: e.target.value })
                  }
                  required
                />
                <Input
                  label="Phone"
                  value={profileForm.phone}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, phone: e.target.value })
                  }
                />
                <Input
                  label="Department"
                  value={profileForm.department}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, department: e.target.value })
                  }
                />
                <Input
                  label="Job Title"
                  value={profileForm.job_title}
                  onChange={(e) =>
                    setProfileForm({ ...profileForm, job_title: e.target.value })
                  }
                />
              </div>
              <Button type="submit" disabled={savingProfile}>
                <Save className="h-4 w-4" />
                {savingProfile ? "Saving..." : "Save Profile"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle subtitle="Update your account password securely">
              Security & Password
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChangePassword} className="space-y-4">
              <Input
                label="Current Password"
                type="password"
                value={passwordForm.current_password}
                onChange={(e) =>
                  setPasswordForm({
                    ...passwordForm,
                    current_password: e.target.value,
                  })
                }
                required
              />
              <Input
                label="New Password"
                type="password"
                value={passwordForm.new_password}
                onChange={(e) =>
                  setPasswordForm({ ...passwordForm, new_password: e.target.value })
                }
                required
              />
              <Input
                label="Confirm New Password"
                type="password"
                value={passwordForm.new_password_confirm}
                onChange={(e) =>
                  setPasswordForm({
                    ...passwordForm,
                    new_password_confirm: e.target.value,
                  })
                }
                required
              />
              <Button type="submit" variant="secondary" disabled={savingPassword}>
                <KeyRound className="h-4 w-4" />
                {savingPassword ? "Updating..." : "Change Password"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {isAdmin && (
        <Card>
          <CardHeader>
            <CardTitle subtitle="Admin-only user provisioning and role assignment">
              User & Role Management
            </CardTitle>
            <Button size="sm" onClick={() => setNewUserModal(true)}>
              <Plus className="h-4 w-4" />
              Create User
            </Button>
          </CardHeader>
          <DataTable
            data={usersList}
            emptyMessage="No users found."
            columns={[
              {
                key: "username",
                label: "User",
                render: (row) => (
                  <div>
                    <p className="font-medium text-zinc-100">{row.full_name}</p>
                    <p className="text-xs text-zinc-400">
                      @{row.username} · {row.email}
                    </p>
                  </div>
                ),
              },
              { key: "department", label: "Department" },
              {
                key: "role",
                label: "Role",
                render: (row) => <Badge>{row.role}</Badge>,
              },
              {
                key: "is_active",
                label: "Status",
                render: (row) => (
                  <Badge tone={row.is_active ? "success" : "danger"}>
                    {row.is_active ? "Active" : "Disabled"}
                  </Badge>
                ),
              },
              {
                key: "actions",
                label: "Actions",
                render: (row) =>
                  row.id !== user?.id ? (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleToggleRole(row)}
                      >
                        <UserCog className="h-3.5 w-3.5" />
                        Switch to {row.role === "admin" ? "Employee" : "Admin"}
                      </Button>
                      <Button
                        size="sm"
                        variant={row.is_active ? "danger" : "secondary"}
                        onClick={() => handleToggleActive(row)}
                      >
                        {row.is_active ? "Disable" : "Activate"}
                      </Button>
                    </div>
                  ) : (
                    <span className="text-xs text-zinc-500">Current User</span>
                  ),
              },
            ]}
          />
        </Card>
      )}

      <Modal
        open={newUserModal}
        onClose={() => setNewUserModal(false)}
        title="Create New User Account"
      >
        <form onSubmit={handleCreateUser} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="Username *"
              value={newUserForm.username}
              onChange={(e) =>
                setNewUserForm({ ...newUserForm, username: e.target.value })
              }
              required
            />
            <Input
              label="Email *"
              type="email"
              value={newUserForm.email}
              onChange={(e) =>
                setNewUserForm({ ...newUserForm, email: e.target.value })
              }
              required
            />
            <Input
              label="First Name"
              value={newUserForm.first_name}
              onChange={(e) =>
                setNewUserForm({ ...newUserForm, first_name: e.target.value })
              }
            />
            <Input
              label="Last Name"
              value={newUserForm.last_name}
              onChange={(e) =>
                setNewUserForm({ ...newUserForm, last_name: e.target.value })
              }
            />
            <Select
              label="Role"
              value={newUserForm.role}
              onChange={(e) =>
                setNewUserForm({ ...newUserForm, role: e.target.value })
              }
            >
              <option value="employee">Employee</option>
              <option value="admin">Admin</option>
            </Select>
            <Input
              label="Department"
              value={newUserForm.department}
              onChange={(e) =>
                setNewUserForm({ ...newUserForm, department: e.target.value })
              }
            />
          </div>
          <Input
            label="Password *"
            type="password"
            value={newUserForm.password}
            onChange={(e) =>
              setNewUserForm({ ...newUserForm, password: e.target.value })
            }
            required
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setNewUserModal(false)}>
              Cancel
            </Button>
            <Button type="submit">Create User</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
