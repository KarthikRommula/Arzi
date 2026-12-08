# Landing page design audit

Audit of the landing page (`src/arzi/web/static/index.html`, `landing.css`, `landing.js`) on
2026-12-09, against the [Arzi design system](../architecture/design-system.md) and WCAG 2.2 AA.
It also compares the landing page with the app (`app.html`, `history.html`, `styles.css`), since
both must follow one system.

How it was checked: every stylesheet rule read; contrast computed with the WCAG formula for each
text and colour pair the page uses (dimmed text blended over its real background); the page
rendered in Chrome at 1440, 1200, 390 and 320 px wide.

The hero illustration was being reworked during the audit (inline scene pieces in
`.hero-scatter`), so it is checked only for accessibility, not for final layout.

## Summary

The page has a clear story and a calm, consistent look: one display face, a short type scale,
one warm surface colour, generous spacing, soft shadows, and motion that stops under Reduce
Motion. The problems are concentrated in three places:

1. **Contrast on coloured backgrounds:** the focus ring, the inactive language tabs, the dimmed
   lines of the demo call and the closing card's small text all fall below WCAG AA.
2. **Two design systems in code:** the landing page and the app define the same colours,
   shadows and icon tiles twice, under different names, with drifting radii and font weights.
3. **Small markup defects:** broken HTML in the demo card and a promise ("Call Arzi") with no
   phone number anywhere on the page.

## Status

**2026-12-09, app moved onto the system** (`tokens.css`, rewritten `styles.css` and
`history.css`). In the app and history pages:

- **Fixed:** A1 (midnight focus ring), A7 (sizes in `rem`), S1 (canonical token names),
  S2 (no self-overrides), S3 (radii on the scale), S4 (weights 400/500, 600 only for big action
  labels), S5 (spacing on the scale).
- **Also fixed in the app** (found while moving it):
  - the green "Download" button's white label (4.31:1, now 5.41:1)
  - the mic label (4.16:1, now 5.23:1)
  - the green "letter created" tag (3.75:1, now 4.71:1)
  - the phone placeholder (2.36:1, now 5.33:1)
  - field edges (1.38:1, now 3.27:1)
  - the language picker, which is now one Tab stop with arrow keys and keeps focus on the chosen
    language
- **Open on the landing page** (left as is by request): A1–A7, C1–C4, S6, and its own token
  names.

## Findings

Severity: **High** = fails WCAG AA or is broken; **Medium** = inconsistent or hard to maintain;
**Low** = polish.

### Accessibility

