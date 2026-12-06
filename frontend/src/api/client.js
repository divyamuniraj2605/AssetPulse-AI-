import axios from "axios";

// All requests go to /api (proxied by Vite in dev, by nginx in Docker/AWS).
// Set VITE_API_URL at build time to call a backend on another origin.
const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "" });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("ap_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && !err.config.url.includes("/auth/login")) {
      localStorage.removeItem("ap_token");
      localStorage.removeItem("ap_user");
      window.location.assign("/login");
    }
    return Promise.reject(err);
  }
);

/** Turn any axios error into a readable message (FastAPI sends {detail: string | [{msg, loc}]}). */
export function errorMessage(err) {
  const d = err?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => `${(x.loc || []).slice(1).join(".")}: ${x.msg}`).join("; ");
  if (err?.code === "ERR_NETWORK") return "Cannot reach the server. Is the backend running?";
  return err?.message || "Something went wrong";
}

export default api;
