import axios from "axios";

export const TOKEN_KEY = "anvis_token";
export const UNAUTHORIZED_EVENT = "anvis:unauthorized";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 20000,
});

api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (axios.isAxiosError(err) && err.response?.status === 401) {
      const reqUrl = String(err.config?.url ?? "");
      const isAuthProbe = reqUrl.includes("/auth/login") || reqUrl.includes("/auth/register");
      if (!isAuthProbe && localStorage.getItem(TOKEN_KEY)) {
        localStorage.removeItem(TOKEN_KEY);
        window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT));
      }
    }
    return Promise.reject(err);
  },
);

export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail.map((d) => String(d.msg || "").replace(/^Value error,\s*/i, "")).join("; ");
    }
    return err.message;
  }
  return "Something went wrong. Please try again.";
}

export const imageUrl = (url: string) => url; // served through the authorised /api/media route
