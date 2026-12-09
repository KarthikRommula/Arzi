// Voice and sound cues shared by every screen.
// speak(): Sarvam's Bulbul voice, so the website sounds the same on every phone and matches Arzi
// on the call. A phrase that never changes (a guide step, a language name, a spoken error line) is
// played from a recording in /voice/ui (made once by scripts/generate_ui_voice.py): one small
// file, no wait, no Sarvam charge, and never a live call: with no recording it stays silent (the
// screen still shows the words and icons) and says so in the console. Only text that is different
// every time, a letter, asks for { live: true } and is spoken through the server (/api/tts,
// cached per phrase).
let serverTts = false;
let current = null; // { audio?: HTMLAudioElement }
let audioCtx = null;

export function enableServerTts(on) { serverTts = !!on; }

// ---------- recorded phrases ----------
let recordedKeys = null; // Promise of the keys that have a recording
const loadRecordedKeys = () => (recordedKeys ||= fetch("/voice/ui/index.json")
  .then((res) => (res.ok ? res.json() : []))
  .catch(() => [])
  .then((keys) => new Set(keys)));
loadRecordedKeys(); // fetched at once, so a tap on the guide has nothing to wait for
/** The recording's name: the first 16 hex digits of SHA-256 of "<lang>|<text>" (the same as
 *  phrase_key in scripts/generate_ui_voice.py). */
async function phraseKey(text, lang) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${lang}|${text}`));
  return [...new Uint8Array(digest).slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
async function recordingFor(text, lang) {
  try {
    const key = await phraseKey(text, lang);
    return (await loadRecordedKeys()).has(key) ? `/voice/ui/${key}.mp3` : null;
  } catch { return null; } // no crypto.subtle (not a secure page): speak live instead
}

export function stopSpeaking() {
  if (current?.audio) { current.audio.pause(); current.audio.src = ""; }
  current = null;
}

/** Speak text in a language. Resolves when finished (or at once if there is no voice).
 * onStart() is called the moment the voice begins: until then the speech is still downloading,
 * which callers show as a loading state. { live: true } lets text with no recording be spoken
 * through the server; without it a phrase with no recording stays silent. */
let latest = 0; // the newest speak() call: an older one that is still loading must not start late
export async function speak(text, lang, { onStart, live = false } = {}) {
  stopSpeaking();
  if (!text) return;
  const mine = ++latest;
  let url = await recordingFor(text, lang);
  let made = false; // true when the audio was made live (its object URL is ours to release)
  try {
    if (!url) {
      if (!live) { console.warn("no recording for this phrase; run scripts/generate_ui_voice.py:", text.slice(0, 40)); return; }
      if (!serverTts) return;
      const res = await fetch("/api/tts", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text.slice(0, 2500), lang }),
      });
      if (!res.ok) return;
      url = URL.createObjectURL(await res.blob());
      made = true;
    }
    if (mine !== latest) { if (made) URL.revokeObjectURL(url); return; }
    const audio = new Audio(url);
    current = { audio };
    audio.addEventListener("playing", () => onStart?.(), { once: true });
    await new Promise((resolve) => {
      audio.onended = audio.onerror = () => resolve();
      audio.play().catch((err) => { console.warn("speech could not start:", err.name); resolve(); });
    });
    if (made) URL.revokeObjectURL(url);
  } catch { /* offline: stay silent, the screen still guides */ }
}

/** Short tones: a cue anyone can learn without reading. */
export function tone(kind) {
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    const notes = {
      listen: [[660, 0.09], [880, 0.12]],   // rising: "your turn"
      yes: [[523, 0.1], [784, 0.16]],       // happy up
      no: [[392, 0.12], [262, 0.18]],       // gentle down
      tap: [[600, 0.05]],
      done: [[523, 0.1], [659, 0.1], [784, 0.2]],
    }[kind] || [[600, 0.05]];
    let t = audioCtx.currentTime;
    for (const [freq, dur] of notes) {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "sine"; osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.0001, t);
      gain.gain.exponentialRampToValueAtTime(0.25, t + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      osc.connect(gain).connect(audioCtx.destination);
      osc.start(t); osc.stop(t + dur + 0.02);
      t += dur;
    }
  } catch { /* no audio context: ignore */ }
}
