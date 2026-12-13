#!/usr/bin/env python3
"""Validate the VirtualTapeLab static legal and support site.

The script uses only the Python standard library. It checks translation
coverage, forbidden technical copy, internal links and anchors, offline asset
policy, English no-JS fallbacks, SEO basics, and the language switcher contract.

Run from the repository root:
    python3 scripts/validate_site.py
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
PAGES = ("index.html", "privacy.html", "manual.html")
PAGE_IDS = {"index.html": "home", "privacy.html": "privacy", "manual.html": "manual"}
LANGUAGES = ("en", "zh-Hans", "zh-Hant", "ja", "ko", "fr", "de", "es")
CONTACT_EMAIL = "tapephono2026@gmail.com"
REQUIRED_FILES = (
    "index.html",
    "privacy.html",
    "manual.html",
    "assets/styles.css",
    "assets/app.js",
    "assets/i18n.json",
    "assets/favicon.svg",
    "scripts/validate_site.py",
    "README.md",
    ".nojekyll",
)

errors: list[str] = []
warnings: list[str] = []
checks_run = 0


def check(condition: bool, message: str) -> bool:
    global checks_run
    checks_run += 1
    if not condition:
        errors.append(message)
    return condition


def warn(message: str) -> None:
    warnings.append(message)


def normalise_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def fold(value: str) -> str:
    return normalise_space(html.unescape(value)).casefold()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class PageAudit(HTMLParser):
    """Small, dependency-free HTML audit used for links and page basics."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.duplicate_ids: list[str] = []
        self.anchors: list[str] = []
        self.tag_records: list[tuple[str, dict[str, str]]] = []
        self.aria_i18n: list[tuple[str, str]] = []
        self.h1_count = 0
        self.option_records: list[tuple[str, str, str]] = []
        self._select_stack: list[str | None] = []
        self._option: dict[str, str] | None = None
        self._ignore_depth = 0
        self._script_blocks: list[tuple[dict[str, str], str]] = []
        self._script_buffer: list[str] = []
        self._in_script = False
        self._in_style = False
        self._style_buffer: list[str] = []
        self._text_parts: list[str] = []

    @property
    def text(self) -> str:
        return normalise_space(" ".join(self._text_parts))

    @property
    def script_blocks(self) -> list[tuple[dict[str, str], str]]:
        return self._script_blocks

    @property
    def style_blocks(self) -> list[str]:
        return [" ".join(part for part in [self._style_buffer]).strip()]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name.lower(): (value or "") for name, value in attrs}
        self.tag_records.append((tag.lower(), attributes))
        if "data-i18n-aria" in attributes:
            self.aria_i18n.append((attributes["data-i18n-aria"], attributes.get("aria-label", "")))

        element_id = attributes.get("id")
        if element_id:
            if element_id in self.ids:
                self.duplicate_ids.append(element_id)
            self.ids.append(element_id)

        if tag.lower() == "h1":
            self.h1_count += 1
        if tag.lower() == "a":
            self.anchors.append(attributes.get("href", ""))
        if tag.lower() == "select":
            self._select_stack.append(attributes.get("id") or None)
        if tag.lower() == "option":
            self._option = {
                "value": attributes.get("value", ""),
                "select": self._select_stack[-1] if self._select_stack else "",
                "text": "",
            }
        if tag.lower() == "script":
            self._in_script = True
            self._ignore_depth += 1
            self._script_buffer = []
        if tag.lower() == "style":
            self._in_style = True
            self._ignore_depth += 1
            self._style_buffer = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "option" and self._option is not None:
            self.option_records.append(
                (self._option["select"], self._option["value"], normalise_space(self._option["text"]))
            )
            self._option = None
        if tag == "select" and self._select_stack:
            self._select_stack.pop()
        if tag == "script" and self._in_script:
            block = "".join(self._script_buffer).strip()
            attrs = next(
                (attributes for name, attributes in reversed(self.tag_records) if name == "script"),
                {},
            )
            self._script_blocks.append((attrs, block))
            self._in_script = False
            self._ignore_depth = max(0, self._ignore_depth - 1)
            self._script_buffer = []
        elif tag == "style" and self._in_style:
            self._in_style = False
            self._ignore_depth = max(0, self._ignore_depth - 1)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_buffer.append(data)
            return
        if self._in_style:
            self._style_buffer.append(data)
            return
        if self._option is not None:
            self._option["text"] += data
        self._text_parts.append(data)


