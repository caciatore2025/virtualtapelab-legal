# VirtualTapeLab — Legal & Support

Static legal and support pages for **VirtualTapeLab 1.0.0**, designed and built by
**CACCIATORE**. The site is self-contained: no remote fonts, third-party scripts,
analytics, advertising, tracker pixels, CDNs, or cookies.

## Pages

| File | Contents |
| --- | --- |
| `index.html` | Product overview, privacy/manual entry cards, requirements, support contact, short FAQ |
| `privacy.html` | 12-section privacy policy effective 2026-12-13 |
| `manual.html` | 8-chapter user manual with clickable contents and fixed anchors |
| `assets/styles.css` | Dark matte VTL theme with Braun orange (`#EB6A1B`), responsive layout, print theme |
| `assets/app.js` | Dependency-free language resolution and live DOM localization |
| `assets/i18n.json` | Complete copy for all eight languages |
| `assets/favicon.svg` | Local inline-style SVG favicon |
| `scripts/validate_site.py` | Release gate for translations, copy policy, links, assets, SEO, and accessibility basics |

## Languages

The interface and all three documents are translated into:

`en`, `zh-Hans`, `zh-Hant`, `ja`, `ko`, `fr`, `de`, `es`

Every locale has the same **281 keys** (2,248 localized values in total). The
native selector always shows the chosen language next to the literal
` / Language` suffix; English reads just `Language`, as specified.

Language resolution is:

1. valid `?lang=` query parameter;
2. saved local preference in `localStorage`;
3. browser language (`navigator.languages` / `navigator.language`);
4. English fallback.

Switching updates the document language, page title, description, Open Graph
metadata, navigation, and body copy without a reload. Links between the three
pages keep the current language. The complete English copy is also present in
the raw HTML, so the site remains readable and complete with JavaScript off.

## Preview locally

Language switching loads `assets/i18n.json` with a same-origin fetch, so use a
local HTTP server rather than opening the pages directly through `file://`:

```bash
cd virtualtapelab-legal
python3 -m http.server 8000
```

Then open `http://localhost:8000/`.

## Validate

```bash
python3 scripts/validate_site.py
```

The validator prints a pass/fail summary and copy-count table. It checks:

- all eight locales have identical, non-empty key sets;
- every `data-i18n` English no-JS fallback matches the English catalog;
- forbidden implementation vocabulary and numeric counts;
- no external resources, third-party trackers, remote fonts, or unsafe JS;
- all local links, page files, and fragment anchors resolve;
- required privacy/manual sections and editorial content;
- fixed navigation, eight-option language selector, language precedence, and
  no-reload switching contract;
- SEO/security metadata, canonical links, and CSP;
- responsive breakpoints, reduced-motion and print rules, and core text contrast;
- JavaScript syntax with `node --check` when Node.js is available.

The copy audit deliberately allows the required product term **CRC32** in the
manual's integrity-check and FAQ copy. It contains no other occurrence of the
forbidden numeric strings; all cell counts, block sizes, bit widths other than
the specified 24-bit WAV export, and internal implementation names are absent.

## Offline and privacy posture

- No third-party network requests. The only `fetch` reads the local i18n
  catalog.
- System font stacks only; no web fonts.
- No cookies, analytics, pixels, telemetry, or advertising.
- A strict same-origin Content Security Policy is set in every page.
- The only outbound link is the `mailto:tapephono2026@gmail.com` support address.
- The app it documents is itself local-only; the policy is written for the
  VirtualTapeLab 1.0.0 implementation and Apple App Review Guidelines 5.1.1 and
  5.1.2.

## Deployment notes

This directory has no Git remote and nothing has been committed or pushed. It is
ready to become a GitHub Pages/static host root later. `.nojekyll` is present.

Canonical links are intentionally relative because no deployment hostname was
provided. Once the final URL is known, replace them with absolute canonical URLs
and add locale `hreflang` alternates if the host will expose one URL per
language. The current pages still provide correct English titles, descriptions,
Open Graph/Twitter metadata, and a per-page canonical reference.

© 2026 CACCIATORE. Contact: <tapephono2026@gmail.com>.
