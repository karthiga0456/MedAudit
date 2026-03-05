import axios from "axios";

const api = axios.create({ baseURL: "/api" });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("token");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

export const authApi = {
  login: (email: string, password: string) =>
    api.post("/auth/login", new URLSearchParams({ username: email, password })),
  register: (email: string, password: string, full_name: string) =>
    api.post("/auth/register", { email, password, full_name }),
  me: () => api.get("/auth/me"),
};

export const billsApi = {
  upload: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post("/bills/upload", fd);
  },
  list: () => api.get("/bills/"),
  get: (id: string) => api.get(`/bills/${id}`),
};

export const analysisApi = {
  analyze: (billId: string) => api.post(`/analysis/analyze/${billId}`),
  result: (billId: string) => api.get(`/analysis/result/${billId}`),
  letter: (billId: string) => api.get(`/analysis/dispute-letter/${billId}`),
  feedback: (billId: string, outcome: string) =>
    api.post(`/analysis/feedback/${billId}`, { outcome }),
};

export const userApi = {
  profile: () => api.get("/users/profile"),
  updateProfile: (data: any) => api.patch("/users/profile", data),
  stats: () => api.get("/users/stats"),
};

export const adminApi = {
  stats: () => api.get("/admin/stats"),
  fraudNetwork: () => api.get("/admin/fraud-network"),
  hospitalPricing: () => api.get("/admin/hospital-pricing"),
};

export default api;
