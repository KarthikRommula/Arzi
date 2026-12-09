// Prints the phrases the website says aloud that never change, as JSON: { "<lang>": ["text", ...] }.
// scripts/generate_ui_voice.py records them. Run with: node scripts/export_voice_phrases.mjs
// A phrase is one a person hears from the guide or the app's spoken error lines (not a letter,
// which differs for every caller and is still read aloud live).
import { GUIDE, spoken } from "../src/arzi/web/static/i18n.js";

// the app's spoken lines (talk.js speaks these when a call cannot start)
const SPOKEN_KEYS = ["notSetUpNote", "phoneInvalid"];

const out = {};
for (const lang of Object.keys(GUIDE)) {
  const lines = [...GUIDE[lang], ...SPOKEN_KEYS.map((key) => spoken(lang, key))];
  out[lang] = [...new Set(lines)];
}
console.log(JSON.stringify(out));
