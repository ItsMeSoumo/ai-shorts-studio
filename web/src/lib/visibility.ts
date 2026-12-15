/** Polling that pauses while the browser tab is hidden (another tab in front, or the window minimised).
 * A studio page left open all day then sends no requests, so it costs nothing on the serverless studio (ADR-0033)
 * and puts no load on the server. When the tab is shown again the work runs at once, so the page is fresh. */

/** Run `fn` every `ms` while the tab is visible, and once right away when it becomes visible. Returns stop(). */
export function every(fn: () => void, ms: number): () => void {
  const tick = () => {
    if (!document.hidden) fn();
  };
  let timer = window.setInterval(tick, ms);
  // On return: refresh now and restart the clock, so a pending tick does not fire a second refresh straight after.
  const onVisibility = () => {
    window.clearInterval(timer);
    if (document.hidden) return;
    fn();
    timer = window.setInterval(tick, ms);
  };
  document.addEventListener("visibilitychange", onVisibility);
  return () => {
    window.clearInterval(timer);
    document.removeEventListener("visibilitychange", onVisibility);
  };
}

/** Like setTimeout, but when the time is up while the tab is hidden, wait until it is visible. Returns cancel(). */
export function later(fn: () => void, ms: number): () => void {
  let done = false;
  const onVisible = () => {
    if (!document.hidden) fire();
  };
  const fire = () => {
    if (done) return;
    cancel();
    fn();
  };
  const timer = window.setTimeout(() => {
    if (document.hidden) document.addEventListener("visibilitychange", onVisible);
    else fire();
  }, ms);
  function cancel() {
    done = true;
    window.clearTimeout(timer);
    document.removeEventListener("visibilitychange", onVisible);
  }
  return cancel;
}
