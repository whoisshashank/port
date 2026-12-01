const input = document.querySelector("#video-input");
const dropZone = document.querySelector("#drop-zone");
const fileName = document.querySelector("#file-name");
const renderButton = document.querySelector("#render-button");
const progressWrap = document.querySelector("#progress-wrap");
const progressBar = document.querySelector("#progress-bar");
const progressValue = document.querySelector("#progress-value");
const statusText = document.querySelector("#status-text");
const result = document.querySelector("#result");
const preview = document.querySelector("#preview");
const downloadButton = document.querySelector("#download-button");
const backLink = document.querySelector(".back-link");

backLink.addEventListener("click", (event) => {
  if (window.history.length > 1) {
    event.preventDefault();
    window.history.back();
  }
});

input.addEventListener("change", () => {
  if (input.files.length) {
    fileName.textContent = input.files[0].name;
    renderButton.disabled = false;
  }
});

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
  if (event.dataTransfer.files.length) {
    input.files = event.dataTransfer.files;
    fileName.textContent = event.dataTransfer.files[0].name;
    renderButton.disabled = false;
  }
});

renderButton.addEventListener("click", async () => {
  if (!input.files.length) return;

  const formData = new FormData();
  formData.append("video", input.files[0]);

  renderButton.disabled = true;
  result.hidden = true;
  progressWrap.hidden = false;
  progressBar.style.width = "0%";
  progressValue.textContent = "0%";
  statusText.textContent = "Uploading...";

  try {
    const uploadResponse = await fetch("/upload", {
      method: "POST",
      body: formData,
    });
    const uploadData = await uploadResponse.json();
    if (!uploadResponse.ok) throw new Error(uploadData.error);

    const jobId = uploadData.job_id;
    const timer = setInterval(async () => {
      const response = await fetch(`/status/${jobId}`);
      const job = await response.json();
      if (!response.ok) throw new Error(job.error);

      progressBar.style.width = `${job.progress}%`;
      progressValue.textContent = `${job.progress}%`;
      statusText.textContent =
        job.status === "processing" ? "Rendering..." : "Preparing...";

      if (job.status === "complete") {
        clearInterval(timer);
        progressWrap.hidden = true;
        preview.src = `/preview/${jobId}`;
        downloadButton.href = `/download/${jobId}`;
        result.hidden = false;
        renderButton.disabled = false;
      } else if (job.status === "error") {
        clearInterval(timer);
        statusText.textContent = job.error;
        renderButton.disabled = false;
      }
    }, 1000);
  } catch (error) {
    statusText.textContent = error.message;
    renderButton.disabled = false;
  }
});
