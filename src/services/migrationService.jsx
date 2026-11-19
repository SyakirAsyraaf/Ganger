// src/services/migrationService.jsx

const API_BASE_URL = "http://localhost:8000/api";

// UC-08: Upload Android Project (.zip archive)
export const uploadAndroidZip = async (file, projectName = "") => {
  const formData = new FormData();
  formData.append("file", file);
  if (projectName) formData.append("project_name", projectName);

  const response = await fetch(`${API_BASE_URL}/projects/upload`, {
    method: "POST",
    body: formData,
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to upload Android ZIP project.");
  }
  return data.data;
};

// UC-08 (Alternative): Upload local Android project folder files
export const uploadAndroidFolder = async (projectName, files) => {
  const response = await fetch(`${API_BASE_URL}/projects/upload-folder`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_name: projectName, files }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to import local Android folder.");
  }
  return data.data;
};

// UC-09: Submit GitHub Repository Link
export const fetchGitHubRepo = async (repoUrl) => {
  const response = await fetch(`${API_BASE_URL}/projects/import/github`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repo_url: repoUrl }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to fetch GitHub repository.");
  }
  return data.data;
};

// List all imported projects
export const fetchAllProjects = async () => {
  const response = await fetch(`${API_BASE_URL}/projects`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load imported projects.");
  }
  return data.projects || [];
};

// UC-11: View Imported Project Details
export const fetchProjectDetails = async (projectId) => {
  const response = await fetch(`${API_BASE_URL}/projects/${projectId}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load project details.");
  }
  return data.data;
};

// UC-10: Update selected files for a project
export const saveProjectFileSelection = async (projectId, selectedPaths) => {
  const response = await fetch(`${API_BASE_URL}/projects/${projectId}/selection`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ selected_paths: selectedPaths }),
  });
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to save file selection.");
  }
  return data.data;
};

// UC-12: Delete Imported Project
export const deleteImportedProject = async (projectId) => {
  const response = await fetch(`${API_BASE_URL}/projects/${projectId}`, {
    method: "DELETE",
  });
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to delete imported project.");
  }
  return true;
};

// MODULE 3 (UC-14 to UC-18): Analyze Source Code, Components, Unsupported APIs, Platform Features & Mappings
export const analyzeProjectCode = async ({ project_id, files }) => {
  const response = await fetch(`${API_BASE_URL}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      project_id: project_id || null,
      files: files || [],
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to analyze Android source code.");
  }
  return data.data;
};

// MODULE 3 (UC-19 to UC-23): Execute Scoped Translation Pipeline
export const migrateProject = async ({ view_name, scope, files, xml_code, kotlin_code }) => {
  const response = await fetch(`${API_BASE_URL}/migrate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      view_name: view_name || "MainAppView",
      scope: scope || "all",
      files: files || [],
      xml_code: xml_code || "",
      kotlin_code: kotlin_code || "",
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to execute migration pipeline.");
  }

  const list = Array.isArray(data.converted_files) ? data.converted_files : [];
  const verified = list.filter((f) => f.verification === "Verified").length;

  return {
    ...data,
    generated_code: data.generated_code || data.swift_code || "",
    converted_files: list,
    component_mappings: Array.isArray(data.component_mappings) ? data.component_mappings : [],
    metrics: data.metrics || {
      duration_seconds: 0,
      quality_score: list.length ? Math.round((verified / list.length) * 100) : 0,
    },
  };
};