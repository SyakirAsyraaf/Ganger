// src/services/migrationService.js

const API_BASE_URL = "http://localhost:8000/api";

export const fetchGitHubRepo = async (repoUrl) => {
    const response = await fetch(`${API_BASE_URL}/github/fetch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo_url: repoUrl }),
    });

    const data = await response.json();
    if (!response.ok || !data.success) {
        throw new Error(data.error || "Failed to fetch GitHub repository.");
    }
    return data.data; // Returns { owner, repo, files, total_files, total_loc }
};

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
        metrics: data.metrics || {
            duration_seconds: 0,
            quality_score: list.length ? Math.round((verified / list.length) * 100) : 0,
        },
    };
};