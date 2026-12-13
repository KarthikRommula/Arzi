# Arzi design system

One system for every Arzi screen: the landing page (`index.html`) and the app (`app.html`,
whose History tab is the call history). The landing page is the reference; where the app differs today,
the [migration](#moving-the-app-onto-the-system) section says how it moves over.

The rules exist for one reason: **Arzi is used by people who may read little, speak several
languages and use cheap phones.** Clarity beats decoration every time. The
[landing page audit](../reference/landing-design-audit.md) lists where the code breaks these
rules today.

## 1. Principles

1. **Say it once.** One idea per section, one primary action per screen, one accent per surface.
2. **Meaning before decoration.** Colour, icons and motion each carry meaning: green = go / yes /
   your turn, red = stop / no, cobalt = Arzi is talking, amber = Arzi is thinking. Never use
   them only for decoration, and never use colour alone (always add an icon or a word).
3. **Every language is first-class.** Telugu, Hindi, Tamil, Kannada and English share one rhythm:
   same sizes, same line heights, each script in its own Noto face, each run marked with `lang`.
4. **Calm surfaces, real content.** Warm off-white surfaces, one dark ink, soft shadows. Show
   real Arzi content (the call, the read-back, the letter, the office), never placeholders.
5. **Accessible by default.** WCAG 2.2 AA is the floor, not a goal (section 9).

## 2. Brand

- **The logo is the wordmark "Arzi"** in Montserrat 800, letter-spacing −0.035em. No symbol or
  mark anywhere: not in the header, not as an icon.
- **Header:** 22px, midnight, the quietest item in the hierarchy (logo < navigation < page
  headline < description).
- **Closing card:** the only place the wordmark is loud (64–120px, white), followed by the
  tagline **"Made for india"**: "Made for" in Geist 500, "india" as the traced vector wordmark
  filled saffron → white → green like the flag.
- **No favicon.** Pages declare `<link rel="icon" href="data:,">`. Home-screen icons
  (`apple-touch-icon.png`, `icon-192.png`, `icon-512.png`) are the wordmark in white on midnight.
- Montserrat is loaded only for the wordmark; never use it for anything else. The one other use is
  a company's own name in its portal (`/company`), lettered the same way, with no mark beside it.

## 3. Colour

Every token below is defined in [`src/arzi/web/static/tokens.css`](../../src/arzi/web/static/tokens.css),
which the app and history pages load first. The landing page keeps the same values under its
older names in `landing.css` (last column).

### Surfaces and ink

| Token | Value | Use | Today (landing / app) |
|---|---|---|---|
| `--color-bg` | `#fcfbf8` magnolia | Page background, header | `--color-magnolia` / `--bg` |
| `--color-bg-soft` | `#f5f3ee` linen | Tracks, hovers, quiet fills | `--color-linen` / `--bg-soft` |
| `--color-surface` | `#ffffff` | Cards, rows, the letter | `--color-white` / `--white` |
| `--color-ink` | `#071a31` midnight | Text, primary button | `--color-midnight` / `--ink` |
| `--color-ink-2` | `#3d464e` | Secondary labels, body on cards | `--color-ramp-neutral-700` / `--ink-2` |
| `--color-muted` | `#5f6d77` steel | Supporting text (5.15:1 on bg) | `--color-steel` / `--muted` |
| `--color-line` | `#d8dce0` silver | Hairline borders | `--color-silver` / `--line` |
| `--color-line-soft` | `#e4e6e9` ash | Dividers inside cards | `--color-ash` |
| `--color-line-strong` | `#878f99` | Form field edges (3.27:1 on white, 3.16:1 on magnolia: a field's edge needs 3:1) | none |
| `--color-navy` | `#0e396a` | Primary button hover | `--color-navy` / `--navy` |
| `--color-scrim` | midnight at 40% | Behind sheets | none |
| `--color-ink-tint` | midnight at 8% | The current tab's pill on the phone tab bar (ink on it 14.4:1) | `--color-midnight-a10` is the landing page's nearest |

### Meaning (the app's language of colour)

| Token | Value | Soft | Means |
|---|---|---|---|
| `--color-go` | `#078c50` | `#e3f3ea` | Go, yes, your turn, done. Use it for icons and for fills without words. **Green text, and green fills that carry text, use `--color-go-strong: #067a46`** (5.41:1 with white, 5.23:1 on magnolia, 4.71:1 on go-soft); hover on green fills `--color-go-deep: #056a3d`. |
| `--color-stop` | `#c62828` | `#fdecea` | Stop, no, end call, error |
| `--color-talk` | `#1e5ea7` cobalt | `#edf5ff` rain | Arzi is talking; links |
| `--color-think` | `#a15c00` | `#fff4e0` | Arzi is thinking |

### Brand gradients and art

| Token | Value | Use |
|---|---|---|
| `--grad-hero` | cobalt `#1e5ea7` → `#3a70c4` 30% (deepened from `#3f78cf` so the line under the headline reaches 4.5:1) → `#7f8fe6` 58% → lavender `#b9a8f0` 78% → `#eac3e6`, with a peach `#fcc9a8` glow bottom-right and a pink `#f3b6d6` glow bottom-left | The hero band only |
| `--grad-closing` | cobalt → `#4561c9` → lavender (160°), peach glow bottom-right | The closing card only |
| Flag (art only) | saffron `#ff8f1f` → white → green `#22b04a` | The "india" wordmark; never for UI states |
| Tiles | blue `#d5e8fe`/`#1e5ea7`, green `#dcf1e2`/`#078c50`, lilac `#ebe3fd`/`#6a4bc4`, orange `#ffe5cf`/`#c25a12`, teal `#d4f1ee`/`#0f766e` | Icon tiles (section 7) |

Text on a gradient must reach 4.5:1 (3:1 at 24px+ or 19px+ bold) **against the lightest part of
the gradient behind it**. If it doesn't, deepen the gradient there; don't fade the text.

## 4. Typography

**Fonts.** Geist for everything; Noto Sans Telugu / Devanagari / Tamil / Kannada in the same
stack so each script falls back to a matching face; Montserrat 800 for the wordmark only.

```css
--font-sans: "Geist", "Noto Sans", "Noto Sans Telugu", "Noto Sans Devanagari", "Noto Sans Tamil",
  "Noto Sans Kannada", system-ui, -apple-system, "Segoe UI", sans-serif;
--font-wordmark: Montserrat, var(--font-sans);
```

**Scale.** Write sizes in `rem` so the reader's font-size setting is respected.

| Token | Size | Line height | Tracking | Use |
|---|---|---|---|---|
| `--text-display` | 4.5rem (72px) | 1.1 | −2px | Hero headline, "Voice-First AI / Grievance Ecosystem" (52px under 960px; on phones `min(40px, 10vw - 6px)`, 26px at 320px, so each half stays on one line) |
| `--text-h2` | 3rem (48px) | 1.1 | −1px | Section headings (34px on phones) |
| `--text-title` | 1.75rem (28px) | 1.2 | −0.5px | Step titles, app screen titles |
| `--text-headline` | 1.25rem (20px) | 1.4 | 0 | App captions, big labels, section titles in the app |
| `--text-body-lg` | 1.125rem (18px) | 1.5 | 0 | Lead paragraphs; **the app's body size** |
| `--text-body` | 1rem (16px) | 1.4–1.55 | 0 | Landing body, buttons |
| `--text-sm` | 0.875rem (14px) | 1.4 | 0 | Secondary lines, chips, rows' sub-lines |
| `--text-caption` | 0.75rem (12px) | 1.3 | 0 | Labels above lines ("Arzi · Telugu"), tags |

**The app reads one size up.** Arzi's app is for people who may read little, so it uses the
same scale one step larger: body `--text-body-lg` (18px), secondary lines and buttons
`--text-body` (16px), small labels and tags `--text-sm` (14px). `--text-caption` (12px) appears
only under icons (the tab bar, the language names under each script's letter). The script letters
in the language picker and the header wordmark are 1.375rem (22px).

**Weights.** 400 for reading text, 500 for headings, labels, buttons and anything you act on.
600 only for the app's large "what to do now" labels (the mic label, the turn line, the two big
letter actions) and the letter's subject line. 800 only in the wordmark. Never 700 in the UI;
the printable PDF letter follows letter conventions and is exempt.

**Rules.** Headings use `text-wrap: balance`, paragraphs `text-wrap: pretty`. Measure 36–60
characters for body text. Numbers that change (timers, counts) use `tabular-nums`.

## 5. Space, size and layout

**Spacing scale** (4px base, 8px rhythm):

| Token | px | | Token | px |
|---|---|---|---|---|
| `--space-1` | 4 | | `--space-6` | 32 |
| `--space-2` | 8 | | `--space-7` | 48 |
| `--space-3` | 12 | | `--space-8` | 64 |
| `--space-4` | 16 | | `--space-9` | 96 |
| `--space-5` | 24 | | `--space-section` | 112 (gap between landing sections) |

**Layout.** Landing content column 1088px (`--container`), header 1280px, page gutter 24px
(16px under 560px). App column 560px (`--page`), gutter 16px (12px under 360px). Header height
68px on desktop, 56px in the app on phones.

**Touch targets.** 44 × 44px minimum for anything tappable in the app, and on the
landing page on phones (under 560px); 40px is the floor on the landing page on larger screens
(arrows, compact header buttons). The app's main actions are larger on purpose: the
mic 120–160px, call buttons 72px, letter actions 104px tall.

**Breakpoints.** 960px (two columns become one), 560px (phone), 360px (small phone). The app
also switches at 900px (bottom tab bar on phones, a segmented control in the header on desktop).

## 6. Shape, elevation and motion

**Radii.**

| Token | px | Use |
|---|---|---|
| `--radius-xs` | 4 | Focus outline corners, tiny chips |
| `--radius-sm` | 8 | Nav links, small badges |
| `--radius-control` | 10 | Buttons, fields, segmented controls |
| `--radius-md` | 16 | Inner cards, stats, call lines, language track |
| `--radius-lg` | 20 | Cards, rows, light buttons, the app's facts |
| `--radius-xl` | 32 | Art panels, the guide sheet's top corners |
| `--radius-card` | 48 | Landing bands and big cards (hero, steps, closing) |
| `--radius-full` | 999px | Pills, round buttons, language circles |

**Elevation.** Shadows only on things that float or lift.

| Token | Value | Use |
|---|---|---|
| `--shadow-header` | `0 4px 5px rgba(95,109,119,.04), 0 6px 10px rgba(95,109,119,.05)` | Sticky header once scrolled |
| `--shadow-raised` | `--shadow-header` + `0 1px 2px rgba(7,26,49,.08)` | The chosen segment in a segmented control |
| `--shadow-card` | `0 20px 48px -12px rgba(11,53,88,.16)` | Cards, samples, the letter |
| `--shadow-lift` | `0 4px 5px #5f6d770a, 0 8px 15px #5f6d7708, 0 30px 50px #5f6d7714` | Added on hover to cards and rows |
| `--shadow-float` | `0 10px 24px -8px rgba(11,53,88,.25)` | Toasts and seals floating on art; the app's round call buttons |

**Motion.** One easing, four durations.

| Token | Value | Use |
|---|---|---|
| `--ease` | `cubic-bezier(.4, 0, .2, 1)` | Everything |
| `--dur-fast` | 150ms | Colour, background, border |
| `--dur-base` | 200ms | Shadow, transform, arrow nudge |
| `--dur-enter` | 300ms | Panels and screens fading in |
| `--dur-slow` | 500ms | Sticky step cards widening |

Hover: buttons change fill, cards and rows lift (add `--shadow-lift`), arrows and chevrons slide
4px. Press: buttons move down 1px; round buttons scale to .95. Ambient motion (drift, equaliser,
breathing mic, pulse) loops at 1s or slower. **Everything stops under
`prefers-reduced-motion: reduce`**; sticky stacking turns into a plain list.

## 7. Components

| Component | Spec |
|---|---|
| **Primary button** | Midnight fill, magnolia text, 16px/500, padding 12×20, radius 10; hover navy. One per screen. |
| **Outline button** | Midnight 1px border, fills midnight on hover. |
| **Light button** | Magnolia fill on coloured bands, radius 20, hover sky `#c1defe`. |
| **Link with arrow** | Text + arrow icon, 1px underline; hover steel, arrow slides 4px. |
| **Round button (app)** | 72px circle (48px small); go = green, stop/end = red, light = linen. Icon 32px, stroke 2.4. |
| **Field (app)** | 56px tall, white, 1px `--color-line-strong` border (3:1), radius 10, steel placeholder (5.3:1); hover steel border; focus: midnight border with a soft cornflower halo; invalid = red border + red message under it with an icon. |
| **Card** | White, radius 20 (app) or 48 (landing band), `--shadow-card`; content padding 16–24 (app) or 48×40 (landing). |
| **Row (app lists)** | 64px min, white, 1px border, radius 20, tile left, chevron right; hover: border goes, `--shadow-lift` comes, chevron slides 4px. |
| **Icon tile** | Two-tone icon on a soft square: 32px (radius 10), `sm` 24px (radius 7), `lg` 48px (radius 14); in list rows 40px (radius 12). The icon outline uses the deep tile colour; its body fills with `--duo`. Pick the tile colour by meaning (green = done/safe, blue = Arzi/talk, lilac = letter, orange = office/call, teal = language/history). |
| **Icons** | 24px grid, 1.8 stroke (2.4 on big app buttons), round caps and joins, `currentColor`. Duotone set (`d-*` symbols) for tiles; line set (`i-*`) elsewhere. |
| **Agent tabs (landing)** | The hero's three tabs, one per agent: circles showing the agent's icon (Suno the mic, Dharma the scales, Sandesh the phone); the chosen one becomes a white capsule with the agent's name, and Ramesh's demo call shows that agent's part. `role="tablist"`, roving tabindex, arrow keys, Home and End. |
| **Language picker** | App: a five-segment track, glyph above name, chosen segment raised on white. Both: `role="tablist"`/`radiogroup`, roving tabindex, arrow keys, `lang` on every name. |
| **App sections (tabs)** | Home, My complaints, History. Desktop (≥900px): centred in the header between the wordmark and "How to use", as the language picker's segmented control: linen track, each section an icon (20px) + label (14px/500, `--color-ink-2`), 44px tall; hover white at 70% with ink text; the current one raised on white with `--shadow-raised`. Phones: the bottom tab bar, icon over label; the current one's icon sits in a `--color-ink-tint` pill and its label turns ink (two cues, not colour alone). Hidden during a call. Each section has its own address: Home `/app`, My complaints `/app/letters`, History `/app/history`; switching sections changes the address without reloading the page, and the browser's back and forward buttons move between them. The wordmark links to the landing page (`/`). |
| **Said list (landing)** | "What Arzi helps with": one white card (radius 48, `--shadow-card`), two columns read as a table, "What employees say" and "What Arzi files". Left: the employee's words in a rain bubble (16px, radius 16 with a 4px tail corner), their script marked with `lang`, the language and English meaning under it in 12px steel; right: the kind's 32px orange tile, its name 16px/500 and one 14px steel line. Hairline rows. Under 760px each row stacks and the header and arrows go. |
| **Details chips (call screen)** | Each detail heard on a call carries a chip saying where it stands, with a word, never colour alone: **Heard** (Arzi-talk blue, waiting for the read-back's yes), **Confirmed** (go-soft green, the caller's yes), **Skipped** (linen, muted), **From your company** (linen with `--color-ink-2`, 8.7:1: the helpline's company or the employee list, known but not the caller's yes, so never green). Money details (amount and the monthly salaries) show as ₹ with Indian grouping. |
| **Full screen (landing)** | Two places, one script (`fullScreen()` in `landing.js`), only where the browser offers full screen. A round 40px button at the top right (44px on phones), expand/collapse icon, label "Full screen" / "Exit full screen"; hidden until the pointer is on its card or it has keyboard focus, always shown on touch screens. **The demo** (`#demo`: the agent tabs and the card): the hero gradient fills the screen and the card floats on it, up to 1440px wide, filling the height, the call showing as many lines as fit, no scrollbar. Button: smoke fill, midnight icon. **The closing card** (`#closing`, a screensaver before a demo): the card floats in a magnolia margin (`clamp(24px, 5vh, 64px)`), rounded and lifted, the words larger and centred above the skyline; button: a magnolia pill with a midnight icon; after 3 still seconds it and the cursor fade out, and the pointer brings them back. On phones the closing card has 64px at the top so the button never covers "Arzi". Esc or the button closes either. |
| **Portal board (landing)** | "One helpline for every company": a linen panel copying the company portal's board, the company's name in the wordmark's lettering, Board/List, the helpline as a green pill (`#056a3d` on `#e3f3ea`, 5.8:1); four columns with the portal's status dots (Review amber `#d98a00`, In progress lilac, Done green, Not valid grey; each beside its word) and white tickets. Two columns under 960px, one under 560px. Then three numbered points with a 2px midnight rule above each. |
| **Kind card (landing, retired)** | "What Arzi helps with": one card per kind of complaint, white, 1px ash edge, radius 20, padding 20; a 48px orange tile with the kind's icon (office/complaint meaning, 3.6:1), the name 18px/500 midnight (17.5:1), one line 14px steel (5.3:1). Four columns on desktop, two under 960px, one under 420px. The last card is dashed and transparent, "More coming soon" with a teal plus; a new kind replaces it. |
| **Content card (app)** | The letter, My complaints and History cards are fixed panels: each ends 24px above the window's bottom edge (above the tab bar on phones; never shorter than 320px) and its body scrolls inside, so the page itself does not grow long. A top bar holds back (left) and a full-screen button (right, 44px, `--color-ink-2`, linen on hover, expand/collapse icon, `aria-pressed`, label in the caller's language). Full screen: the card covers the window 12px in from each edge over the 40% midnight scrim, content held to 880px; Esc or the button closes it and focus returns to the button. It stays full screen while moving within one screen (History's levels) and closes on leaving it. `cards.js`. |
| **Letter actions (app)** | Two 104px buttons in their meaning colours, light shades: **Listen** (talking blue) rain `--color-talk-soft` fill, 1px sky edge, cobalt label and icon (5.9:1), sky hover with a navy label (8.4:1); **Download** (go green) `--color-go-soft` fill, 1px `--tile-green` edge, `--color-go-deep` label and icon (5.8:1), `--tile-green` hover. Icons stand alone (no tile). While the letter is read aloud, Listen's edge breathes inside the button (1px to 3px cobalt), so the glow is even and never clipped. The letter itself is read-only: plain numbered paragraphs, no editing on screen. |
| **Back (app)** | The first thing in the screen's card, top left: a chevron and the name of where it goes ("‹ History", "‹ My complaints"), 16px/500 ink, 44px tall, linen on hover. Only on screens with a level above (a letter, History's caller and call pages). The wordmark stays in the header. |
| **Chip / tag** | Pill, 12–14px/500, soft background in the meaning colour. A fact that is not a state, such as a call's channel (Web, Telephony, Test), is neutral: linen (`--color-bg-soft`) with `--color-ink-2` text (8.7:1); the word says it. |
| **Admin shell** | Quiet chrome: a 248px linen sidebar ("Admin" in the wordmark's lettering, which reloads the portal, the sections as 40px rows with an 18px Lucide icon in ink and a 14px medium label, the current one a white step with a hairline). Each page: a 28px title, on Costs the source picker (the app's segmented control: All, Sarvam, AWS) and a refresh icon button; there is no period filter, every figure is the total so far. Icons are Lucide, 1.5 stroke, in ink only, never coloured. Each tab leads with one thing that stands out (Overview: the total spend on a `--color-ink` card with white text, split Sarvam · AWS · Other; Costs: the whole bill as an itemised paper receipt with a torn foot, grouped Sarvam, AWS, Other, with the unit costs, the projection and spend per day in the column beside it so no filter leaves it empty; Clients: the companies that use Arzi, a row each with the helpline and a link to the portal; System: the stack as a table), then plain figures in one panel split by hairlines (label, figure at `--text-title`, small print under it). Secondary data is ranked lists with 4px ink bars, not extra charts. Every figure appears once across the portal. Below 900px the sidebar becomes a bar on top that scrolls away; at 400px and below its icons drop so the four sections fit one row. |
| **Charts (Admin portal)** | ApexCharts, styled with the tokens (Geist, text inks, a midnight tooltip). Channel identities use their own hues, never the meaning colours: `--chart-web` teal, `--chart-phone` lilac, `--chart-test` orange (validated as a set with the dataviz six checks: colour-blind ΔE ≥ 13.5, normal-vision ΔE ≥ 23.7, each ≥ 3:1 on white; white text on orange 4.9:1); single-series bars `--chart-bar` navy; in spend per day Sarvam is navy, AWS `--color-line-strong` grey and Other (domain, SMS) `--chart-other` clay `#9a5b3c` (5.36:1 on white); gridlines `--chart-grid`. A total sits on a bar's cap only when every bar has room for it (32px for counts, 56px for rupees). Over time, a split is stacked columns (not stacked areas, whose washes mix into grey), 4px rounded tops, a 2px surface gap, the total on the cap; one whole split into parts is a donut with a 2px surface gap and the total in the middle, its legend naming each part with value and share; ranked figures are horizontal bars with a 4px rounded end and the number at the tip. Bars are fully opaque; values and labels never wear the series colour; calls per day has a table view; animation is off under reduced motion. One hero figure per view at `--text-h2`. |
| **Loader** | One for the whole site (`loader.css`, `loader.js`): a ring with one turning arc (2px; 3px at 28px in a loading block), drawn in `currentColor` over a 22% track of the same colour, so it needs no colour of its own. It turns once a second, and stands still (but shows) under reduced motion. **A press** reacts at once: the button gets `aria-busy` and ignores a second press; past half a second its icon gives way to the ring at the icon's size (a words-only button shows the ring before its words). **A wait for content** shows the ring, almost at once (`--dur-fast`), where the content will be (`.loading-block`, `role="status"`, its label heard; the app's icon-first screens keep the label for screen readers only). **A failed wait** says what happened and offers Try again (`.load-error`); above figures already on screen it is one compact row and the old figures stay. Never a blocking overlay. |
| **Filter (segmented links)** | History's channel filter: the app's segmented control (linen track, `--space-1` padding, chosen option raised on white with `--shadow-raised`), each option a link (`?channel=…`, `aria-current`), label 14px/500 `--color-ink-2` plus its count in `--color-muted` (4.8:1 on linen), 44px tall. Two by two below 380px. |
| **Seal / toast** | White pill floating on art with `--shadow-float`; text in the deep meaning colour (green seal text `#067a46`). |
| **Sheet (app)** | Rises from the bottom, radius 32 on top, backdrop midnight at 40%. |

