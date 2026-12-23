// src/services/authService.jsx
const API_BASE_URL = "http://127.0.0.1:8000/api";

async function parseResponse(response, fallbackMsg) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok || !data.success) {
    const err = new Error(data.error || fallbackMsg);
    err.status = response.status;
    err.locked = Boolean(data.locked);
    throw err;
  }
  return data;
}

// Check whether the users table is empty
export const checkSetupStatus = async () => {
  const res = await fetch(`${API_BASE_URL}/auth/setup-status`);
  const data = await parseResponse(res, "Failed to verify setup status.");
  return Boolean(data.needs_setup);
};

// One-time, self-locking initial admin creation
export const setupInitialAdmin = async ({ name, email, password }) => {
  const res = await fetch(`${API_BASE_URL}/auth/setup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
  });
  return parseResponse(res, "Failed to complete initial setup.");
};

// UC-01: Unified Login
export const loginUser = async (email, password) => {
  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await parseResponse(res, "Invalid login credentials.");
  return data.user;
};

// UC-02: Logout
export const logoutUser = async () => {
  try {
    await fetch(`${API_BASE_URL}/auth/logout`, { method: "POST" });
  } catch {
    // Proceed with client session cleanup even if offline
  }
};

// UC-06: Self-service password reset from Login page
export const resetPasswordByEmail = async (email, newPassword) => {
  const res = await fetch(`${API_BASE_URL}/auth/reset-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, new_password: newPassword }),
  });
  return parseResponse(res, "Failed to reset password.");
};

// Fetch all users (Admin)
export const fetchAllUsers = async () => {
  const res = await fetch(`${API_BASE_URL}/users`);
  const data = await parseResponse(res, "Failed to load users.");
  return data.users || [];
};

// UC-03: Create User Account (Admin)
export const createUserAccount = async (payload) => {
  const res = await fetch(`${API_BASE_URL}/users`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await parseResponse(res, "Failed to create user account.");
  return data.user;
};

// UC-04: Deactivate / Reactivate User Account (Admin)
export const setUserAccountStatus = async (userId, status) => {
  const res = await fetch(`${API_BASE_URL}/users/${userId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  const data = await parseResponse(res, "Failed to update account status.");
  return data.user;
};

// UC-05: Delete User Account (Admin)
export const deleteUserAccount = async (userId) => {
  const res = await fetch(`${API_BASE_URL}/users/${userId}`, {
    method: "DELETE",
  });
  return parseResponse(res, "Failed to delete user account.");
};

// UC-06: Admin resets a user's password
export const adminResetUserPassword = async (userId, newPassword) => {
  const res = await fetch(`${API_BASE_URL}/users/${userId}/reset-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ new_password: newPassword }),
  });
  return parseResponse(res, "Failed to reset user password.");
};

// UC-06: Authenticated user changes own password
export const changeOwnPassword = async (userId, currentPassword, newPassword) => {
  const res = await fetch(`${API_BASE_URL}/users/${userId}/change-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });
  return parseResponse(res, "Failed to change password.");
};

// UC-07: Edit User Profile
export const updateUserProfile = async (userId, updates) => {
  const res = await fetch(`${API_BASE_URL}/users/${userId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(updates),
  });
  const data = await parseResponse(res, "Failed to update profile.");
  return data.user;
};