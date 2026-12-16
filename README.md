# VirtualTapeLab — Support & Documentation

Static support, privacy, and manual pages for **VirtualTapeLab 1.0.0** by
**CACCIATORE**. The site is self-contained: system fonts, local CSS and
JavaScript, a local language catalog, and a local favicon. It loads no remote
fonts, scripts, images, analytics, advertising, trackers, or cookies.

## Pages

| File | Contents |
| --- | --- |
| `index.html` | App identity, one-sentence summary, and exactly three Manual / Privacy / Support blocks |
| `privacy.html` | 12-section privacy policy (policy 1.1), effective 2026-12-13, last updated 2026-12-16; Data Not Collected with Apple-handled optional Pro/iCloud disclosure |
| `manual.html` | 8-chapter manual with a linked table of contents |
| `assets/styles.css` | Restrained dark theme, system sans-serif and monospace, responsive and print rules |
| `assets/app.js` | Local language resolution and live text updates |
| `assets/i18n.json` | Complete copy for all eight languages |
| `assets/favicon.svg` | Local favicon |
| `scripts/validate_site.py` | Release checks for copy, translations, links, assets, and layout policy |
| `screenshots/` | Browser captures listed below |

## Languages

The site is translated into `en`, `zh-Hans`, `zh-Hant`, `ja`, `ko`, `fr`, `de`,
and `es`. All eight locales have the same **234 entries** — 1,872 localized
values in total. The selector keeps the same labels on every page:

- `Language`
- `简体中文 / Language`
- `繁體中文 / Language`
- `日本語 / Language`
- `한국어 / Language`
- `Français / Language`
- `Deutsch / Language`
- `Español / Language`

Language resolution is:

1. a valid `?lang=` query parameter;
2. the saved `localStorage` choice;
3. the browser language list;
4. English.

Switching updates the document language, title, description, social metadata,
navigation, and body copy without a reload. Links between Home, Privacy, and
Manual keep the current language. The full English copy is present in the raw
HTML, so the pages remain readable with JavaScript disabled.

## Preview locally

The catalog is loaded with a same-origin `fetch`, so use a local server:

```bash
cd virtualtapelab-legal
python3 -m http.server 8000
```

Open `http://localhost:8000/`.

## Validate

```bash
python3 scripts/validate_site.py
```

The validator checks:

- all eight locales have identical, non-empty entry sets;
- every `data-i18n` English fallback matches `assets/i18n.json`;
- the home page has exactly three content blocks and no FAQ section;
- the home privacy card keeps core work local, says optional Pro/iCloud are handled by Apple, and no longer contains the old all-processing absolute in any locale;
- forbidden implementation vocabulary and numeric tokens are absent;
- no decorative cassette, reel, field-plot, or label-mock markup or classes;
- no `@keyframes`, animation, custom fonts, external URLs, or third-party code;
- local links and fragment anchors resolve;
- privacy has 12 ordered sections and the manual has 8, including 7.1 and 7.2;
- privacy policy version 1.1 carries the effective 2026-12-13 date, the localized last-updated 2026-12-16 date, and the Apple-handled Pro/iCloud disclosure in all eight locales;
- privacy.html and every privacy.* catalog value are scanned for internal identifiers and crypto terms; only the approved support email is masked, the structural canonical SEO link is excluded, and the validator reports the exception;
- the privacy page keeps Data Not Collected and does not restore the removed absolute no-network/no-sync claims;
- the selector labels, URL/storage/browser precedence, and no-reload contract;
- SEO/security metadata, canonical links, CSP, and one local catalog fetch;
- responsive breakpoints, print and reduced-motion rules, and core contrast;
- JavaScript syntax with `node --check` when Node.js is available.

## Browser captures

The screenshots in `screenshots/` were captured from the running site in
headless Google Chrome after switching the interface to Simplified Chinese. They
are real browser captures, not mock-ups. The privacy capture was refreshed for
policy version 1.1:

| File | Viewport |
| --- | --- |
| `simplified-home-zh.png` | 1440 × 900 desktop viewport |
| `simplified-privacy-zh.png` | 1440 px wide desktop, full page (policy 1.1) |
| `simplified-manual-zh.png` | 1440 px wide desktop, full page |
| `mobile-home-zh.png` | 390 × 844 mobile viewport |

The mobile run also verifies that the home, privacy, and manual pages have no
horizontal overflow at 390 px. The privacy page was also checked in headless
Chrome in all eight locales for live title/meta updates, localized dates,
policy version 1.1, a clean console, and no horizontal overflow at 390 px. To
reproduce the desktop captures:

```bash
python3 -m http.server 8000
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new --window-size=1440,900 \
  --virtual-time-budget=3000 \
  --screenshot=screenshots/simplified-home-zh.png \
  "http://localhost:8000/index.html?lang=zh-Hans"
```

For the full-page privacy and manual captures, use Chrome DevTools Protocol
`Page.captureScreenshot` with `captureBeyondViewport` enabled, or the browser
tooling of your choice. If the host blocks Chrome's sandbox, add
`--no-sandbox` for this local preview only.

## Copy and asset policy

- The privacy policy states **Data Not Collected** and documents local audio and
  file processing, the App Sandbox, security-scoped bookmarks, local settings
  and history, deletion behavior, children's privacy, policy changes, and
  contact. Policy version 1.1 adds the optional one-time Pro purchase, Restore
  Purchases, and personal iCloud sync of non-personal purchased Pro status,
  all handled by Apple without developer access to user data.
- The manual uses the current product terms: **VMTAPE 2.2**, **Portable 48k**,
  **Bit-Exact**, **Compact**, and **CRC32**.
- Only `CRC32` may contain the digit pair commonly used in internal counts.
- The only outbound link is the support address `tapephono2026@gmail.com`.

## Deployment

Public repository and GitHub Pages site:
<https://caciatore2025.github.io/virtualtapelab-legal/>

© 2026 CACCIATORE · VirtualTapeLab 1.0.0
