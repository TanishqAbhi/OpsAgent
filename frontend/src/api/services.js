import apiClient from "./client";

export const authApi = {
  login: (payload) => apiClient.post("/accounts/login/", payload),
  register: (payload) => apiClient.post("/accounts/register/", payload),
  logout: (refresh) => apiClient.post("/accounts/logout/", { refresh }),
  getProfile: () => apiClient.get("/accounts/me/"),
  updateProfile: (payload) => apiClient.patch("/accounts/me/", payload),
  changePassword: (payload) => apiClient.post("/accounts/change-password/", payload),
  listUsers: (params) => apiClient.get("/accounts/users/", { params }),
  createUser: (payload) => apiClient.post("/accounts/users/", payload),
  updateUser: (id, payload) => apiClient.patch(`/accounts/users/${id}/`, payload),
};

export const dashboardApi = {
  getOverview: () => apiClient.get("/dashboard/overview/"),
};

export const customersApi = {
  list: (params) => apiClient.get("/customers/", { params }),
  get: (id) => apiClient.get(`/customers/${id}/`),
  create: (payload) => apiClient.post("/customers/", payload),
  update: (id, payload) => apiClient.patch(`/customers/${id}/`, payload),
  remove: (id) => apiClient.delete(`/customers/${id}/`),
  purchases: (id) => apiClient.get(`/customers/${id}/purchases/`),
  pendingPayments: (params) => apiClient.get("/customers/pending-payments/", { params }),
};

export const productsApi = {
  list: (params) => apiClient.get("/products/", { params }),
  get: (id) => apiClient.get(`/products/${id}/`),
  create: (payload) => apiClient.post("/products/", payload),
  update: (id, payload) => apiClient.patch(`/products/${id}/`, payload),
  remove: (id) => apiClient.delete(`/products/${id}/`),
  performance: (id) => apiClient.get(`/products/${id}/performance/`),
};

export const salesApi = {
  list: (params) => apiClient.get("/sales/", { params }),
  get: (id) => apiClient.get(`/sales/${id}/`),
  create: (payload) => apiClient.post("/sales/", payload),
  recordPayment: (id, amount) =>
    apiClient.post(`/sales/${id}/record-payment/`, { amount }),
  cancel: (id) => apiClient.post(`/sales/${id}/cancel/`),
  summary: (params) => apiClient.get("/sales/summary/", { params }),
};

export const employeesApi = {
  list: (params) => apiClient.get("/employees/", { params }),
  get: (id) => apiClient.get(`/employees/${id}/`),
  create: (payload) => apiClient.post("/employees/", payload),
  update: (id, payload) => apiClient.patch(`/employees/${id}/`, payload),
  remove: (id) => apiClient.delete(`/employees/${id}/`),
  performance: (id) => apiClient.get(`/employees/${id}/performance/`),
};

export const tasksApi = {
  list: (params) => apiClient.get("/tasks/", { params }),
  create: (payload) => apiClient.post("/tasks/", payload),
  update: (id, payload) => apiClient.patch(`/tasks/${id}/`, payload),
  remove: (id) => apiClient.delete(`/tasks/${id}/`),
};

export const approvalsApi = {
  list: (params) => apiClient.get("/tasks/approvals/", { params }),
  create: (payload) => apiClient.post("/tasks/approvals/", payload),
  approve: (id, reviewNotes = "") =>
    apiClient.post(`/tasks/approvals/${id}/approve/`, { review_notes: reviewNotes }),
  reject: (id, reviewNotes = "") =>
    apiClient.post(`/tasks/approvals/${id}/reject/`, { review_notes: reviewNotes }),
};

export const notificationsApi = {
  list: (params) => apiClient.get("/tasks/notifications/", { params }),
  markRead: (id) => apiClient.post(`/tasks/notifications/${id}/mark-read/`),
};

export const activityLogsApi = {
  list: (params) => apiClient.get("/activity-logs/", { params }),
};

export const reportsApi = {
  fetch: (type, params = {}) => {
    const endpointMap = {
      sales: "/reports/sales/",
      customers: "/reports/customers/",
      products: "/reports/products/",
      employees: "/reports/employees/",
    };
    return apiClient.get(endpointMap[type], { params });
  },
  download: async (type, params = {}, filename = "report.csv") => {
    const endpointMap = {
      sales: "/reports/sales/",
      customers: "/reports/customers/",
      products: "/reports/products/",
      employees: "/reports/employees/",
    };
    const response = await apiClient.get(endpointMap[type], {
      params,
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};

export const aiApi = {
  chat: (payload) => apiClient.post("/ai/chat/", payload, { timeout: 90000 }),
  sqlAssistant: (question) =>
    apiClient.post("/ai/sql-assistant/", { question }, { timeout: 90000 }),
  listConversations: (params) => apiClient.get("/ai/conversations/", { params }),
  getConversation: (id) => apiClient.get(`/ai/conversations/${id}/`),
  deleteConversation: (id) => apiClient.delete(`/ai/conversations/${id}/`),
  suggestions: () => apiClient.get("/ai/suggestions/"),
  usage: (params) => apiClient.get("/ai/usage/", { params }),
};
