const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, options);
  if (!response.ok) {
    let message = "请求失败";
    try {
      const data = await response.json();
      message = data.detail || message;
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
  }

  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }
  return {};
}

function upload(path, file, extraForm = {}) {
  const formData = new FormData();
  formData.append("file", file);
  Object.entries(extraForm).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      formData.append(key, value);
    }
  });
  return request(path, { method: "POST", body: formData });
}

export function toAssetUrl(path) {
  if (!path) return "";
  if (path.startsWith("http")) return path;
  return `${API_BASE_URL}${path}`;
}

export const api = {
  getHealth() {
    return request("/api/health");
  },

  getOverview() {
    return request("/api/analysis/overview");
  },

  getRiskAnalysis(days = 7) {
    return request(`/api/analysis/risk?days=${days}`);
  },

  getDeviceOverview() {
    return request("/api/devices/overview");
  },

  getBigscreenSummary() {
    return request("/api/bigscreen/summary");
  },

  getRealtimeState() {
    return request("/api/video/realtime-state");
  },

  listInspections() {
    return request("/api/inspections");
  },

  async clearInspections() {
    try {
      return await request("/api/inspections/clear", { method: "POST" });
    } catch (err) {
      if (!String(err?.message || "").includes("Method Not Allowed")) {
        throw err;
      }
      return request("/api/inspections/clear", { method: "DELETE" });
    }
  },

  getInspectionEvents(inspectionId) {
    return request(`/api/inspections/${inspectionId}/events`);
  },

  getHazardRiskAssessment(hazardId) {
    return request(`/api/hazards/${hazardId}/risk-assessment`, { method: "POST" });
  },

  getHazardRectificationSuggestion(hazardId) {
    return request(`/api/hazards/${hazardId}/rectification-suggestion`, { method: "POST" });
  },

  getHazardKnowledgeExplanation(hazardId) {
    return request(`/api/hazards/${hazardId}/knowledge-explanation`, { method: "POST" });
  },

  runMultimodalReview(inspectionId) {
    return request(`/api/inspections/${inspectionId}/multimodal-review`, { method: "POST" });
  },

  getSceneExplanation(inspectionId) {
    return request(`/api/inspections/${inspectionId}/scene-explanation`, { method: "POST" });
  },

  detectImage(file) {
    return upload("/api/inspections/detect", file);
  },

  detectVideo(file) {
    return upload("/api/video/detect", file);
  },

  detectRealtimeFrame(file, payload = {}) {
    return upload("/api/video/realtime-frame", file, payload);
  },

  listWorkOrders() {
    return request("/api/work-orders");
  },

  startWorkOrder(workOrderId) {
    return request(`/api/work-orders/${workOrderId}/start`, { method: "POST" });
  },

  submitReview(workOrderId, file) {
    return upload(`/api/work-orders/${workOrderId}/review`, file);
  },

  compareRectification(workOrderId) {
    return request(`/api/work-orders/${workOrderId}/compare`, { method: "POST" });
  },

  getRiskForecast(days = 7, forecastDays = 3) {
    return request(`/api/analysis/risk-forecast?days=${days}&forecast_days=${forecastDays}`);
  },

  askSafetyAssistant(payload) {
    return request("/api/assistant/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  },

  generateReport(inspectionId) {
    return request(`/api/inspections/${inspectionId}/report`, { method: "POST" });
  },

  getReport(reportId) {
    return request(`/api/reports/${reportId}`);
  },

  reportPdfUrl(reportId) {
    return `${API_BASE_URL}/api/reports/${reportId}/pdf`;
  }
};
