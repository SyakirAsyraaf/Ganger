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

// MODULE 3 (UC-14 to UC-18): Analyze Source Code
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

// MODULE 4 (UC-24): Generate SwiftUI Layout & Interactive UI Tree from XML
export const generateSwiftUILayout = async ({ xml_code, view_name }) => {
  const response = await fetch(`${API_BASE_URL}/ui/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      xml_code: xml_code || "",
      view_name: view_name || "MigratedView",
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to generate SwiftUI layout.");
  }
  return data.data;
};

// MODULE 4 (UC-27): Download all generated SwiftUI views as a ZIP archive
export const downloadSwiftUIBundle = async (swiftFiles, bundleName = "SwiftUI_Views") => {
  const response = await fetch(`${API_BASE_URL}/ui/download-bundle`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      files: swiftFiles,
      bundle_name: bundleName,
    }),
  });

  if (!response.ok) {
    let errMsg = "Failed to download SwiftUI bundle.";
    try {
      const errJson = await response.json();
      errMsg = errJson.error || errMsg;
    } catch {
      // ignore json parse error
    }
    throw new Error(errMsg);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${bundleName}.zip`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
  return true;
};

// MODULE 3 & 4: Execute Scoped Translation Pipeline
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

// =========================================================
// MODULE 5: iOS PROJECT GENERATION (UC-28 to UC-31)
// =========================================================

export const generateIOSProject = async ({
  source_project_id,
  app_name,
  bundle_id,
  ios_target,
  scope,
  converted_files,
  files,
  revision,
}) => {
  const response = await fetch(`${API_BASE_URL}/ios-projects/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      source_project_id: source_project_id || null,
      app_name: app_name || "MigratedIOSApp",
      bundle_id: bundle_id || "",
      ios_target: ios_target || "17.0",
      scope: scope || "all",
      converted_files: converted_files || [],
      files: files || [],
      revision: revision || 1,
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to generate iOS project.");
  }
  return data;
};

export const fetchGeneratedProjects = async () => {
  const response = await fetch(`${API_BASE_URL}/ios-projects`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to fetch generated iOS projects.");
  }
  return data.projects || [];
};

export const fetchGeneratedProjectDetails = async (genId) => {
  const response = await fetch(`${API_BASE_URL}/ios-projects/${genId}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load generated project details.");
  }
  return data.data;
};

export const downloadGeneratedIOSProject = async (genId, fallbackFileName = "MigratedIOSApp_iOS.zip") => {
  const response = await fetch(`${API_BASE_URL}/ios-projects/${genId}/download`);
  if (!response.ok) {
    let errMsg = "Failed to download generated iOS project.";
    try {
      const errJson = await response.json();
      errMsg = errJson.error || errMsg;
    } catch {
      // ignore json parse failure
    }
    throw new Error(errMsg);
  }

  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : fallbackFileName;

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
  return true;
};

export const rerunIOSMigration = async (
  genId,
  { app_name, bundle_id, ios_target, scope, source_project_id, files }
) => {
  const response = await fetch(`${API_BASE_URL}/ios-projects/${genId}/rerun`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      app_name,
      bundle_id,
      ios_target,
      scope,
      source_project_id: source_project_id || null,
      files: files || [],
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to re-run migration.");
  }
  return data;
};

// =========================================================
// MODULE 6: CODE VERIFICATION & VALIDATION (UC-32 to UC-38)
// =========================================================

// UC-32 & UC-33: Run Static Code Analysis & Syntax Validation
export const runCodeVerification = async (generatedProjectId = null) => {
  const response = await fetch(`${API_BASE_URL}/verifications/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      generated_project_id: generatedProjectId || null,
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to run code verification.");
  }
  return data.data;
};

// UC-34 & UC-38: List all verification reports
export const fetchVerificationReports = async () => {
  const response = await fetch(`${API_BASE_URL}/verifications`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load verification reports.");
  }
  return data.reports || [];
};

// UC-34, UC-35 & UC-38: Fetch single verification report with issues and proofs
export const fetchVerificationReportDetails = async (reportId) => {
  const response = await fetch(`${API_BASE_URL}/verifications/${reportId}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load verification report details.");
  }
  return data.data;
};

// UC-36: Verifier submits verification review decision
export const submitVerifierReview = async (
  reportId,
  { decision, verifier_name, verifier_role, verifier_notes }
) => {
  const response = await fetch(`${API_BASE_URL}/verifications/${reportId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      decision,
      verifier_name,
      verifier_role,
      verifier_notes,
    }),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to submit verifier review.");
  }
  return data.data;
};

// UC-37: Verifier uploads verification proof artifact
export const uploadVerificationProof = async (
  reportId,
  { file, uploaded_by, verifier_role, notes }
) => {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("uploaded_by", uploaded_by || "Verifier");
  formData.append("verifier_role", verifier_role || "");
  if (notes) formData.append("notes", notes);

  const response = await fetch(`${API_BASE_URL}/verifications/${reportId}/proofs`, {
    method: "POST",
    body: formData,
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to upload verification proof.");
  }
  return data.data;
};

// UC-37 / UC-38: Download proof file
export const downloadVerificationProof = async (proofId, fallbackName = "verification_proof") => {
  const response = await fetch(`${API_BASE_URL}/verifications/proofs/${proofId}/download`);
  if (!response.ok) {
    throw new Error("Failed to download verification proof file.");
  }

  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : fallbackName;

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
  return true;
};

// =========================================================
// MODULE 7: REPORTING AND DASHBOARD (UC-39 to UC-45)
// =========================================================

// UC-39: View Conversion Dashboard (User or Admin)
export const fetchDashboardData = async (role = "user") => {
  const response = await fetch(
    `${API_BASE_URL}/dashboard?role=${encodeURIComponent(role || "user")}`
  );
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load conversion dashboard metrics.");
  }
  return data.data;
};

// UC-40 & UC-41: View and Filter Migration Reports
export const fetchMigrationReports = async (filters = {}) => {
  const params = new URLSearchParams();
  if (filters.search) params.set("search", filters.search);
  if (filters.status && filters.status !== "ALL") params.set("status", filters.status);
  if (filters.scope && filters.scope !== "ALL") params.set("scope", filters.scope);
  if (filters.min_score) params.set("min_score", String(filters.min_score));
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);

  const qs = params.toString();
  const response = await fetch(`${API_BASE_URL}/reports${qs ? `?${qs}` : ""}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load migration reports.");
  }
  return {
    reports: data.reports || [],
    summary: data.summary || {},
  };
};

// UC-40, UC-44 & UC-45: Fetch Single Detailed Migration Report
export const fetchMigrationReportById = async (reportId) => {
  const response = await fetch(`${API_BASE_URL}/reports/${reportId}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load migration report details.");
  }
  return data.data;
};

// UC-44 & UC-45: View Evaluation Score & Migration Summary
export const fetchMigrationSummary = async (filters = {}) => {
  const params = new URLSearchParams();
  if (filters.search) params.set("search", filters.search);
  if (filters.status && filters.status !== "ALL") params.set("status", filters.status);
  if (filters.scope && filters.scope !== "ALL") params.set("scope", filters.scope);
  if (filters.min_score) params.set("min_score", String(filters.min_score));
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);

  const qs = params.toString();
  const response = await fetch(`${API_BASE_URL}/reports/summary${qs ? `?${qs}` : ""}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load migration summary.");
  }
  return data.data;
};

// UC-43: View Migration History
export const fetchMigrationHistory = async (limit = 30) => {
  const response = await fetch(`${API_BASE_URL}/reports/history?limit=${limit}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load migration history.");
  }
  return data.history || [];
};

// UC-42: Export Migration Report (CSV, JSON, or HTML)
export const exportMigrationReport = async ({
  format = "csv",
  report_id = null,
  filters = {},
}) => {
  const params = new URLSearchParams();
  params.set("format", format);
  if (report_id) params.set("report_id", String(report_id));
  if (filters.search) params.set("search", filters.search);
  if (filters.status && filters.status !== "ALL") params.set("status", filters.status);
  if (filters.scope && filters.scope !== "ALL") params.set("scope", filters.scope);
  if (filters.min_score) params.set("min_score", String(filters.min_score));
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);

  const response = await fetch(`${API_BASE_URL}/reports/export?${params.toString()}`);
  if (!response.ok) {
    let errMsg = "Failed to export migration report.";
    try {
      const errJson = await response.json();
      errMsg = errJson.error || errMsg;
    } catch {
      // ignore json parse failure
    }
    throw new Error(errMsg);
  }

  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : `Ganger_Migration_Report.${format}`;

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
  return true;
};

// =========================================================
// MODULE 8: COLLABORATION AND GROUP MANAGEMENT (UC-46 to UC-52)
// =========================================================

// List Collaboration Groups accessible to User or Admin
export const fetchCollaborationGroups = async ({ userId = null, role = "user" } = {}) => {
  const params = new URLSearchParams();
  if (userId) params.set("user_id", String(userId));
  if (role) params.set("role", role);

  const qs = params.toString();
  const response = await fetch(`${API_BASE_URL}/groups${qs ? `?${qs}` : ""}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load collaboration groups.");
  }
  return data.groups || [];
};

// Inspect Single Collaboration Group Details
export const fetchCollaborationGroupById = async (groupId) => {
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load collaboration group details.");
  }
  return data.data;
};

