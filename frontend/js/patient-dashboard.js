async function loadPatientDashboard() {
  const message = document.getElementById("dashboardMessage");
  try {
    const response = await fetch("/patient/dashboard", { credentials: "same-origin" });
    if (response.status === 401 || response.status === 403) { window.location.href = "/login.html"; return; }
    const data = await response.json();
    if (!response.ok || data.status !== "success") throw new Error(data.message || "Could not load dashboard.");
    const name = data.name || "Patient";
    document.getElementById("welcomeName").textContent = name.split(" ")[0];
    document.getElementById("sidebarName").textContent = name;
    document.getElementById("userAvatar").textContent = name.trim().charAt(0).toUpperCase();
    document.getElementById("totalScreenings").textContent = data.total_screenings ?? 0;

    const latest = data.latest;
    if (latest) {
      document.getElementById("latestDate").textContent = formatDate(latest.created_at, true);
      document.getElementById("latestLabel").textContent = "Most recent saved screening";
      document.getElementById("latestPrediction").textContent = latest.prediction || "—";
      document.getElementById("latestResultTitle").textContent = latest.prediction || "—";
      document.getElementById("latestResultDate").textContent = formatDate(latest.created_at, false);
      document.getElementById("latestScore").textContent = latest.risk_probability == null ? "Not available" : `${Number(latest.risk_probability).toFixed(2)}%`;
      const isCkd = latest.prediction === "CKD";
      document.getElementById("latestSymbol").textContent = isCkd ? "!" : "✓";
      document.getElementById("latestSymbol").classList.toggle("risk-symbol", isCkd);
      document.getElementById("latestDetails").hidden = false;
      document.getElementById("latestEmpty").hidden = true;
    } else {
      document.getElementById("latestDate").textContent = "—";
      document.getElementById("latestPrediction").textContent = "—";
    }
    renderHistory(data.history || []);
  } catch (error) {
    message.textContent = error.message;
    message.classList.add("error-text");
  }
}
function formatDate(value, short) {
  if (!value) return "—";
  const date = new Date(value.replace(" ", "T") + (value.endsWith("Z") ? "" : "Z"));
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, short ? { day: "numeric", month: "short", year: "numeric" } : { dateStyle: "medium", timeStyle: "short" }).format(date);
}
function renderHistory(items) {
  const body = document.getElementById("historyRows");
  body.replaceChildren();
  if (!items.length) {
    const row = document.createElement("tr"); const cell = document.createElement("td");
    cell.colSpan = 5; cell.className = "table-empty"; cell.textContent = "No screening records yet. Your completed screenings will appear here.";
    row.appendChild(cell); body.appendChild(row); return;
  }
  items.forEach(item => {
    const row = document.createElement("tr");
    const values = [
      `#${item.id}`,
      formatDate(item.created_at, true),
      item.prediction,
      item.risk_probability == null ? "Not available" : `${Number(item.risk_probability).toFixed(2)}%`
    ];
    values.forEach((value, index) => {
      const cell = document.createElement("td"); cell.textContent = value;
      if (index === 2) {
        const badge = document.createElement("span");
        badge.className = `prediction-badge ${item.prediction === "CKD" ? "badge-risk" : "badge-clear"}`;
        badge.textContent = value; cell.replaceChildren(badge);
      }
      row.appendChild(cell);
    });
    const actionCell = document.createElement("td");
    const detailsButton = document.createElement("button");
    detailsButton.type = "button"; detailsButton.className = "history-detail-btn";
    detailsButton.textContent = "View SHAP";
    actionCell.appendChild(detailsButton); row.appendChild(actionCell);
    const detailRow = document.createElement("tr");
    const detailCell = document.createElement("td"); detailCell.colSpan = 5;
    const detailBox = document.createElement("div"); detailBox.className = "history-explanation"; detailBox.hidden = true;
    const heading = document.createElement("strong"); heading.textContent = "Why the model made this prediction";
    const note = document.createElement("p");
    const explanation = item.explanation || {};
    note.textContent = explanation.note || "No explanation note is available for this screening.";
    detailBox.append(heading, note);
    const features = Array.isArray(explanation.features) ? explanation.features.slice(0, 5) : [];
    if (features.length) {
      const list = document.createElement("ul");
      features.forEach(feature => {
        const li = document.createElement("li");
        const name = document.createElement("b"); name.textContent = feature.feature || "Feature";
        const value = document.createElement("span"); value.textContent = `Value: ${feature.value ?? "—"}`;
        const contribution = document.createElement("em");
        const amount = Number(feature.contribution);
        contribution.textContent = `${feature.direction === "towards_ckd" ? "Towards CKD" : "Away from CKD"} · ${Number.isFinite(amount) ? amount.toFixed(4) : "—"}`;
        li.append(name, value, contribution); list.appendChild(li);
      });
      detailBox.appendChild(list);
    } else {
      const unavailable = document.createElement("p"); unavailable.textContent = "SHAP details are unavailable for this screening.";
      detailBox.appendChild(unavailable);
    }
    detailCell.appendChild(detailBox); detailRow.appendChild(detailCell);
    detailsButton.addEventListener("click", () => {
      detailBox.hidden = !detailBox.hidden;
      detailsButton.textContent = detailBox.hidden ? "View SHAP" : "Hide SHAP";
    });
    body.append(row, detailRow);
  });
}
async function logout() {
  try {
    const tokenResponse = await fetch("/csrf-token");
    const tokenData = await tokenResponse.json();
    const response = await fetch("/logout", { method: "POST", headers: { "X-CSRF-Token": tokenData.csrf_token }, credentials: "same-origin" });
    if (response.ok) window.location.href = "/login.html";
    else throw new Error("Sign out failed. Please try again.");
  } catch (error) { document.getElementById("dashboardMessage").textContent = error.message; }
}
loadPatientDashboard();
