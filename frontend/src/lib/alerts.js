// Lightweight alert system: browser notifications + generated beep sound.
// Uses Web Audio API (no external file needed).

let audioCtx = null;
function getAudioCtx() {
  if (audioCtx) return audioCtx;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  audioCtx = new Ctx();
  return audioCtx;
}

/** Plays a short "warning siren" beep (2 oscillating tones). */
export function playAlertBeep(severity = 1) {
  const ctx = getAudioCtx();
  if (!ctx) return;
  // Some browsers require resume after user gesture; we try.
  if (ctx.state === "suspended") ctx.resume().catch(() => {});

  const now = ctx.currentTime;
  const gain = ctx.createGain();
  gain.connect(ctx.destination);

  // severity 1 = single beep pair; severity 2 = three beeps (more urgent)
  const beeps = severity >= 2 ? 3 : 2;
  for (let i = 0; i < beeps; i++) {
    const osc = ctx.createOscillator();
    osc.type = "square";
    osc.frequency.value = severity >= 2 ? 880 : 660; // higher pitch for 3min
    const t0 = now + i * 0.22;
    const t1 = t0 + 0.14;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(0.18, t0 + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, t1);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t1 + 0.02);
  }
}

/** Asks user for browser notification permission (if not yet decided). */
export async function ensureNotificationPermission() {
  if (!("Notification" in window)) return "unsupported";
  if (Notification.permission === "granted") return "granted";
  if (Notification.permission === "denied") return "denied";
  try {
    const p = await Notification.requestPermission();
    return p;
  } catch {
    return "denied";
  }
}

/** Fires a native browser notification (if granted). */
export function showNotification(title, body, { tag, icon } = {}) {
  if (!("Notification" in window)) return;
  if (Notification.permission !== "granted") return;
  try {
    const n = new Notification(title, {
      body,
      icon: icon || "/donnas-logo.png",
      tag,
      requireInteraction: false,
      silent: true, // we play our own sound
    });
    setTimeout(() => { try { n.close(); } catch {} }, 8000);
  } catch (e) {
    console.warn("notification failed", e);
  }
}
