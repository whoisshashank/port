const API_BASE = "http://127.0.0.1:5000/api";
const input = document.querySelector("#video-input");
const dropZone = document.querySelector("#drop-zone");
const fileName = document.querySelector("#file-name");
const renderButton = document.querySelector("#render-button");
const progressWrap = document.querySelector("#progress-wrap");
const statusText = document.querySelector("#status-text");
const result = document.querySelector("#result");
const preview = document.querySelector("#preview");
const downloadButton = document.querySelector("#download-button");

function chooseFile(file) {
  if (!file) return;
  const transfer = new DataTransfer();
  transfer.items.add(file);
  input.files = transfer.files;
  fileName.textContent = file.name;
  renderButton.disabled = false;
  result.hidden = true;
  statusText.textContent = "Video ready to render.";
}

input.addEventListener("change", () => chooseFile(input.files[0]));

for (const eventName of ["dragenter", "dragover"]) {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
  });
}

for (const eventName of ["dragleave", "drop"]) {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
  });
}

dropZone.addEventListener("drop", (event) => {
  chooseFile(event.dataTransfer.files[0]);
});

async function getJson(response) {
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || `Request failed (${response.status}).`);
  }
  return payload;
}

renderButton.addEventListener("click", async () => {
  if (!input.files.length) return;

  renderButton.disabled = true;
  result.hidden = true;
  progressWrap.hidden = false;
  statusText.textContent = "Uploading video...";

  try {
    const formData = new FormData();
    formData.append("video", input.files[0]);
    const upload = await getJson(await fetch(`${API_BASE}/upload`, {
      method: "POST",
      body: formData,
    }));

    statusText.textContent = "Rendering video...";
    while (true) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      const job = await getJson(await fetch(`${API_BASE}/status/${upload.job_id}`));
      if (job.status === "error") throw new Error(job.error);
      if (job.status !== "complete") continue;

      preview.src = `${API_BASE}/preview/${upload.job_id}`;
      downloadButton.href = `${API_BASE}/download/${upload.job_id}`;
      result.hidden = false;
      progressWrap.hidden = true;
      statusText.textContent = "Render complete.";
      renderButton.disabled = false;
      break;
    }
  } catch (error) {
    progressWrap.hidden = true;
    statusText.textContent = error instanceof TypeError
      ? "Could not reach the local renderer. Start .venv\\Scripts\\python.exe effects\\app.py and retry."
      : error.message;
    renderButton.disabled = false;
  }
});