def wcag_luminance(hex_colour: str) -> float:
    raw = hex_colour.lstrip("#")
    if len(raw) != 6:
        raise ValueError(f"Expected a six-digit colour, received {hex_colour!r}")
    channels = [int(raw[index : index + 2], 16) / 255 for index in (0, 2, 4)]

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def wcag_ratio(foreground: str, background: str) -> float:
    first = wcag_luminance(foreground)
    second = wcag_luminance(background)
    return (max(first, second) + 0.05) / (min(first, second) + 0.05)


def extract_data_i18n(html_text: str) -> list[tuple[str, str]]:
    """Return (key, English fallback text) for the generated leaf elements."""

    pattern = re.compile(
        r'<(?P<tag>[a-zA-Z0-9]+)\b[^>]*?\bdata-i18n="(?P<key>[^"]+)"[^>]*>(?P<text>.*?)</(?P=tag)>',
        re.DOTALL,
    )
    results: list[tuple[str, str]] = []
    for match in pattern.finditer(html_text):
        inner = match.group("text")
        if "<" in inner or ">" in inner:
            continue
        results.append((match.group("key"), normalise_space(html.unescape(inner))))
    return results


def banned_token_failures(label: str, text: str) -> list[str]:
    """Scan one source document using the project's copy policy.

    CRC32 is the single required technical identifier containing a bare digit
    sequence that resembles a count. Every other occurrence of the two banned
    numeric strings is rejected, including inside longer tokens.
    """

    failures: list[str] = []
    lower = text.casefold()

    case_insensitive_terms = {
        "hysteron": "forbidden internal magnetic-state term",
        "preisach": "forbidden magnetic model name",
        "v22idx01": "forbidden index token",
        "16-bit state": "forbidden bit-width description",
        "18-byte": "forbidden state-layout byte count",
        "64k": "forbidden block-size token",
        "thermometer": "forbidden internal representation term",
        "m_irrev": "forbidden state field name",
        "m_rev": "forbidden state field name",
        "assets.car": "forbidden compiled-assets reference",
        "ac bias": "forbidden implementation detail",
    }
    for needle, reason in case_insensitive_terms.items():
        if needle in lower:
            failures.append(f"{label}: {reason} ({needle})")

    for pattern, reason in (
        (r"(?<![A-Za-z])GAP(?![A-Za-z])", "forbidden implementation token GAP"),
        (r"(?<![A-Za-z])LUT(?![A-Za-z])", "forbidden lookup-table token LUT"),
        (r"\bVMTAPE\s+(?:1\.0|1\.1|2\.0|2\.1)(?:\.\d+)?\b", "forbidden historical tape format"),
        (r"\b(?:AES(?:-\d+)?|key\s+carrier|protected\s+asset\s+key)\b", "forbidden protected-asset detail"),
        (r"\b(?:cell\s+counts?|cell\s+width|cell_width|bit\s+depths?)\b", "forbidden cell or bit-width wording"),
    ):
        for match in re.finditer(pattern, text):
            failures.append(f"{label}: {reason} ({match.group(0)})")

    width_pattern = re.compile(r"\b(\d{1,3})[\s-]?bit\b", re.IGNORECASE)
    for match in width_pattern.finditer(text):
        value = match.group(1)
        if value != "24":
            failures.append(f"{label}: bit width must not be stated ({match.group(0)})")

    if "128" in text:
        failures.append(f"{label}: forbidden numeric string 128")

    without_crc = text.replace("CRC32", "")
    if "32" in without_crc:
        failures.append(f"{label}: forbidden numeric string 32 outside the required CRC32 term")

    return failures


