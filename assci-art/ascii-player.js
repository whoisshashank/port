(() => {
  const animations = window.portfolioAsciiFrames || {};
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  document.querySelectorAll("[data-ascii-video]").forEach((element) => {
    const animation = animations[element.dataset.asciiVideo];
    if (!animation || !Array.isArray(animation.frames) || animation.frames.length === 0) {
      console.error(`Missing ASCII animation: ${element.dataset.asciiVideo}`);
      return;
    }

    let frameIndex = 0;
    let timerId;
    const showFrame = () => {
      element.textContent = animation.frames[frameIndex];
      frameIndex = (frameIndex + 1) % animation.frames.length;
    };
    const start = () => {
      if (!timerId && !document.hidden && !reduceMotion) {
        timerId = window.setInterval(showFrame, animation.interval);
      }
    };
    const stop = () => {
      window.clearInterval(timerId);
      timerId = undefined;
    };

    showFrame();
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) stop();
      else start();
    });
    start();
  });
})();
