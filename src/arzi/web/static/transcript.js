// The website call's live transcript. Sarvam's browser SDK sends each line as {role, content}
// with no id and no "final" flag, and while the caller keeps talking it re-sends their whole
// turn so far, each time a little longer (and re-heard: "Hi, you know" can become "hi Snom").
// If Suno answers in between and the caller goes on, the next message still starts from the
// beginning of their turn. So: a caller's line is updated in place while they talk, and after
// Suno speaks only the words not already shown start a new line.

/** Words as said, without the speech engine's markers ("<um>", "<interruption>"). */
const words = (text) => String(text || "").replace(/<[^>]*>/g, " ").trim().split(/\s+/).filter(Boolean);
/** A word for comparing: lower case, letters and digits only (any script). */
const key = (word) => word.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

// A turn shorter than this is not treated as re-sent: a new "Yes." after an earlier "Yes." is new.
const MIN_REPEAT_WORDS = 3;
// How much of the earlier turn must reappear, in order, at the start of the new message.
const MIN_REPEAT_SHARE = 0.6;
// The new message may hear the earlier words a little differently, so look a few words past them.
const SLACK_WORDS = 4;

/**
 * How well `next` starts by repeating `said`: the share of `said`'s words found in order at the
 * start of `next`, and `cut`, the index in `next` where the repeat ends.
 */
export function repeatOf(said, next) {
  const a = said.map(key);
  const b = next.slice(0, said.length + SLACK_WORDS).map(key);
  const m = a.length;
  const n = b.length;
  // dp[i][j]: the longest run of a[0..i) found in order in b[0..j)
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      dp[i][j] = a[i - 1] && a[i - 1] === b[j - 1] ? dp[i - 1][j - 1] + 1 : Math.max(dp[i - 1][j], dp[i][j - 1]);
    }
  }
  const best = dp[m][n];
  if (!m || !best) return { share: 0, cut: 0 };
  // the earliest point in `next` where all of the repeat has been found
  let j = 1;
  while (dp[m][j] < best) j++;
  // the last word of `said` that matched; any words after it were heard differently: skip as many
  let i = m;
  while (i > 0 && dp[i - 1][j] === best) i--;
  const cut = Math.min(next.length, j + (m - i));
  return { share: best / m, cut };
}

export class TurnMerger {
  constructor() {
    this.said = []; // the caller's current turn as last sent, in full
    this.shown = []; // the part of it already on lines before Suno's latest line
    this.open = null; // the id of the caller's line still being updated, if any
    this.serial = 0;
    this.prefix = Date.now().toString(36); // ids unique across calls on the same page
  }

  /** One transcript message in; the line to show (a new one, or `id` to update), or null. */
  push(role, content) {
    if (role !== "user") {
      // Suno spoke: the caller's line so far is closed, all of it shown
      this.shown = this.said;
      this.open = null;
      return { role, text: String(content || ""), id: null };
    }
    const next = words(content);
    let rest = next;
    if (this.shown.length >= MIN_REPEAT_WORDS) {
      const { share, cut } = repeatOf(this.shown, next);
      if (share >= MIN_REPEAT_SHARE) rest = next.slice(cut);
      else this.shown = []; // a new turn, not the earlier one re-sent
    } else {
      this.shown = [];
    }
    this.said = next;
    if (!rest.length) return null; // only what is already on screen
    this.open = this.open || `${this.prefix}-u${++this.serial}`;
    return { role: "user", text: rest.join(" "), id: this.open };
  }
}
