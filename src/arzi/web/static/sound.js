// Voice and sound cues shared by every screen.
// speak(): the browser's own voice when it has one for the language; otherwise the server's
// voice (Gemini TTS via LiveKit at /api/tts, cached per phrase); otherwise silence (the screen still
// shows icons).
import { SPEECH_LANG } from "./i18n.js";

let serverTts = false;
let current = null; // { audio?: HTMLAudioElement }
let audioCtx = null;

export function enableServerTts(on) { serverTts = !!on; }

function browserVoice(tag) {
  if (!("speechSynthesis" in window)) return null;
  const voices = speechSynthesis.getVoices();
  return voices.find((v) => v.lang === tag) || voices.find((v) => v.lang.startsWith(tag.slice(0, 2))) || null;
}

// Voices load asynchronously in Chrome; wait briefly the first time.
function voicesReady() {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window) || speechSynthesis.getVoices().length) return resolve();
    speechSynthesis.onvoiceschanged = () => resolve();
    setTimeout(resolve, 800);
  });
}

export function stopSpeaking() {
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (current?.audio) { current.audio.pause(); current.audio.src = ""; }
  current = null;
}

/** Speak text in a language. Resolves when finished (or immediately if no voice exists). */
export async function speak(text, lang) {
  stopSpeaking();
  if (!text) return;
  await voicesReady();
  const tag = SPEECH_LANG[lang] || "en-IN";
  const voice = browserVoice(tag);
  if (voice) {
    return new Promise((resolve) => {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = tag; u.voice = voice; u.rate = 0.9;
      u.onend = u.onerror = () => resolve();
      speechSynthesis.speak(u);
      setTimeout(resolve, Math.min(60000, 2000 + text.length * 110));
    });
  }
  if (!serverTts) return;
  try {
    const res = await fetch("/api/tts", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text.slice(0, 2500), lang }),
    });
    if (!res.ok) return;
    const url = URL.createObjectURL(await res.blob());
    const audio = new Audio(url);
    current = { audio };
    await new Promise((resolve) => {
      audio.onended = audio.onerror = () => resolve();
      audio.play().catch(resolve);
    });
    URL.revokeObjectURL(url);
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
