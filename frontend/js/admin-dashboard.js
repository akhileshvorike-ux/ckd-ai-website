let allUsers = [];
async function loadAdminDashboard() {
  const message = document.getElementById("adminMessage");
  message.textContent = "";
  try {
    const [statsResponse, usersResponse] = await Promise.all([fetch("/admin/dashboard"), fetch("/admin/users")]);
    if (statsResponse.status === 401 || statsResponse.status === 403 || usersResponse.status === 401 || usersResponse.status === 403) { window.location.href = "/login.html"; return; }
    const stats = await statsResponse.json(); const userData = await usersResponse.json();
    if (!statsResponse.ok || stats.status !== "success") throw new Error(stats.message || "Could not load dashboard statistics.");
    if (!usersResponse.ok || userData.status !== "success") throw new Error(userData.message || "Could not load user accounts.");
    setText("totalUsers", stats.total_users); setText("totalPatients", stats.total_patients);
    setText("totalAdmins", stats.total_admins); setText("totalScreenings", stats.total_screenings);
    setText("ckdPredictions", stats.ckd_predictions); setText("notCkdPredictions", stats.not_ckd_predictions);
    const total = Number(stats.total_screenings) || 0;
    const ckd = Number(stats.ckd_predictions) || 0; const notCkd = Number(stats.not_ckd_predictions) || 0;
    const ckdPct = total ? ckd / total * 100 : 0; const notPct = total ? notCkd / total * 100 : 0;
    setText("ckdPercent", `${ckdPct.toFixed(1)}%`); setText("notCkdPercent", `${notPct.toFixed(1)}%`);
    document.getElementById("ckdMeter").style.width = `${ckdPct}%`;
    document.getElementById("notCkdMeter").style.width = `${notPct}%`;
    renderActivity(stats.activity || []);
    allUsers = Array.isArray(userData.users) ? userData.users : [];
    renderUsers(allUsers);
  } catch (error) { message.textContent = error.message; message.classList.add("error-text"); }
}
function setText(id, value) { document.getElementById(id).textContent = value ?? 0; }
function renderActivity(days) {
  const chart = document.getElementById("activityChart"); chart.replaceChildren();
  const max = Math.max(1, ...days.map(day => Number(day.total) || 0));
  days.forEach(day => {
    const column = document.createElement("div"); column.className = "chart-column";
    const count = document.createElement("strong"); count.textContent = day.total;
    const track = document.createElement("div"); track.className = "chart-bar-track";
    const bar = document.createElement("span"); bar.style.height = `${Math.max(4, (Number(day.total) || 0) / max * 100)}%`; track.appendChild(bar);
    const label = document.createElement("small"); label.textContent = day.label;
    column.append(count, track, label); chart.appendChild(column);
  });
}
function renderUsers(users) {
  const body = document.getElementById("usersTable"); body.replaceChildren();
  if (!users.length) { const row = document.createElement("tr"); const cell = document.createElement("td"); cell.colSpan = 5; cell.className = "table-empty"; cell.textContent = "No registered users found."; row.appendChild(cell); body.appendChild(row); return; }
  users.forEach(user => {
    const row = document.createElement("tr");
    [user.id, user.name, user.email].forEach(value => { const cell = document.createElement("td"); cell.textContent = value ?? "—"; row.appendChild(cell); });
    const roleCell = document.createElement("td"); const badge = document.createElement("span"); badge.className = `prediction-badge ${user.role === "admin" ? "badge-admin" : "badge-clear"}`; badge.textContent = user.role || "patient"; roleCell.appendChild(badge); row.appendChild(roleCell);
    const dateCell = document.createElement("td"); dateCell.textContent = user.created_at ? new Date(user.created_at.replace(" ", "T") + "Z").toLocaleDateString() : "—"; row.appendChild(dateCell);
    body.appendChild(row);
  });
}
function filterUsers() {
  const query = document.getElementById("searchUser").value.toLowerCase().trim();
  const role = document.getElementById("roleFilter").value;
  renderUsers(allUsers.filter(user => ((user.name || "").toLowerCase().includes(query) || (user.email || "").toLowerCase().includes(query)) && (role === "all" || user.role === role)));
}
document.getElementById("searchUser").addEventListener("input", filterUsers);
document.getElementById("roleFilter").addEventListener("change", filterUsers);
document.getElementById("refreshDashboard").addEventListener("click", loadAdminDashboard);
async function logout() {
  try {
    const tokenResponse = await fetch("/csrf-token"); const tokenData = await tokenResponse.json();
    const response = await fetch("/logout", { method: "POST", headers: { "X-CSRF-Token": tokenData.csrf_token }, credentials: "same-origin" });
    if (response.ok) window.location.href = "/login.html"; else throw new Error("Sign out failed.");
  } catch (error) { document.getElementById("adminMessage").textContent = error.message; }
}
loadAdminDashboard();