**Guided tour** (`tour.js`, `tour.css`, driver.js): never starts unasked; a first visit gets
"Show me" / "No thanks". A white card, radius 20, `--shadow-card`, a midnight Next button, 44px
buttons, a 60% midnight scrim. No movement under reduced motion. English only.

## 8. Illustration and art

- **Style:** flat white silhouettes in two or three layers of mist (opacity about .12, .3 and
  .5), on Arzi's gradients. No outlines except thin detail strokes in the same white; round caps
  and joins; no faces in detail; no text inside art.
- **Subjects:** the people Arzi serves (villagers, labourers, farmers, workers, migrant
  families), the wrongs they bring (a boss shouting, harassment at a desk, unpaid factory work),
  people standing together, and the places their petitions go (offices, post boxes), plus Indian
  landmarks in the closing card. Draw every figure for Arzi; reference images guide the subject
  and mood only, never the drawing itself.
- **Line drawings:** the hero's pieces are white ink line (2.2 outlines, 1.1-1.8 details, round
  caps and joins) with a faint fill for form and white hatching (`pt-shade`) for shade. Every
  subject is Arzi's own: the village, the woman speaking, the petition, the office. People come
  from [Open Peeps](https://openpeeps.com) by Pablo Stanley (CC0) (`img/peeps/`). The story's
  main person keeps the illustrator's look: navy ink (`--navy`) on magnolia paper, so a figure
  with solid hair or clothes never turns into a white blob. Objects come from public-domain (CC0) line art such as
  OpenClipart/FreeSVG, turned white (`img/art/`). Use only free, properly drawn pieces that belong
  to Arzi's story; leave a subject out rather than fake it.
- **Build:** inline SVG or SVG files (crisp at any size, a few KB, recolour with CSS). Raster
  images only as WebP, never upscaled past their pixels.
- **Accessibility:** decorative art sits in a container with `aria-hidden="true"` (or
  `alt=""` on `<img>`), and never carries information that isn't also in text.
- **Panel art:** each landing step has a soft gradient and a faint motif (kolam dots, sound
  bars, ruled lines, a diamond lattice) at 10–22% opacity behind real content.

## 9. Accessibility rules (WCAG 2.2 AA)

- **Contrast:** 4.5:1 for text under 24px (19px bold), 3:1 for large text, icons and control
  boundaries. Measure against the real background, including dimming by `opacity`.
- **Focus:** every interactive element shows `:focus-visible`. On light surfaces: 2px
  `--color-ink` outline, offset 2px, with a soft cornflower halo
  (`box-shadow: 0 0 0 5px rgba(107,177,255,.45)`). On coloured bands: 2px magnolia outline.
  Never cornflower alone (2.17:1).
- **Never colour alone:** states carry an icon or a word (✓ confirmed, ⚠ error text).
- **Names and languages:** every button has an accessible name; decorative SVGs are hidden;
  `lang` is set on the page and on every non-English run.
- **Motion and transparency:** honour `prefers-reduced-motion`, `prefers-reduced-transparency`
  (glass becomes solid) and `prefers-contrast: more` (muted and line colours darken).
- **Resize:** sizes in `rem`; layouts reflow at 200% zoom and 320px width without sideways
  scrolling.
- **Live updates:** call captions and status changes go through an `aria-live` region.

## 10. Voice and content

- Short, plain sentences a person can follow when the screen is read aloud. Say what happens,
  not what the technology is ("Arzi writes the petition", not how the software works).
- One idea per sentence; verbs first on buttons ("Try Arzi", "Print or save as PDF").
- Use the caller's world: wages, village, office, petition. Never jargon or acronyms without the
  full name ("Mandal Parishad Development Officer").
- Show real examples (Ramesh Kumar, a mason at Sitara Constructions, two months of salary), never lorem ipsum.
- Say "employee", never "worker".
- Headlines in sentence case; no exclamation marks.

## Company portal (`/company`)

The portal is a work tool for support staff, so it is quieter than the landing page and the app:
a board and a list like an issue tracker, and a full page for each complaint. It has its own
stylesheet (`company.css`).

- **Header:** the company's name at the left, Board and List in the middle of the page, the helpline
  and Settings at the right. On a phone the name and Settings share the first row, and Board and
  List sit centred under them.
- **Words:** "employee", never "worker". Column names carry no subtitles. The company's full name
  is the title, in the wordmark's lettering (Montserrat 800, 22px), with no mark beside it; there is no Arzi logo.
- **Status is shown, never chosen:** there is no status menu. What staff do is a button that says
  what will happen ("Approve call").
- **Attention:** red is only for "Reopened" and "Didn't pick up", which sort to the top of Review.
- **Helpline number:** a green badge. Company rules live in Settings.
- **Marks** say who a complaint is from, not where it is, so they are neutral: a linen pill
  (`--color-bg-soft`, `--color-ink-2`, 8.7:1), 12px/500 with a 12px icon and a word: "Private"
  (lock) and "Unidentified" (alert). On the complaint page the same facts sit in the employee
  card as a sentence and a linen note.
- **Employees** is the third tab: the list as rows (name and ID, role and site, masked number,
  joining date, remove), "Add employee" as the page's one filled button, "Upload CSV" beside it.

## Moving the app onto the system

**Done for the app (2026-12-09).** `tokens.css` holds every token; `app.html` loads it before
`styles.css`. `styles.css` was rewritten so each rule appears once (the old second "landing
system" layer is folded in), on the canonical token names, with sizes in `rem` and radii,
spacing, weights and durations on the scales; History's rules live there too. The language picker is now one Tab stop with arrow-key selection, like the landing
page's language tabs.

**App addresses (2026-12-09).** They follow the usual pattern: a plural collection, then an
item's opaque id, lowercase, and never personal data such as a phone number. `/app` (Home),
`/app/letters` and `/app/letters/c_…` (one letter), `/app/history`, `/app/history/callers/u_…`
(one caller) and `/app/history/calls/c_…` (one call) (`screens.js`, `calls.js`). A caller's
`u_…` id is random and stored with the caller. Old links (`/app.html#calls…`, `#letters`,
`/history.html`) are moved to these addresses.

**The app's bands (2026-12-09).** `.app-band` sits behind the top of every app screen (460px and
`--radius-card` on desktop, 280px and `--radius-xl` on phones). `screens.js` sets `data-screen` on it, and
each screen takes one of the landing page's panels (section 8, panel art): Home `.art-confirm`,
the call `.art-speak` (its voice bars repeated smaller), the letter and My complaints `.art-petition`,
History `.art-history`, each with its motif and its own pair of drawings, never the landing
page's (`img/art/app-*.svg`, OpenClipart via FreeSVG, CC0, recoloured in Arzi tones): a microphone
and a speech bubble, a handset and a reply bubble, a pen nib and an "Approved" seal, a folder and
pages, an hourglass and a clock. `main` overlaps the band, so a screen's
`.page-head` lands on it: the title in `--color-ink` (12.6:1 or better on every band), the status
line in a white chip (`--color-ink-2`, 9.6:1). The content floats in `.screen-card` (Home and the
call are cards themselves) with the landing feature card's `--color-bg`, radius and
`--shadow-card`; edge-to-edge pieces such as the call bar follow it through `--card-px`,
`--card-pb` and `--card-r`.

Still open:

1. **The landing page's names.** `landing.css` keeps its own token names (same values). When the
   landing page is next changed, switch it to `tokens.css` and the canonical names
   (`--color-midnight` → `--color-ink`, `--text-ui-h2` → `--text-h2`, and so on).
2. **One `components.css`** for what both stylesheets repeat (icon tiles, buttons, focus), once
   the landing page loads `tokens.css`.
3. **The landing page's audit findings** (its focus ring, call-line dimming, tab tint, closing
   contrast, seal green) remain open until the landing page is changed.
