// About can open over a performance or in a tab of its own. During play
// copy the M already following the voices, including any strokes in flight.
import { mountStudy } from "./stray-signals.js";

export function aboutMark(root, live = () => null) {
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let request, demo, mirror, last, visible;
  function clear() {
    cancelAnimationFrame(request);
    demo?.dispose();
    mirror?.remove();
    demo = mirror = last = null;
  }
  function paint(time) {
    const source = live();
    if (source?.width > 1) {
      if (!mirror) {
        if (demo) { demo.dispose(); demo = last = null; }
        mirror = document.createElement("canvas");
        root.append(mirror);
      }
      if (mirror.width !== source.width) mirror.width = source.width;
      if (mirror.height !== source.height) mirror.height = source.height;
      const brush = mirror.getContext("2d");
      brush.clearRect(0, 0, mirror.width, mirror.height);
      brush.drawImage(source, 0, 0);
    } else {
      // A silent wash of colour across the three lines. No audio engine.
      if (!demo) {
        mirror?.remove();
        mirror = null;
        demo = mountStudy(root, "Light & Ink", {
          values: { mark: "m", medium: "rgb", transparent: true }, onError: clear
        });
      }
      const t = time / 1000;
      const pulse = last == null || t - last >= 1.8;
      if (pulse) last = t;
      demo.frame(t, pulse ? [{ name: "chord", tones: [400, 900, 0] }] : []);
    }
  }
  function draw(time) {
    request = requestAnimationFrame(draw);
    try { paint(time); }
    catch { clear(); }  // The static icon remains if canvas is unavailable.
  }
  function start() {
    clear();
    if (visible && !still.matches) request = requestAnimationFrame(draw);
  }
  const observer = new IntersectionObserver(entries => {
    visible = entries.at(-1).isIntersecting;
    start();
  });
  observer.observe(root);
  still.addEventListener("change", start);
  return () => {
    observer.disconnect();
    observer.takeRecords();
    still.removeEventListener("change", start);
    clear();
  };
}

const heading = document.getElementById("aboutMark");
if (heading) aboutMark(heading);
