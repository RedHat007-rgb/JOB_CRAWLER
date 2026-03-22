import axios from "axios";

const API_BASE =
  import.meta.env.VITE_API_URL?.replace(/\/$/, "") ||
  "http://localhost:8000/api";

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

export const jobAPI = {
  search: (params) => apiClient.get("/jobs/search", { params }),
  getDetail: (jobId) => apiClient.get(`/jobs/${jobId}`),
  getRecommendations: (profile) => apiClient.post("/jobs/recommendations", profile),
  predictSalary: (data) => apiClient.post("/jobs/salary-prediction", data),
};

export const crawlerAPI = {
  start: (payload) => apiClient.post("/crawler/start", payload),
  stop: (payload = {}) => apiClient.post("/crawler/stop", payload),
  getStatus: () => apiClient.get("/crawler/status"),
  health: () => apiClient.get("/crawler/health"),
  getSources: () => apiClient.get("/crawler/sources"),
};

export default apiClient;