// UC-46: Create Collaboration Group (Admin)
export const createCollaborationGroup = async ({
  name,
  description = "",
  project_id = null,
  project_name = "",
  member_ids = [],
  created_by = "Admin",
  actor_role = "admin",
}) => {
  const response = await fetch(`${API_BASE_URL}/groups`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      description,
      project_id,
      project_name,
      member_ids,
      created_by,
      actor_role,
    }),
  });
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to create collaboration group.");
  }
  return data.data;
};

// Update Collaboration Group Metadata / Linked Project (Admin)
export const updateCollaborationGroup = async (
  groupId,
  { name, description, project_id, project_name, actor_role = "admin" }
) => {
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      description,
      project_id,
      project_name,
      actor_role,
    }),
  });
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to update collaboration group.");
  }
  return data.data;
};

// Delete Collaboration Group (Admin)
export const deleteCollaborationGroup = async (groupId, actor_role = "admin") => {
  const response = await fetch(
    `${API_BASE_URL}/groups/${groupId}?actor_role=${encodeURIComponent(actor_role)}`,
    { method: "DELETE" }
  );
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to delete collaboration group.");
  }
  return true;
};

// UC-47: Assign User to Group (Admin)
export const assignUserToGroup = async (
  groupId,
  { user_id, group_role = "Developer", actor_role = "admin" }
) => {
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}/members`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id, group_role, actor_role }),
  });
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to assign user to group.");
  }
  return data.data;
};

// UC-48: Remove User from Group (Admin)
export const removeUserFromGroup = async (groupId, userId, actor_role = "admin") => {
  const response = await fetch(
    `${API_BASE_URL}/groups/${groupId}/members/${userId}?actor_role=${encodeURIComponent(actor_role)}`,
    { method: "DELETE" }
  );
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to remove user from group.");
  }
  return data.data;
};

// UC-49: View Group Members (User / Admin)
export const fetchGroupMembers = async (groupId) => {
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}/members`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load group members.");
  }
  return data.members || [];
};

// UC-50: View Group Project Progress (User / Admin)
export const fetchGroupProjectProgress = async (groupId) => {
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}/progress`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load group project progress.");
  }
  return data.data;
};

// UC-52: View Group Chat History (User)
export const fetchGroupChatHistory = async (groupId, search = "") => {
  const qs = search ? `?search=${encodeURIComponent(search)}` : "";
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}/messages${qs}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to load group chat history.");
  }
  return data.messages || [];
};

// UC-51: Send Message in Group Chat (User)
export const sendGroupChatMessage = async (
  groupId,
  { sender_id, sender_name, sender_role = "user", message_text, attachment_ref = "" }
) => {
  const response = await fetch(`${API_BASE_URL}/groups/${groupId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sender_id,
      sender_name,
      sender_role,
      message_text,
      attachment_ref,
    }),
  });
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error || "Failed to send message in group chat.");
  }
  return data.data;
};