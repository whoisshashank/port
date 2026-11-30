(function () {
  const players = document.querySelectorAll("[data-ascii-video]");

  players.forEach(function (player) {
    const animation = window.asciiVideoFrames && window.asciiVideoFrames[player.dataset.asciiVideo];
    if (!animation || !animation.frames.length) {
      console.error("Missing ASCII video frames for:", player.dataset.asciiVideo);
      return;
    }

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      player.textContent = animation.frames[animation.posterFrame];
      return;
    }

    const fadeDuration = Number(player.dataset.loopFade) || 0;
    const baseOpacity = Number.parseFloat(window.getComputedStyle(player).opacity);
    const cycleDuration = animation.interval * animation.frames.length;
    const storageKey = "ascii-video-start:" + player.dataset.asciiVideo;
    let startTime;
    try {
      startTime = Number(window.sessionStorage.getItem(storageKey));
      if (!Number.isFinite(startTime) || startTime <= 0) {
        startTime = Date.now();
        window.sessionStorage.setItem(storageKey, String(startTime));
      }
    } catch (error) {
      console.error("Could not preserve ASCII video playback across pages:", error);
      startTime = Date.now();
    }

    let lastFrameIndex = -1;
    function renderCurrentFrame() {
      const elapsed = Math.max(0, Date.now() - startTime);
      const frameIndex = Math.floor(elapsed / animation.interval) % animation.frames.length;
      if (fadeDuration > 0 && cycleDuration > fadeDuration * 2) {
        const cyclePosition = elapsed % cycleDuration;
        const fadeFactor = Math.min(1, cyclePosition / fadeDuration, (cycleDuration - cyclePosition) / fadeDuration);
        player.style.opacity = String(baseOpacity * fadeFactor);
      }
      if (frameIndex !== lastFrameIndex) {
        player.textContent = animation.frames[frameIndex];
        lastFrameIndex = frameIndex;
      }
    }

    renderCurrentFrame();
    window.setInterval(renderCurrentFrame, animation.interval);
    window.addEventListener("pageshow", renderCurrentFrame);
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) renderCurrentFrame();
    });
  });
})();