| # | Sev | Where | Problem (measured) | Fix (verified value) |
|---|---|---|---|---|
| A1 | High | `:focus-visible` (both CSS files) | Cornflower `#6bb1ff` ring is **2.17:1** on magnolia and **1.95:1** on the hero blue; a focus ring needs 3:1 (WCAG 1.4.11, 2.4.13). | Light surfaces: 2px **midnight** ring (16.9:1) plus a soft cornflower halo. On the blue bands: 2px **magnolia** ring (4.23:1 on `#3f78cf`). |
| A2 | High | `.call-lines li:not(.sel)` | Lines of other languages are dimmed with `opacity: .5`: **3.3:1**, below 4.5:1 for 14px text. | `opacity: .65` (**5.32:1**) still reads as "not this language". |
| A3 | High | `.tab` (inactive language circles) | Magnolia glyph on a 14% white fill over the hero gradient: **2.63:1** (needs 3:1 for a large glyph and for the control's boundary). A whiter fill makes it worse. | Tint the circle **darker**: `rgba(7, 26, 49, .22)` fill gives **4.5:1**. |
| A4 | High | `.closing-tagline`, `.closing-scripts` | Text over the closing gradient's light middle: tagline **3.03:1**, language line **2.53:1** (both are small text, need 4.5:1). | Deepen the closing gradient where the text sits (middle stop `#4561c9` instead of `#6f86e0`): white **5.52:1**, `#eef1ff` **4.9:1**. Keep the languages a step quieter by size and weight, not by a paler colour. |
| A5 | Medium | `.seal` (green "Confirmed") | `#078c50` on white: **4.31:1** at 15px. | Text in the deeper green `#067a46` (**5.41:1**), the app's existing hover green. |
| A6 | Medium | `.tab-step` arrows over the lower hero | Magnolia over the hero's `#7f8fe6` band: **2.91:1**. | Move the tabs row over the darker part of the band, or use the A3 tinted fill behind the arrows too. |
| A7 | Medium | All font sizes | Every size is in `px`, so a user's browser font-size setting is ignored (WCAG 1.4.4 resize is only met through page zoom). | Express the type scale in `rem` (16px = 1rem). The system's tokens are given in both. |
| A8 | Low | Language tabs | Keyboard and screen-reader support is good (`role="tablist"`, roving `tabindex`, hidden names, `lang` on every script). Keep it as the pattern for any language picker. | None. |

Passing pairs, for the record: body text 16.9:1, steel secondary text 5.15:1 (4.85–5.33:1 on the
tinted cards), header link 9.29:1, cobalt links 6.53:1, primary button 16.9:1, hero headline
4.23–6.31:1 (large text), lilac seal 6.15:1, tile icons 3.64–4.59:1 (3:1 needed).

### Content and markup

| # | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| C1 | High | Demo card, `index.html` (the "See How Arzi Works" chip) | `<span class="chip"></span>See How Arzi Works</span>`: the chip closes empty and a stray `</span>` follows, so the label sits outside its component and the HTML is invalid. | `<span class="chip">See How Arzi Works</span>` (or add the chip's icon tile back inside it). |
| C2 | High | Step 1, "Speak" | The copy says "Call Arzi", but the phone number appears nowhere on the page since the hero buttons were removed. | Show the number once, quietly: in step 1's checklist ("Call +91 80 6427 4500") or in the closing card under the languages. |
| C3 | Low | Page end | No footer: no contact, no privacy note, nothing that says who runs Arzi. This was a deliberate choice; it costs some trust for a service that handles complaints. | A one-line foot under the closing card ("Arzi, a public-interest project · Privacy") when the content exists. |
| C4 | Low | Fonts | Five Google Font families load on the landing page; Montserrat 800 is used only for the four letters "Arzi". | Load Montserrat with `&text=Arzi` in its own request, so only those glyphs download. |

### Consistency (landing page vs app)

| # | Sev | Problem | Fix |
|---|---|---|---|
| S1 | Medium | **Two token vocabularies for the same values.** Landing: `--color-midnight`, `--color-steel`, `--text-ui-*`. App: `--ink`, `--muted`, `--t-*`. The shadows and the icon tiles are copied into both files. | One shared `tokens.css` with the names in the design system, loaded by every page. |
| S2 | Medium | **`styles.css` overrides itself.** It has two `:root` blocks and a second "landing system" layer that redefines `.brand`, `.card`, `.row`, `.tab`, `:focus-visible` and others further down. The first definition of each is dead. | Fold each override into its original rule; delete the dead half. |
| S3 | Medium | **Radii drift:** 4, 7, 8, 9, 10, 12, 14, 16, 20, 24, 28, 32, 48 px are all in use. | The design system's seven radii (4, 8, 10, 16, 20, 32, 48 + full). |
| S4 | Medium | **Font weights drift:** the landing page uses 400/500 only; the app uses 500, 600 and 700 for the same kinds of labels. | 400 and 500 everywhere; 600 only for the app's large "what to do now" labels; 800 only in the wordmark. |
| S5 | Low | **Spacing off the grid** on the landing page: 6, 14, 18, 28, 60 px paddings and gaps beside the 8px grid the app already uses. | The design system's spacing scale (4px base, 8px rhythm). |
| S6 | Low | **Class names collide:** `.tabs` / `.tab` mean language circles on the landing page and letter tabs in the app. A shared stylesheet would break one of them. | Rename when tokens are shared: `.lang-tabs` (landing), `.seg` (app's segmented control). |

## What works (keep it)

- **One idea per section,** in order: the promise (hero), the proof (the demo call in five
  languages), the process (four steps), the identity (closing card).
- **A short type scale** with tight tracking on large sizes; Geist with Noto for every Indian
  script, so mixed-language lines keep one rhythm.
- **One warm surface colour** (magnolia) and one ink (midnight); colour is reserved for meaning
  (green = go, cobalt = Arzi talking) and for the art.
- **Real product inside the page:** the call, the read-back, the letter and the office are real
  Arzi content, built in code, not screenshots or placeholders.
- **Motion with purpose and an opt-out:** sticky steps, a fade per panel, gentle drifts, all
  stopped by `prefers-reduced-motion`.
- **The brand is typographic:** "Arzi" in heavy Montserrat, quiet in the header, loud only in the
  closing card.

## Order of work

1. C1, C2 (broken markup, missing number).
2. A1–A4 (the four WCAG failures).
3. S1–S2 (one token file, no self-overrides), which makes S3–S6 mechanical.
4. A5–A7, C3–C4.
