import { useEffect } from "react";

const IDLE_LIMIT_MS = 15 * 60 * 1000;
const ACTIVITY_EVENTS = ["mousedown", "mousemove", "keydown", "scroll", "touchstart"];

// US-05: logs out after 15 minutes without mouse, keyboard or touch activity.
// While the person is active, pings the server at most every 5 minutes so the
// server-side timer agrees with what they are actually doing.
export function useIdleLogout(onIdle, onActive) {
  useEffect(() => {
    let lastActivity = Date.now();
    let lastPing = Date.now();
    const onActivity = () => {
      if (Date.now() - lastActivity >= IDLE_LIMIT_MS) return;
      lastActivity = Date.now();
      if (lastActivity - lastPing > 5 * 60 * 1000) {
        lastPing = lastActivity;
        onActive();
      }
    };
    const timer = setInterval(() => {
      if (Date.now() - lastActivity >= IDLE_LIMIT_MS) onIdle();
    }, 5000);
    ACTIVITY_EVENTS.forEach((name) => window.addEventListener(name, onActivity, { passive: true }));
    return () => {
      clearInterval(timer);
      ACTIVITY_EVENTS.forEach((name) => window.removeEventListener(name, onActivity));
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}
