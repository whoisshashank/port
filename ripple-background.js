(function () {
  const canvases = document.querySelectorAll(".ripple-background");
  if (!canvases.length) return;

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const surfaces = Array.from(canvases).map(function (canvas) {
    return { canvas: canvas, context: canvas.getContext("2d") };
  });
  let previousPoint = null;
  let lastMoveTime = 0;
  let lastFrameTime = performance.now();

  function resize() {
    surfaces.forEach(function (surface) {
      surface.canvas.width = window.innerWidth;
      surface.canvas.height = window.innerHeight;
      surface.canvas.style.width = window.innerWidth + "px";
      surface.canvas.style.height = window.innerHeight + "px";
    });
  }

  function drawSegment(context, start, end, width, offsetX, offsetY, blur, opacity) {
    context.filter = "blur(" + blur + "px)";
    context.strokeStyle = "rgba(220, 220, 220, " + opacity + ")";
    context.lineWidth = width;
    context.beginPath();
    context.moveTo(start.x + offsetX, start.y + offsetY);
    context.lineTo(end.x + offsetX, end.y + offsetY);
    context.stroke();
  }

  function movePointer(event) {
    if (reducedMotion) return;
    const point = event.touches ? event.touches[0] : event;
    if (!point) return;

    const currentPoint = { x: point.clientX, y: point.clientY };
    const now = performance.now();
    if (previousPoint) {
      const dx = currentPoint.x - previousPoint.x;
      const dy = currentPoint.y - previousPoint.y;
      const distance = Math.hypot(dx, dy);

      if (distance > 1) {
        const speed = distance / Math.max(8, now - lastMoveTime);
        const width = Math.max(74, Math.min(132, 74 + speed * 55));
        const normalX = -dy / distance;
        const normalY = dx / distance;

        surfaces.forEach(function (surface) {
          const context = surface.context;
          context.save();
          context.globalCompositeOperation = "source-over";
          context.lineCap = "round";
          context.lineJoin = "round";
          drawSegment(context, previousPoint, currentPoint, width, 0, 0, 22, 0.48);
          drawSegment(context, previousPoint, currentPoint, width * 0.24, normalX * width * 0.2, normalY * width * 0.2, 8, 0.2);
          drawSegment(context, previousPoint, currentPoint, width * 0.24, -normalX * width * 0.2, -normalY * width * 0.2, 8, 0.2);
          context.restore();
        });
      }
    }

    previousPoint = currentPoint;
    lastMoveTime = now;
  }

  function fadeTrail(now) {
    const elapsed = Math.min(32, now - lastFrameTime);
    lastFrameTime = now;
    const fade = 1 - Math.exp(-elapsed / 520);

    surfaces.forEach(function (surface) {
      const context = surface.context;
      context.save();
      context.globalCompositeOperation = "destination-out";
      context.filter = "none";
      context.fillStyle = "rgba(0, 0, 0, " + fade + ")";
      context.fillRect(0, 0, surface.canvas.width, surface.canvas.height);
      context.restore();
    });

    if (!reducedMotion) requestAnimationFrame(fadeTrail);
  }

  resize();
  window.addEventListener("resize", resize);
  window.addEventListener("mousemove", movePointer, { passive: true });
  window.addEventListener("touchmove", movePointer, { passive: true });
  window.addEventListener("mouseleave", function () {
    previousPoint = null;
  });

  if (!reducedMotion) requestAnimationFrame(fadeTrail);
})();
