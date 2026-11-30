// Fill clearly-labelled illustrative demo values. These are not real patient data.
const sampleButton = document.getElementById("sampleButton");
if (sampleButton) {
  sampleButton.addEventListener("click", () => {
    const sampleData = {
      age: 48, bp: 80, sg: 1.020, al: 1, su: 0,
      bgr: 121, bu: 36, sc: 1.2, hemo: 15.4,
      sod: 135, pot: 4.5, pcv: 44, wc: 7800, rc: 5.2
    };
    Object.entries(sampleData).forEach(([id, value]) => {
      const input = document.getElementById(id);
      if (input) input.value = value;
    });
    sampleButton.textContent = "Example Values Filled ✓";
  });
}

const form = document.getElementById("screeningForm");
if (form) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = document.getElementById("predictButton");
    const status = document.getElementById("statusMessage");
    if (!form.checkValidity()) { form.reportValidity(); return; }

    const ids = ["age", "bp", "sg", "al", "su", "bgr", "bu", "sc", "sod", "pot", "hemo", "pcv", "wc", "rc"];
    const patientData = {};
    ids.forEach((id) => {
      const value = document.getElementById(id)?.value.trim();
      if (value !== undefined && value !== "") patientData[id] = Number(value);
    });

    try {
      button.disabled = true;
      button.textContent = "Analyzing securely…";
      status.textContent = "Sending measurements to the CKD AI model…";

      const csrfResponse = await fetch("/csrf-token", {
        method: "GET", credentials: "same-origin", cache: "no-store"
      });
      const csrfData = await csrfResponse.json();
      if (!csrfResponse.ok || !csrfData.csrf_token) {
        throw new Error("Unable to get security token. Please refresh and log in again.");
      }

      const response = await fetch("/predict", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfData.csrf_token
        },
        body: JSON.stringify(patientData)
      });
      const result = await response.json();
      if (!response.ok || result.status !== "success") {
        throw new Error(result.message || "Prediction failed.");
      }
      localStorage.setItem("ckdResult", JSON.stringify(result));
      status.textContent = "Screening complete. Opening your result…";
      window.location.href = "/result.html";
    } catch (error) {
      status.textContent = error.message || "Something went wrong.";
      button.disabled = false;
      button.textContent = "Run AI screening →";
    }
  });
}