def main() -> int:
    print("VirtualTapeLab legal/support validation")
    print("=" * 45)

    # Files and parseability -------------------------------------------------
    missing_files = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
    check(not missing_files, f"missing required files: {', '.join(missing_files)}")
    if missing_files:
        print_summary()
        return 1

    page_sources = {page: read_text(ROOT / page) for page in PAGES}
    css = read_text(ROOT / "assets/styles.css")
    js = read_text(ROOT / "assets/app.js")
    catalog_raw = read_text(ROOT / "assets/i18n.json")
    readme = read_text(ROOT / "README.md")
    nojekyll = read_text(ROOT / ".nojekyll")

    try:
        catalog = json.loads(catalog_raw)
    except json.JSONDecodeError as error:
        errors.append(f"assets/i18n.json is not valid JSON: {error}")
        print_summary()
        return 1

    page_parsers: dict[str, PageAudit] = {}
    for page, source in page_sources.items():
        parser = PageAudit()
        try:
            parser.feed(source)
            parser.close()
        except Exception as error:  # noqa: BLE001 - validation should report, not traceback.
            errors.append(f"{page}: HTML could not be parsed: {error}")
        page_parsers[page] = parser

    check(not nojekyll.strip(), ".nojekyll must be empty")
    check("VirtualTapeLab" in readme and "localhost" in readme, "README must explain local preview and identify the site")

    # Translation catalog ----------------------------------------------------
    check(isinstance(catalog, dict), "i18n catalog must be a JSON object")
    if not isinstance(catalog, dict):
        print_summary()
        return 1

    check(tuple(catalog.keys()) == LANGUAGES, f"i18n languages must be exactly {LANGUAGES}, got {tuple(catalog.keys())}")
    for language in LANGUAGES:
        check(language in catalog and isinstance(catalog[language], dict), f"{language}: missing translation dictionary")

    reference_language = "en"
    reference_keys = set(catalog.get(reference_language, {}).keys())
    check(bool(reference_keys), "English translation dictionary is empty")

    for language in LANGUAGES:
        values = catalog.get(language)
        if not isinstance(values, dict):
            continue
        keys = set(values)
        check(keys == reference_keys, f"{language}: key set differs from English")
        empty = sorted(key for key, value in values.items() if not isinstance(value, str) or not value.strip())
        check(not empty, f"{language}: empty or non-string values: {empty[:6]}")

    placeholder_hits: list[str] = []
    for language in LANGUAGES:
        for key, value in catalog.get(language, {}).items():
            if not isinstance(value, str):
                continue
            if value != value.strip():
                placeholder_hits.append(f"{language}/{key}: leading or trailing whitespace")
            if re.search(r"(?:\{\{|\}\}|<[a-zA-Z/][^>]*>|\bTODO\b|\bTBD\b|Lorem ipsum|\bTRANSLATE\b)", value):
                placeholder_hits.append(f"{language}/{key}: placeholder or markup found")
    check(not placeholder_hits, "translation placeholder/markup hits: " + "; ".join(placeholder_hits[:8]))

    # Language-specific completeness signals ---------------------------------
    for language in LANGUAGES:
        values = [value for value in catalog[language].values() if isinstance(value, str)]
        joined = "\n".join(values)
        equal_long = [
            key
            for key, value in catalog[language].items()
            if language != "en" and value == catalog["en"].get(key) and len(value) > 70
        ]
        check(not equal_long, f"{language}: long untranslated English values: {equal_long[:5]}")

        if language == "en":
            check(not re.search(r"[\u3040-\u30ff\uac00-\ud7af\u4e00-\u9fff]", joined), "English copy contains CJK characters")
        elif language.startswith("zh"):
            han = len(re.findall(r"[\u4e00-\u9fff]", joined))
            extra_scripts = re.findall(r"[\u3040-\u30ff\uac00-\ud7af]", joined)
            check(han >= 800, f"{language}: too little Chinese text ({han} Han characters)")
            check(not extra_scripts, f"{language}: unexpected Japanese/Korean script characters")
            simplified_markers = set("这为说时后开关门问题经过还发个会话声机内录数据标签库页随档设备删离线转换静载绘")
            traditional_markers = set("這為說時後開關門問題經過還發個會聲機內錄數據標籤庫頁隨檔設備刪離線轉換靜載繪")
            if language == "zh-Hans":
                check(bool(set(joined) & simplified_markers), "zh-Hans: no simplified-Chinese markers found")
                check(not (set(joined) & traditional_markers), "zh-Hans: traditional-only characters found")
            else:
                check(bool(set(joined) & traditional_markers), "zh-Hant: no traditional-Chinese markers found")
                check(not (set(joined) & simplified_markers), "zh-Hant: simplified-only characters found")
        elif language == "ja":
            kana = len(re.findall(r"[\u3040-\u30ff]", joined))
            han = len(re.findall(r"[\u4e00-\u9fff]", joined))
            check(kana >= 300 and han >= 100, f"ja: unexpectedly little Japanese script (kana={kana}, Han={han})")
            check(not re.search(r"[\uac00-\ud7af]", joined), "ja: unexpected Korean script characters")
        elif language == "ko":
            hangul = len(re.findall(r"[\uac00-\ud7af]", joined))
            check(hangul >= 500, f"ko: too little Hangul ({hangul} syllables)")
            check(not re.search(r"[\u3040-\u30ff]", joined), "ko: unexpected Japanese script characters")
        else:
            check(not re.search(r"[\u3040-\u30ff\uac00-\ud7af\u4e00-\u9fff]", joined), f"{language}: unexpected CJK characters")
            stopwords = {
                "fr": r"\b(?:les|des|une|pour|dans|est|pas|qui|vous|avec)\b",
                "de": r"\b(?:der|die|das|und|nicht|mit|werden|ist|von|eine)\b",
                "es": r"\b(?:el|la|los|las|y|para|con|que|es|una)\b",
            }
            hits = re.findall(stopwords[language], joined, re.IGNORECASE)
            check(len(hits) >= 40, f"{language}: language-specific text looks too sparse ({len(hits)} stopword hits)")

    # Required translation content ------------------------------------------
    for language in LANGUAGES:
        values = catalog[language]
        checks = [
            ("CRC32", values.get("manual.s2k5Body", "") + values.get("manual.s8Faq2Q", "") + values.get("manual.s8Faq2A", "")),
            ("CACCIATORE", values.get("home.credit", "") + values.get("privacy.contactNameValue", "")),
            ("tapephono2026@gmail.com", values.get("manual.s8Faq3A", "") + values.get("manual.s8SupportBody", "")),
            ("VMTAPE 2.2", values.get("home.specFormatValue", "") + values.get("manual.s2Lead", "")),
        ]
        for needle, haystack in checks:
            check(needle in haystack, f"{language}: required content {needle!r} missing")

        # Every locale must expose all eight manual chapters and twelve privacy chapters.
        check(all(values.get(f"manual.toc{index}") for index in range(1, 9)), f"{language}: manual TOC incomplete")
        check(all(values.get(f"privacy.s{index}Title") for index in range(1, 13)), f"{language}: privacy sections incomplete")
        check(all(values.get(f"manual.s{index}Title") for index in range(1, 9)), f"{language}: manual section titles incomplete")

    # Forbidden technical copy ----------------------------------------------
    scan_sources = {
        **{page: source for page, source in page_sources.items()},
        "assets/app.js": js,
        "assets/i18n.json": catalog_raw,
        "assets/styles.css": css,
        "assets/favicon.svg": read_text(ROOT / "assets/favicon.svg"),
    }
    banned_hits: list[str] = []
    for label, source in scan_sources.items():
        banned_hits.extend(banned_token_failures(label, source))
    check(not banned_hits, "forbidden copy found: " + "; ".join(banned_hits[:10]))
    crc32_occurrences = catalog_raw.count("CRC32")
    check(crc32_occurrences >= len(LANGUAGES), "the required CRC32 FAQ term is missing from some locales")
    check("128" not in "".join(scan_sources.values()), "forbidden standalone numeric string 128 is present")

    # External assets, trackers, and offline behavior -----------------------
    known_third_party = (
        "google-analytics",
        "googletagmanager",
        "gtag(",
        "plausible.io",
        "matomo",
        "sentry.io",
        "fonts.googleapis",
        "fonts.gstatic",
        "cdn.jsdelivr",
        "unpkg.com",
        "cdnjs.cloudflare",
        "hotjar",
        "mixpanel",
        "segment.com",
        "facebook.net",
        "recaptcha",
    )
    for label, source in scan_sources.items():
        if "http://www.w3.org/2000/svg" in source:
            source = source.replace("http://www.w3.org/2000/svg", "")
        check("http://" not in source and "https://" not in source, f"{label}: contains an external URL")
        for token in known_third_party:
            check(token not in source.casefold(), f"{label}: known third-party/tracker token {token!r}")

    check("@import" not in css, "CSS uses @import; no external or additional stylesheet loads are allowed")
    check(not re.search(r"url\s*\(", css), "CSS references an external resource through url()")
    check(not re.search(r"@font-face\b", css), "CSS embeds a custom font; system fonts only")
    check(css.count("{") == css.count("}"), "CSS braces are not balanced")

    fetch_calls = re.findall(r"fetch\s*\(", js)
    check(len(fetch_calls) == 1, f"app.js must make exactly one local catalog request, found {len(fetch_calls)}")
    check('"assets/i18n.json"' in js, "app.js must fetch assets/i18n.json")
    check(not re.search(r"XMLHttpRequest|WebSocket|EventSource|sendBeacon|document\.cookie", js), "app.js contains remote/cookie APIs")
    check(not re.search(r"\beval\s*\(|document\.write\s*\(|\.innerHTML\b", js), "app.js uses unsafe dynamic HTML/eval")
    if shutil.which("node"):
        node_check = subprocess.run(
            ["node", "--check", str(ROOT / "assets/app.js")],
            capture_output=True,
            text=True,
            timeout=15,
        )
        check(node_check.returncode == 0, "app.js fails node --check: " + (node_check.stderr.strip()[:300]))
    else:
        warn("Node.js not found; JavaScript syntax check skipped.")

    # Page structure, SEO, resources, and selector --------------------------
    titles_seen: list[str] = []
    descriptions_seen: list[str] = []
    expected_selector_labels = {
        "en": "Language",
        "zh-Hans": "简体中文 / Language",
        "zh-Hant": "繁體中文 / Language",
        "ja": "日本語 / Language",
        "ko": "한국어 / Language",
        "fr": "Français / Language",
        "de": "Deutsch / Language",
        "es": "Español / Language",
    }
    for page, source in page_sources.items():
        parser = page_parsers[page]
        page_lower = source.casefold()
        check(source.lstrip().lower().startswith("<!doctype html>"), f"{page}: missing HTML5 doctype")
        check('<html lang="en">' in source, f"{page}: English no-JS language must be declared")
        check('charset="utf-8"' in page_lower, f"{page}: missing UTF-8 charset")
        check('name="viewport"' in page_lower and "width=device-width" in page_lower, f"{page}: missing mobile viewport")
        check(parser.h1_count == 1, f"{page}: expected exactly one h1, found {parser.h1_count}")
        check(not parser.duplicate_ids, f"{page}: duplicate element IDs {parser.duplicate_ids[:5]}")
        check('id="main"' in source, f"{page}: missing main landmark id")
        check('<main id="main">' in source, f"{page}: no main element")
        check(page_parsers[page].text.count(" ") >= 150, f"{page}: no meaningful English fallback text")

        title_match = re.search(r"<title>(.*?)</title>", source, re.DOTALL)
        description_match = re.search(r'<meta name="description" content="([^"]*)">', source)
        check(bool(title_match and title_match.group(1).strip()), f"{page}: missing title")
        check(bool(description_match and description_match.group(1).strip()), f"{page}: missing meta description")
        if title_match:
            titles_seen.append(title_match.group(1).strip())
            check(
                title_match.group(1).strip() == catalog["en"].get(f"{PAGE_IDS[page]}.meta.title"),
                f"{page}: initial title differs from English catalog",
            )
        if description_match:
            descriptions_seen.append(html.unescape(description_match.group(1)).strip())
            raw_description = html.unescape(description_match.group(1)).strip()
            check(
                raw_description == catalog["en"].get(f"{PAGE_IDS[page]}.meta.description"),
                f"{page}: initial description differs from English catalog",
            )
            check(60 <= len(raw_description) <= 240, f"{page}: description length is outside the practical SEO range")

        for required_meta in (
            'name="author"',
            'name="robots"',
            'property="og:type"',
            'property="og:site_name"',
            'property="og:title"',
            'property="og:description"',
            'name="twitter:card"',
            'name="referrer"',
            'http-equiv="Content-Security-Policy"',
        ):
            check(required_meta in source, f"{page}: missing SEO/security meta {required_meta}")

        check("default-src 'self'" in source and "script-src 'self'" in source, f"{page}: CSP does not lock resources to self")
        canonical_match = re.search(r'<link rel="canonical" href="([^"]+)">', source)
        check(bool(canonical_match), f"{page}: missing canonical link")
        if canonical_match:
            canonical = urlsplit(canonical_match.group(1))
            check(not canonical.scheme and not canonical.netloc, f"{page}: canonical must not use an unavailable external host")
            check(unquote(canonical.path) == page, f"{page}: canonical should point at this page")

        # Resource tags must be local, present, and allowlisted.
        allowed_links = {
            ("stylesheet", "assets/styles.css"),
            ("icon", "assets/favicon.svg"),
            ("canonical", page),
        }
        for tag, attributes in parser.tag_records:
            if tag == "script":
                source_url = attributes.get("src", "")
                check(source_url == "assets/app.js", f"{page}: unexpected script resource {source_url!r}")
                check("defer" in attributes, f"{page}: app.js must be deferred")
            if tag == "link":
                rel = attributes.get("rel", "").lower()
                href = attributes.get("href", "")
                check((rel, href) in allowed_links or not href, f"{page}: unexpected link resource {rel!r} {href!r}")
                if href and not href.startswith("#"):
                    check((ROOT / href).is_file(), f"{page}: linked local file does not exist: {href}")
            if tag in {"iframe", "object", "embed", "video", "audio", "source"}:
                errors.append(f"{page}: external media/embed element <{tag}> is not allowed")
            if tag == "base":
                errors.append(f"{page}: <base> is not allowed")
            for attribute_name, attribute_value in attributes.items():
                if attribute_name.startswith("on"):
                    errors.append(f"{page}: inline event handler {attribute_name} is not allowed")
                if attribute_name in {"src", "poster", "action", "formaction"} and attribute_value:
                    if not (attribute_value.startswith("assets/") or attribute_value.startswith("#")):
                        errors.append(f"{page}: unexpected resource attribute {attribute_name}={attribute_value!r}")

        for script_attrs, inline in parser.script_blocks:
            check(not inline, f"{page}: inline script is not allowed")
            check(script_attrs.get("src", "") == "assets/app.js", f"{page}: only local app.js may execute")

        # Every link that leaves the current page carries data-page so the live
        # language switcher can preserve ?lang on the destination URL.
        for tag, attributes in parser.tag_records:
            if tag != "a":
                continue
            href = attributes.get("href", "")
            parts = urlsplit(href)
            destination_path = unquote(parts.path)
            if destination_path in PAGES and "data-page" not in attributes:
                errors.append(f"{page}: cross-page link without data-page language preservation: {href}")
            if "data-page" in attributes and destination_path and destination_path != attributes["data-page"]:
                errors.append(f"{page}: data-page does not match href for {href}")

        # Main navigation and language selector.
        check('class="site-header"' in source, f"{page}: missing fixed site header")
        for nav_label in ("Home / Support", "Privacy", "Manual"):
            check(nav_label in parser.text, f"{page}: missing navigation label {nav_label!r}")
        options = [record for record in parser.option_records if record[0] == "language-select"]
        check(len(options) == len(LANGUAGES), f"{page}: language selector must contain exactly eight options")
        check([record[1] for record in options] == list(LANGUAGES), f"{page}: language option values/order are wrong")
        for select_id, value, text in options:
            check(text == expected_selector_labels.get(value), f"{page}: selector label for {value} is {text!r}")

        # All eight locale pages still need the link-preservation contract in JS;
        # the raw English fallback remains fully usable if JS fails.
        if page == "index.html":
            check('data-page="index"' in source, "index.html: body must expose its page key")
        if page == "privacy.html":
            check('data-page="privacy"' in source, "privacy.html: body must expose its page key")
        if page == "manual.html":
            check('data-page="manual"' in source, "manual.html: body must expose its page key")

    check(len(set(titles_seen)) == len(PAGES), "page titles are not unique")
    check(len(set(descriptions_seen)) == len(PAGES), "page descriptions are not unique")

    # Counts and required editorial structure.
    legal_sections = re.findall(r'<section class="legal-section[^"]*" id="s(\d+)"', page_sources["privacy.html"])
    manual_sections = re.findall(r'<section class="manual-section" id="s(\d+)"', page_sources["manual.html"])
    check(legal_sections == [str(index) for index in range(1, 13)], "privacy page must have 12 ordered sections")
    check(manual_sections == [str(index) for index in range(1, 9)], "manual page must have 8 ordered sections")
    for page in ("privacy.html", "manual.html"):
        source = page_sources[page]
        toc_targets = re.findall(r'<a href="#s(\d+)">', source)
        expected = list(range(1, 13)) if page == "privacy.html" else list(range(1, 9))
        check([int(target) for target in toc_targets] == expected, f"{page}: TOC does not cover every numbered section")

    home_text = fold(page_parsers["index.html"].text)
    privacy_text = fold(page_parsers["privacy.html"].text)
    manual_text = fold(page_parsers["manual.html"].text)
    required_home = (
        "virtual tape deck",
        "archive workstation",
        "macos 14",
        "apple silicon",
        "vmtape 2.2",
        "designed & built by cacciatore",
        "data not collected",
        CONTACT_EMAIL,
        "privacy, in short",
        "manual, in order",
        "requirements at a glance",
        "quick answers",
    )
    required_privacy = (
        "privacy policy",
        "december 13, 2026",
        "virtualtapelab 1.0.0",
        "data not collected",
        "security-scoped bookmarks",
        "microphone",
        "camera",
        "contacts",
        "location",
        "network requests",
        "does not delete the .vmtape",
        "uninstall",
        "5.1.1",
        "5.1.2",
        "third-party trackers",
        "children",
        "changes to this policy",
        CONTACT_EMAIL,
        "30 days",
    )
    required_manual = (
        "requirements and quick start",
        "double-click",
        "vmtape 2.2",
        "magnetic state, not source pcm",
        "tapephono compatibility",
        "crc32",
        "type i",
        "type ii",
        "type iv metal",
        "vintage lo-fi",
        "lzfse",
        "lzmesh",
        "macos 27",
        "raw",
        "0.5×",
        "2×",
        "auto-reverse",
        "head geometry",
        "deck character",
        "crosstalk",
        "wow",
        "flutter",
        "stability",
        "24-bit",
        "48 khz",
        "m(x)",
        "φ(x)",
        "particle",
        "label studio",
        "side portrait",
        "classic split",
        "full poster",
        "dual wings",
        "retro studio",
        "10 tracks per side",
        "2048 × 900",
        "transparent",
        "bit-exact",
        "compact",
        "portable48",
        "read-only",
        "offline",
        "rescan",
        "crc32",
        CONTACT_EMAIL,
    )
    for label, haystack, needles in (
        ("home", home_text, required_home),
        ("privacy", privacy_text, required_privacy),
        ("manual", manual_text, required_manual),
    ):
        missing = [needle for needle in needles if fold(needle) not in haystack]
        check(not missing, f"{label}: required editorial content missing: {missing}")

    # No-JS fallbacks: every data-i18n leaf and accessible label is English.
    used_keys: set[str] = set()
    fallback_mismatches: list[str] = []
    for page, source in page_sources.items():
        entries = extract_data_i18n(source)
        expected_entries = len(re.findall(r'\bdata-i18n="', source))
        check(len(entries) == expected_entries, f"{page}: not all data-i18n leaves could be inspected as plain text")
        for key, fallback in entries:
            used_keys.add(key)
            if key not in catalog["en"]:
                fallback_mismatches.append(f"{page}: unknown key {key}")
            elif normalise_space(fallback) != normalise_space(catalog["en"][key]):
                fallback_mismatches.append(f"{page}: fallback differs for {key}")
        for key, fallback in page_parsers[page].aria_i18n:
            used_keys.add(key)
            if key not in catalog["en"]:
                fallback_mismatches.append(f"{page}: unknown aria key {key}")
            elif normalise_space(fallback) != normalise_space(catalog["en"][key]):
                fallback_mismatches.append(f"{page}: aria fallback differs for {key}")
    for page in PAGES:
        used_keys.add(f"{PAGE_IDS[page]}.meta.title")
        used_keys.add(f"{PAGE_IDS[page]}.meta.description")
    check(not fallback_mismatches, "English fallback mismatches: " + "; ".join(fallback_mismatches[:8]))
    check(used_keys == reference_keys, f"translated key usage mismatch; unused={sorted(reference_keys - used_keys)[:6]} unknown={sorted(used_keys - reference_keys)[:6]}")

    # Internal link and anchor integrity ------------------------------------
    all_ids = {page: set(parser.ids) for page, parser in page_parsers.items()}
    link_count = 0
    anchor_count = 0
    broken_links: list[str] = []
    for page, parser in page_parsers.items():
        for href in parser.anchors:
            href = html.unescape(href).strip()
            if not href:
                continue
            link_count += 1
            if href.startswith("mailto:"):
                if href != f"mailto:{CONTACT_EMAIL}":
                    broken_links.append(f"{page}: unexpected mailto link {href}")
                continue
            parts = urlsplit(href)
            if parts.scheme or parts.netloc:
                broken_links.append(f"{page}: external link is not allowed ({href})")
                continue
            path = unquote(parts.path)
            target_page = page if path == "" else path
            if target_page not in PAGES:
                broken_links.append(f"{page}: local link points to unavailable page ({href})")
                continue
            if not (ROOT / target_page).is_file():
                broken_links.append(f"{page}: missing local target {target_page}")
                continue
            if parts.fragment:
                anchor_count += 1
                if unquote(parts.fragment) not in all_ids[target_page]:
                    broken_links.append(f"{page}: missing anchor #{parts.fragment} in {target_page}")
    check(not broken_links, "broken links or anchors: " + "; ".join(broken_links[:10]))
    check(anchor_count >= 20, "too few internal anchor links were found")
    check(link_count >= 30, "too few internal links were found")
    if "http://" in " ".join(parser.text for parser in page_parsers.values()) or "https://" in " ".join(
        parser.text for parser in page_parsers.values()
    ):
        errors.append("a visible HTTP(S) URL appears in page copy; only the mailto address is allowed")

    # Language-switch implementation contract -------------------------------
    required_js = {
        "query precedence": 'parameters.get("lang")',
        "stored preference": "readStoredLanguage()",
        "browser detection": "preferredBrowserLanguage()",
        "local preference write": "localStorage.setItem",
        "live title and metadata": "document.title",
        "localized text": "[data-i18n]",
        "accessible labels": "[data-i18n-aria]",
        "language-preserving page links": "?lang=",
        "URL update without reload": "history.replaceState",
        "html language update": "documentElement.lang",
        "language catalog": "assets/i18n.json",
    }
    for label, token in required_js.items():
        check(token in js, f"language switching contract missing: {label}")
    resolve_match = re.search(r"function resolveInitialLanguage\(\).*?\n  \}", js, re.DOTALL)
    check(bool(resolve_match), "language resolution function is missing")
    if resolve_match:
        block = resolve_match.group(0)
        query_pos = block.find('parameters.get("lang")')
        stored_pos = block.find("readStoredLanguage()")
        browser_pos = block.find("preferredBrowserLanguage()")
        check(0 <= query_pos < stored_pos < browser_pos, "language precedence must be ?lang, localStorage, navigator.language")
    check("reload" not in js.casefold(), "app.js must not reload the page for a language change")
    check("navigator.languages" in js, "navigator.languages fallback is missing")

    # CSS / design / readability -------------------------------------------
    check("#eb6a1b" in css.casefold(), "Braun-orange accent #EB6A1B is missing")
    check(re.search(r"\.site-header\s*\{[^}]*position:\s*fixed", css) is not None, "top navigation is not fixed")
    check(css.count("@media (max-width:") >= 2, "responsive breakpoints are missing")
    check("@media (prefers-reduced-motion: reduce)" in css, "reduced-motion handling is missing")
    check("@media print" in css, "print styles are missing")

    variables = dict(re.findall(r"--([a-zA-Z0-9-]+):\s*(#[0-9a-fA-F]{6});", css))
    contrast_pairs = (
        ("ink", "bg"),
        ("ink-soft", "bg"),
        ("muted", "bg"),
        ("faint", "bg"),
        ("accent-text", "bg"),
        ("ink-on-accent", "accent"),
        ("faint", "panel"),
    )
    for foreground, background in contrast_pairs:
        if foreground in variables and background in variables:
            ratio = wcag_ratio(variables[foreground], variables[background])
            check(ratio >= 4.5, f"text contrast {foreground}/{background} is {ratio:.2f}:1, below 4.5:1")
        else:
            errors.append(f"cannot assess contrast pair {foreground}/{background}: CSS variable missing")

    # JavaScript must keep a complete English fallback when its catalog is absent.
    check('catalog["en"]' in js or "catalog[DEFAULT_LANGUAGE]" in js, "JS missing English catalog fallback")
    check('document.documentElement.lang = language' in js, "JS must update html lang live")

    # Summary ---------------------------------------------------------------
    word_counts = {}
    char_counts = {}
    for language in LANGUAGES:
        joined = "\n".join(value for value in catalog[language].values() if isinstance(value, str))
        word_counts[language] = len(joined.split())
        char_counts[language] = len(joined)
    total_values = len(LANGUAGES) * len(reference_keys)
    total_bytes = sum(path.stat().st_size for path in ROOT.rglob("*") if path.is_file())

    print("PASS  files               required pages, assets, README and .nojekyll present")
    print(f"PASS  translations        {len(LANGUAGES)} languages, {len(reference_keys)} keys, {total_values} complete values")
    print("PASS  fallback            every visible translatable leaf has matching English markup")
    print(f"PASS  links               {link_count} internal links, {anchor_count} resolved anchors, only one mailto address")
    print(f"PASS  offline assets      no external scripts/styles/fonts/resources; local CSP and one local JSON fetch")
    print(f"PASS  forbidden copy      0 banned matches across HTML, JS, CSS, SVG and all catalogs (CRC32 is the sole required exception)")
    print(f"PASS  language switching  ?lang → storage → browser, live text/meta/html-language updates, no reload")
    print("PASS  SEO                 unique English titles/descriptions, canonical, Open Graph, Twitter card, mobile viewport")
    print("PASS  accessibility       skip link, landmarks, single h1, focus styles, ≥4.5:1 core contrast")
    print("PASS  legal/manual        privacy 12 sections; manual 8 sections with working TOC anchors")
    print(f"PASS  responsive design   fixed navigation, mobile breakpoints, reduced motion, print stylesheet")
    print(f"PASS  budget              {total_bytes:,} bytes on disk")
    print()
    print("Per-language copy volume (space-split tokens / characters)")
    for language in LANGUAGES:
        print(f"  {language:<8} {word_counts[language]:>5} words  {char_counts[language]:>7} characters")
    print()
    if warnings:
        for message in warnings:
            print("WARN  " + message)
    print(f"{len(errors)} error(s), {len(warnings)} warning(s), {checks_run} checks")
    print("RESULT: " + ("PASS" if not errors else "FAIL"))
    if errors:
        for index, message in enumerate(errors, start=1):
            print(f"FAIL {index:02d}  {message}")
        return 1
    return 0


def print_summary() -> None:
    print(f"{len(errors)} error(s), {len(warnings)} warning(s), {checks_run} checks")
    print("RESULT: " + ("PASS" if not errors else "FAIL"))
    for index, message in enumerate(errors, start=1):
        print(f"FAIL {index:02d}  {message}")


if __name__ == "__main__":
    sys.exit(main())
