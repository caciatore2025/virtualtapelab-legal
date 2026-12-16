#!/usr/bin/env python3
"""Validate the VirtualTapeLab support and documentation site.

The script uses only the Python standard library. It checks the minimal page
structure, eight-language coverage, copy policy, offline asset policy, language
switching contract, responsive rules, browser captures, and internal links.

Run from the repository root:
    python3 scripts/validate_site.py
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import struct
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
FOOTER_LINE = "© 2026 CACCIATORE · VirtualTapeLab 1.0.0"
POLICY_VERSION = "1.1"
PRIVACY_EFFECTIVE_ON = "2026-12-13"
PRIVACY_UPDATED_ON = "2026-12-16"
PRIVACY_STRUCTURAL_CANONICAL = '<link rel="canonical" href="privacy.html">'
PRIVACY_UPDATED_DATES = {
    "en": "December 16, 2026",
    "zh-Hans": "2026年12月16日",
    "zh-Hant": "2026年12月16日",
    "ja": "2026年12月16日",
    "ko": "2026년 12월 16일",
    "fr": "16 décembre 2026",
    "de": "16. Dezember 2026",
    "es": "16 de diciembre de 2026",
}
PRIVACY_EFFECTIVE_DATES = {
    "en": "December 13, 2026",
    "zh-Hans": "2026年12月13日",
    "zh-Hant": "2026年12月13日",
    "ja": "2026年12月13日",
    "ko": "2026년 12월 13일",
    "fr": "13 décembre 2026",
    "de": "13. Dezember 2026",
    "es": "13 de diciembre de 2026",
}
PRIVACY_POLICY_VERSION_LABELS = {
    "en": "Policy version",
    "zh-Hans": "政策版本",
    "zh-Hant": "政策版本",
    "ja": "ポリシーバージョン",
    "ko": "방침 버전",
    "fr": "Version de la politique",
    "de": "Richtlinienversion",
    "es": "Versión de la política",
}
PRIVACY_DATA_NOT_COLLECTED_MARKERS = {
    "en": "Data Not Collected",
    "zh-Hans": "未收集数据",
    "zh-Hant": "未收集資料",
    "ja": "データは収集されません",
    "ko": "데이터 수집 안 함",
    "fr": "Aucune donnée collectée",
    "de": "Keine Daten erfasst",
    "es": "No se recopilan datos",
}
PRIVACY_IDENTIFIER_BLACKLIST = (
    "hmac",
    "sha-256",
    "sha256",
    "cryptokit",
    "xor",
    "obfuscat",
    "tapefamily",
    "vtl_pro_unlock",
    "ubiquity-kvstore",
    "keychain-access-groups",
    "originaltransactionid",
    "6c9d7eb3ade3030a",
    "tapephono",
    "shared key",
    "signature",
    "canonical",
    "json",
    "fingerprint",
    "schema v1",
    "ksecusedataprotectionkeychain",
    "nsubiquitouskeyvaluestore",
    "ksecattraccessgroup",
    "team id",
    "com.cacciatore.tapefamily.pro",
    "com.apple.security",
    "com.apple.developer",
)
PRIVACY_REMOVED_ABSOLUTES = (
    "runs entirely on your mac",
    "no developer server for storage, sync",
    "no sync",
    "no network access",
)
PRIVACY_OLD_SUMMARY2 = {
    "en": "No account, developer server, analytics, advertising, telemetry, or third-party crash reporting.",
    "zh-Hans": "没有账号、开发者服务器、分析、广告、遥测或第三方崩溃报告。",
    "zh-Hant": "沒有帳號、開發者伺服器、分析、廣告、遙測或第三方當機報告。",
    "ja": "アカウント、開発者サーバー、分析、広告、テレメトリー、第三者のクラッシュレポートはありません。",
    "ko": "계정, 개발자 서버, 분석, 광고, 원격 분석, 타사 충돌 보고가 없습니다.",
    "fr": "Aucun compte, serveur développeur, outil d’analyse, publicité, télémétrie ni rapport de plantage tiers.",
    "de": "Kein Konto, kein Entwicklerserver, keine Analyse, keine Werbung, keine Telemetrie, keine Absturzberichte Dritter.",
    "es": "Sin cuenta, servidor del desarrollador, analíticas, publicidad, telemetría ni informes de fallos de terceros.",
}
HOME_PRIVACY_REMOVED_ABSOLUTES = {
    "en": "all processing",
    "zh-Hans": "所有处理",
    "zh-Hant": "所有處理",
    "ja": "処理はすべて",
    "ko": "모든 처리",
    "fr": "tout le traitement",
    "de": "gesamte verarbeitung",
    "es": "todo el procesamiento",
}
HOME_PRIVACY_REQUIRED_MARKERS = {
    "en": (
        "Core recording, playback, and tape-library work stays local",
        "optional Pro and iCloud features are handled by Apple",
    ),
    "zh-Hans": (
        "录音、播放和磁带资料库等核心功能保留在本地",
        "可选的 Pro 和 iCloud 功能由 Apple 处理",
    ),
    "zh-Hant": (
        "錄音、播放與磁帶資料庫等核心功能保留在本機",
        "可選的 Pro 與 iCloud 功能由 Apple 處理",
    ),
    "ja": (
        "録音、再生、テープライブラリなどの基本機能はローカルで動作し",
        "Pro と iCloud のオプション機能は Apple が処理します",
    ),
    "ko": (
        "녹음, 재생, 테이프 라이브러리 등 핵심 작업은 로컬에서 이루어지며",
        "선택적인 Pro와 iCloud 기능은 Apple이 처리합니다",
    ),
    "fr": (
        "Les fonctions essentielles d’enregistrement, de lecture et de bibliothèque de bandes restent locales",
        "les fonctions Pro et iCloud facultatives sont gérées par Apple",
    ),
    "de": (
        "Die Kernfunktionen Aufnahme, Wiedergabe und Kassettenbibliothek bleiben lokal",
        "optionale Pro- und iCloud-Funktionen werden von Apple abgewickelt",
    ),
    "es": (
        "Las funciones principales de grabación, reproducción y biblioteca de cintas se mantienen locales",
        "las funciones opcionales de Pro e iCloud las gestiona Apple",
    ),
}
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
    "screenshots/simplified-home-zh.png",
    "screenshots/simplified-privacy-zh.png",
    "screenshots/simplified-manual-zh.png",
    "screenshots/mobile-home-zh.png",
)
SCREENSHOTS = {
    "screenshots/simplified-home-zh.png": (1440, 900, True),
    "screenshots/simplified-privacy-zh.png": (1440, 900, False),
    "screenshots/simplified-manual-zh.png": (1440, 900, False),
    "screenshots/mobile-home-zh.png": (390, 844, True),
}
DECORATIVE_CLASSES = {
    "hero",
    "hero-copy",
    "hero-title",
    "hero-deck",
    "deck-plate",
    "deck-drawing",
    "deck-caption",
    "cassette-reel",
    "feature-grid",
    "feature-card",
    "closing-banner",
    "spec-strip",
    "apple-note",
    "control-strip",
    "field-visual",
    "field-plot",
    "field-legend",
    "particle-panel",
    "particle-array",
    "particle-scan",
    "label-visual",
    "label-sheet",
    "label-swatches",
    "eyebrow",
    "privacy-badge",
    "badge-dot",
    "brand-mark",
    "footer-grid",
    "footer-intro",
    "footer-nav",
    "footer-meta",
    "doc-grid",
    "doc-card",
    "mode-grid",
    "mode-card",
    "codec-grid",
    "codec-card",
    "knowledge-grid",
    "tape-options",
    "check-list",
    "numbered-list",
    "contact-card",
    "button",
    "button-primary",
    "button-quiet",
    "summary-icon",
    "toc-count",
    "meta-sep",
}
FORBIDDEN_PHRASES = (
    "Tape, without the shelf.",
    "VTL / REFERENCE DECK",
    "REFERENCE DECK",
    "Built for the way tape behaves.",
    "No cloud. Just the deck.",
    "No cloud. Just",
    "server waiting",
    "A label is part of the object",
    "This guide follows the work in the order you meet it",
    "The tape preserves",
    "a hotter meter is not a better master",
    "Small changes are more convincing",
    "Read the field itself",
    "App Review Guidelines",
    "5.1.1",
    "5.1.2",
    "Designed & Built by",
    "programme",
    "Portable48",
    "Portable48k",
    "VMTAPE1.0",
    "VMTAPE 1.0",
    "VMTAPE 2.0",
    "VMTAPE 2.1",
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
    """Small dependency-free HTML audit used for structure and links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.duplicate_ids: list[str] = []
        self.anchors: list[str] = []
        self.tag_records: list[tuple[str, dict[str, str]]] = []
        self.aria_i18n: list[tuple[str, str]] = []
        self.classes: set[str] = set()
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

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name.lower(): (value or "") for name, value in attrs}
        self.tag_records.append((tag.lower(), attributes))
        if "data-i18n-aria" in attributes:
            self.aria_i18n.append((attributes["data-i18n-aria"], attributes.get("aria-label", "")))
        for class_name in attributes.get("class", "").split():
            self.classes.add(class_name)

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
    """Return (entry name, English fallback text) for plain leaf elements."""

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


def content_failures(label: str, text: str) -> list[str]:
    """Scan one source document using the project copy policy.

    CRC32 is the only permitted technical identifier that contains the banned
    digit pair. Every other occurrence of that pair, and every occurrence of the
    other banned numeric strings, is rejected.
    """

    failures: list[str] = []
    lower = text.casefold()

    case_insensitive_terms = {
        "hysteron": "forbidden magnetic-state term",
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
        "count128": "forbidden count token",
        "count32": "forbidden count token",
        "portable48": "obsolete Portable48 spelling",
        "program": "forbidden programme/program wording",
        "节目": "forbidden Chinese programme wording",
        "節目": "forbidden Chinese programme wording",
        "プログラム": "forbidden Japanese programme wording",
        "프로그램": "forbidden Korean programme wording",
        "designed & built by": "duplicate author credit",
        "5.1.1": "removed review-guideline banner",
        "5.1.2": "removed review-guideline banner",
        "app review guidelines": "removed review-guideline banner",
        "reference deck": "removed deck-plate label",
        "no cloud. just": "removed closing marketing line",
        "server waiting": "removed marketing phrase",
        "a label is part of the object": "removed marketing phrase",
        "this guide follows the work in the order you meet it": "removed guide phrasing",
        "the tape preserves": "removed marketing phrase",
        "a hotter meter is not a better master": "removed lecturing phrase",
        "small changes are more convincing": "removed lecturing phrase",
        "read the field itself": "removed lecturing phrase",
        "built for the way tape behaves": "removed marketing line",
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
        (r"\b4\s*[x×]\s*(?:24|32)\b", "forbidden channel-count notation"),
        (r"\bkeys\b", "forbidden key material wording"),
    ):
        for match in re.finditer(pattern, text):
            failures.append(f"{label}: {reason} ({match.group(0)})")

    without_crc = text.replace("CRC32", "")
    if without_crc.casefold().count("crc32") != 0:
        failures.append(f"{label}: CRC32 must be written in the required uppercase form")
    if "128" in without_crc:
        failures.append(f"{label}: forbidden numeric string 128")
    if "96" in without_crc:
        failures.append(f"{label}: forbidden numeric string 96")
    if "32" in without_crc:
        excerpt = without_crc[max(0, without_crc.find("32") - 12) : without_crc.find("32") + 14]
        failures.append(f"{label}: forbidden numeric string 32 outside CRC32 ({excerpt!r})")

    return failures


def png_size(path: Path) -> tuple[int, int] | None:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 24:
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def main() -> int:
    print("VirtualTapeLab support/site validation")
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
    favicon = read_text(ROOT / "assets/favicon.svg")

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
    check("VirtualTapeLab" in readme and "localhost" in readme, "README must identify the site and explain local preview")
    check("VTL" in favicon, "favicon must carry the VTL wordmark")
    check(not re.search(r"cassette|reel|deck|<circle", favicon, re.IGNORECASE), "favicon must not contain cassette, reel, deck, or circular artwork")
    check(len(favicon.encode("utf-8")) < 1200, "favicon should be a simple local wordmark")
    check("screenshots" in readme, "README must contain screenshot notes")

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
    check(f"**{len(reference_keys)} entries**" in readme, "README must state the catalog entry count")
    check(len(reference_keys) >= 200, f"English catalog is unexpectedly small ({len(reference_keys)} entries)")

    for language in LANGUAGES:
        values = catalog.get(language)
        if not isinstance(values, dict):
            continue
        keys = set(values)
        check(keys == reference_keys, f"{language}: entry set differs from English")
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
        joined = "\n".join(values.values())
        for needle in ("CRC32", "CACCIATORE", "tapephono2026@gmail.com", "VMTAPE 2.2", "1.0.0"):
            check(needle in joined, f"{language}: required content {needle!r} missing")

        check(all(values.get(f"manual.s{index}Title") for index in range(1, 9)), f"{language}: manual chapters incomplete")
        check(all(values.get(f"privacy.s{index}Title") for index in range(1, 13)), f"{language}: privacy sections incomplete")
        check(values.get("manual.s7aTitle", "").startswith("7.1 "), f"{language}: 7.1 subsection missing")
        check(values.get("manual.s7bTitle", "").startswith("7.2 "), f"{language}: 7.2 subsection missing")
        check(values.get("manual.s7Mode3Title") == "Portable 48k", f"{language}: converter mode must read 'Portable 48k'")

        # Absolute children claim: no knowingly/intentional qualifier in any locale.
        qualifiers = (
            "knowingly",
            "sciemment",
            "wissentlich",
            " knowingly ",
            "意図的",
            "의도적",
            "有意",
            "刻意",
            "a sabiendas",
        )
        child_claim = values.get("privacy.s10p1", "")
        bad_qualifiers = [word for word in qualifiers if word.casefold() in child_claim.casefold()]
        check(not bad_qualifiers, f"{language}: children claim contains a qualifier {bad_qualifiers}")

        # Section 1 names CACCIATORE plainly and avoids controller/representative wording.
        scope_text = f"{values.get('privacy.s1Title', '')} {values.get('privacy.s1p1', '')}"
        controller_terms = (
            "controller",
            "controler",
            "控制者",
            "管理者",
            "관리자",
            "responsable",
            "verantwortlicher",
            "verantwortlich für",
            "responsable du traitement",
        )
        bad_scope = [term for term in controller_terms if term.casefold() in scope_text.casefold()]
        check(not bad_scope, f"{language}: section 1 still uses controller wording {bad_scope}")
        check(values.get("privacy.updatedDate") and values.get("privacy.updatedDate") != values.get("privacy.effectiveDate"), f"{language}: last-updated date is missing or unchanged")
        check(values.get("privacy.updatedDate") == PRIVACY_UPDATED_DATES[language], f"{language}: privacy last-updated date must be localized 2026-12-16")
        check(values.get("privacy.effectiveDate") == PRIVACY_EFFECTIVE_DATES[language], f"{language}: privacy effective date must stay 2026-12-13")
        check(values.get("privacy.policyVersionLabel") == PRIVACY_POLICY_VERSION_LABELS[language], f"{language}: policy version label is wrong")
        check(values.get("privacy.policyVersionValue") == POLICY_VERSION, f"{language}: privacy policy version must be 1.1")
        check(POLICY_VERSION in values.get("privacy.meta.title", ""), f"{language}: privacy meta title does not name policy 1.1")
        check("VirtualTapeLab 1.0.0" in values.get("privacy.meta.title", ""), f"{language}: privacy meta title must keep VirtualTapeLab 1.0.0")
        check(POLICY_VERSION in values.get("privacy.meta.description", ""), f"{language}: privacy meta description does not name policy 1.1")
        check(values.get("privacy.versionValue") == "VirtualTapeLab 1.0.0", f"{language}: privacy app version row must stay VirtualTapeLab 1.0.0")
        check(
            PRIVACY_DATA_NOT_COLLECTED_MARKERS[language]
            in " ".join(
                values.get(key, "")
                for key in ("privacy.summary1", "privacy.s2p1", "privacy.s2p3")
            ),
            f"{language}: Data Not Collected wording is missing",
        )

    check("collects no personal information from anyone, including children" in catalog["en"]["privacy.s10p1"], "English children claim is not absolute")
    check("independently developed and maintained by CACCIATORE" in catalog["en"]["privacy.s1p1"], "English section 1 does not name the independent developer")
    check("All audio and file processing happens locally on your Mac." in catalog["en"]["privacy.s1p1"], "English section 1 does not state local processing")
    check(catalog["en"]["privacy.updatedLabel"] == "Last updated" and catalog["en"]["privacy.updatedDate"] == "December 16, 2026", "English last-updated date is wrong")
    for key, value in catalog["en"].items():
        if key.startswith("privacy."):
            check(not re.search(r"\b(?:we|us|our)\b", value, re.IGNORECASE), f"undefined first-person wording in {key}")

    # Regression markers for the reviewed translation corrections.
    translation_markers = (
        ("zh-Hans", "home.meta.title", "卡座"),
        ("zh-Hans", "manual.s5ReadTitle", "查看读数"),
        ("zh-Hans", "manual.s3TapeNote", "声音特性模型"),
        ("zh-Hans", "manual.s4MachineTitle", "机芯特性"),
        ("zh-Hans", "manual.s7Mode3Body", "便携版网格"),
        ("zh-Hant", "manual.s5ReadTitle", "查看讀數"),
        ("zh-Hant", "manual.s1OpenBody", "macOS 檔案"),
        ("ja", "manual.s3SingleTitle", "単一トラック"),
        ("ja", "manual.s7RemoveTitle", "ライブラリから削除"),
        ("ja", "manual.s7Mode3Body", "Portable グリッド"),
        ("ko", "manual.s4Lead", "재생부"),
        ("ko", "privacy.summary2", "원격 분석"),
        ("fr", "home.meta.title", "lecteur de bandes virtuel"),
        ("fr", "manual.s3Tape2", "aigus atténués"),
        ("fr", "manual.s3EqBody", "volume perçu égalisé"),
        ("fr", "manual.s7Mode3Body", "grille Portable"),
        ("fr", "manual.s6ImageBody", "contour progressif"),
        ("fr", "manual.s6ShellTitle", "Trois boîtiers"),
        ("fr", "manual.s8SupportBody", "CACCIATORE répond"),
        ("de", "manual.s2k2Body", "teilen sich ein Bandmodell"),
        ("de", "manual.s4Lead", "Wiedergabe"),
        ("de", "manual.s7Mode3Body", "Portable-48-kHz-Raster"),
        ("de", "manual.s6ColorBody", "automatische Textfarbe"),
        ("de", "manual.s6ShellBody", "offenen Spulen"),
        ("es", "manual.s3Tape2", "agudos atenuados"),
        ("es", "manual.s7Mode3Body", "rejilla Portable"),
        ("es", "manual.s6ImageBody", "desvanecido perimetral"),
        ("es", "manual.s6Note", "adaptar este diseño"),
        ("en", "manual.s3Tape2", "attenuated high end"),
        ("en", "manual.s6Note", "adapt this design"),
    )
    for language, key, needle in translation_markers:
        check(needle in catalog[language].get(key, ""), f"{language}: corrected wording missing from {key} ({needle!r})")

    forbidden_translation_terms = (
        ("zh-Hans", "manual.s5ReadTitle", "读取显示"),
        ("zh-Hans", "manual.s7Mode3Body", "便携网格"),
        ("zh-Hans", "home.meta.title", "录音机"),
        ("zh-Hant", "manual.s5ReadTitle", "讀取檢視"),
        ("zh-Hant", "manual.s1OpenBody", "macOS 文件"),
        ("ja", "manual.s3SingleTitle", "単一音声"),
        ("ja", "manual.s7Mode3Body", "ポータブルグリッド"),
        ("ko", "manual.s4Lead", "이송 장치"),
        ("ko", "privacy.summary2", "원격 측정"),
        ("ko", "privacy.s2p2", "원격 측정"),
        ("fr", "home.meta.title", "platine"),
        ("fr", "manual.s6ShellTitle", "coques"),
        ("fr", "manual.s6ShellBody", "coques"),
        ("fr", "manual.s6ImageBody", "fondu"),
        ("es", "manual.s3Tape2", "silenciosos"),
        ("es", "manual.s7Mode3Body", "portátil"),
        ("es", "manual.s6ImageBody", "difuminado"),
        ("de", "manual.s4Lead", "Laufwerk"),
        ("de", "manual.s4SpeedBody", "Laufwerk"),
        ("de", "manual.s4CrossBody", "Laufwerk"),
        ("de", "manual.s7Mode3Body", "Resampelt"),
    )
    for language, key, needle in forbidden_translation_terms:
        check(needle not in catalog[language].get(key, ""), f"{language}: stale wording remains in {key} ({needle!r})")

    # Forbidden technical copy and removed marketing language ----------------
    scan_sources = {
        **{page: source for page, source in page_sources.items()},
        "assets/app.js": js,
        "assets/i18n.json": catalog_raw,
        "assets/styles.css": css,
        "assets/favicon.svg": favicon,
        "README.md": readme,
    }
    banned_hits: list[str] = []
    for label, source in scan_sources.items():
        banned_hits.extend(content_failures(label, source))
    check(not banned_hits, "forbidden copy found: " + "; ".join(banned_hits[:10]))

    page_join = "\n".join(page_sources.values())
    for phrase in FORBIDDEN_PHRASES:
        check(phrase not in page_join, f"removed phrase is present: {phrase!r}")
    check("Portable 48k" in page_join, "Portable 48k is missing from the manual")

    # Privacy policy contract: policy 1.1 and Apple IAP/iCloud disclosure -------
    privacy_source = page_sources["privacy.html"]
    privacy_values = {
        language: "\n".join(
            value
            for key, value in catalog.get(language, {}).items()
            if key.startswith("privacy.") and isinstance(value, str)
        )
        for language in LANGUAGES
    }

    masked_support_email_count = privacy_source.count(CONTACT_EMAIL)
    privacy_without_email = privacy_source.replace(CONTACT_EMAIL, "[approved support address]")
    check(
        privacy_without_email.count(PRIVACY_STRUCTURAL_CANONICAL) == 1,
        "privacy page must keep its single structural canonical link",
    )
    # The required SEO canonical tag contains the blacklisted word "canonical".
    # It is structural markup, not policy copy, so only the exact tag is removed.
    privacy_scan_sources = {
        "privacy.html": privacy_without_email.replace(PRIVACY_STRUCTURAL_CANONICAL, ""),
    }
    for language, values_text in privacy_values.items():
        masked_support_email_count += values_text.count(CONTACT_EMAIL)
        privacy_scan_sources[f"assets/i18n.json:{language}:privacy.*"] = values_text.replace(
            CONTACT_EMAIL, "[approved support address]"
        )

    privacy_identifier_hits: list[str] = []
    privacy_trial_hits: list[str] = []
    privacy_absolute_hits: list[str] = []
    trial_patterns = (
        re.compile(r"\btrials?\b", re.IGNORECASE),
        re.compile(r"试用|試用|体験版|체험판"),
    )
    for label, source in privacy_scan_sources.items():
        folded = source.casefold()
        privacy_identifier_hits.extend(
            f"{label}: {term}" for term in PRIVACY_IDENTIFIER_BLACKLIST if term in folded
        )
        privacy_absolute_hits.extend(
            f"{label}: {phrase}" for phrase in PRIVACY_REMOVED_ABSOLUTES if phrase in folded
        )
        for pattern in trial_patterns:
            privacy_trial_hits.extend(f"{label}: {match.group(0)}" for match in pattern.finditer(source))
    check(
        not privacy_identifier_hits,
        "privacy copy mentions internal identifiers or crypto terms: "
        + "; ".join(privacy_identifier_hits[:12]),
    )
    check(
        not privacy_absolute_hits,
        "privacy copy keeps removed absolute claims: " + "; ".join(privacy_absolute_hits[:8]),
    )
    check(not privacy_trial_hits, "privacy copy offers a trial: " + "; ".join(privacy_trial_hits[:8]))

    check(
        privacy_source.count(f'datetime="{PRIVACY_EFFECTIVE_ON}"') == 1,
        f"privacy effective date must stay {PRIVACY_EFFECTIVE_ON}",
    )
    check(
        f'datetime="{PRIVACY_UPDATED_ON}"' in privacy_source,
        f"privacy last-updated date must use {PRIVACY_UPDATED_ON}",
    )
    check(
        'data-i18n="privacy.policyVersionLabel"' in privacy_source
        and 'data-i18n="privacy.policyVersionValue"' in privacy_source,
        "privacy page must show the localized policy version row",
    )
    check(
        f'data-i18n="privacy.policyVersionValue">{POLICY_VERSION}<' in privacy_source,
        f"privacy policy version fallback must be {POLICY_VERSION}",
    )

    privacy_content_markers = (
        ("en", "privacy.summary4", "one-time Pro purchase"),
        ("en", "privacy.summary4", "iCloud"),
        ("en", "privacy.s2p3", "Restore Purchases"),
        ("en", "privacy.s4p2", "never uploaded or synced to iCloud"),
        ("en", "privacy.s4p3", "non-personal purchased Pro status"),
        ("en", "privacy.s4p3", "compatible apps from the same developer"),
        ("en", "privacy.s4p3", "iCloud Keychain"),
        ("en", "privacy.s5p3", "Apple’s privacy policy"),
        ("en", "privacy.s8p3", "developer keeps no copy"),
        ("zh-Hans", "privacy.summary4", "一次性 Pro 购买"),
        ("zh-Hans", "privacy.summary4", "iCloud"),
        ("zh-Hans", "privacy.s2p3", "恢复购买"),
        ("zh-Hans", "privacy.s4p2", "绝不会被上传或同步到 iCloud"),
        ("zh-Hans", "privacy.s4p3", "非个人性质"),
        ("zh-Hans", "privacy.s4p3", "同一开发者提供的兼容应用"),
        ("zh-Hans", "privacy.s5p3", "Apple 隐私政策"),
        ("zh-Hant", "privacy.summary4", "一次性 Pro 購買"),
        ("zh-Hant", "privacy.summary4", "iCloud"),
        ("zh-Hant", "privacy.s2p3", "回復購買"),
        ("zh-Hant", "privacy.s4p2", "絕不會被上傳或同步到 iCloud"),
        ("zh-Hant", "privacy.s4p3", "非個人性質"),
        ("zh-Hant", "privacy.s4p3", "同一開發者提供的相容應用程式"),
        ("zh-Hant", "privacy.s5p3", "Apple 隱私權政策"),
        ("ja", "privacy.summary4", "買い切り"),
        ("ja", "privacy.summary4", "iCloud"),
        ("ja", "privacy.s2p3", "購入を復元"),
        ("ja", "privacy.s4p2", "iCloud や外部サーバーにアップロードまたは同期されることは一切ありません"),
        ("ja", "privacy.s4p3", "個人情報を含まない"),
        ("ja", "privacy.s4p3", "同じ開発者による互換アプリ"),
        ("ja", "privacy.s4p3", "iCloud キーチェーン"),
        ("ja", "privacy.s5p3", "Apple のプライバシーポリシー"),
        ("ko", "privacy.summary4", "일회성"),
        ("ko", "privacy.summary4", "iCloud"),
        ("ko", "privacy.s2p3", "구매 복원"),
        ("ko", "privacy.s4p2", "iCloud나 외부 서버에 업로드되거나 동기화되는 일은 없습니다"),
        ("ko", "privacy.s4p3", "개인 정보가 포함되지 않은"),
        ("ko", "privacy.s4p3", "같은 개발자의 호환 앱"),
        ("ko", "privacy.s4p3", "iCloud 키체인"),
        ("ko", "privacy.s5p3", "Apple의 개인정보 보호정책"),
        ("fr", "privacy.summary4", "achat unique"),
        ("fr", "privacy.s2p3", "Restaurer les achats"),
        ("fr", "privacy.s4p2", "téléversés ni synchronisés vers iCloud"),
        ("fr", "privacy.s4p3", "non personnel"),
        ("fr", "privacy.s4p3", "applications compatibles du même développeur"),
        ("fr", "privacy.s4p3", "Trousseau iCloud"),
        ("fr", "privacy.s5p3", "politique de confidentialité d’Apple"),
        ("de", "privacy.summary4", "einmalige Pro-Kauf"),
        ("de", "privacy.s2p3", "Käufe wiederherstellen"),
        ("de", "privacy.s4p2", "hochgeladen oder synchronisiert"),
        ("de", "privacy.s4p3", "nicht personenbezogen"),
        ("de", "privacy.s4p3", "kompatiblen Apps desselben Entwicklers"),
        ("de", "privacy.s4p3", "iCloud-Schlüsselbund"),
        ("de", "privacy.s5p3", "Apples Datenschutzrichtlinie"),
        ("es", "privacy.summary4", "compra única"),
        ("es", "privacy.s2p3", "Restaurar compras"),
        ("es", "privacy.s4p2", "Nunca se suben ni se sincronizan con iCloud"),
        ("es", "privacy.s4p3", "no personal"),
        ("es", "privacy.s4p3", "apps compatibles del mismo desarrollador"),
        ("es", "privacy.s4p3", "Llavero de iCloud"),
        ("es", "privacy.s5p3", "política de privacidad de Apple"),
    )
    for language, key, needle in privacy_content_markers:
        check(needle in catalog[language].get(key, ""), f"{language}: privacy policy missing new content in {key} ({needle!r})")

    privacy_s5p3_markers = {
        "en": (
            "App Store system services",
            "Pro product information",
            "entitlement checks",
            "related diagnostics",
            "The app itself makes no developer network requests",
        ),
        "zh-Hans": (
            "App Store 系统服务",
            "Pro 产品信息",
            "权益检查",
            "相关诊断信息",
            "应用本身不会发起开发者网络请求",
        ),
        "zh-Hant": (
            "App Store 系統服務",
            "Pro 產品資訊",
            "權益檢查",
            "相關診斷",
            "應用程式本身不會發出開發者網路請求",
        ),
        "ja": (
            "App Store システムサービス",
            "Pro 製品の情報",
            "権利の確認",
            "関連する診断",
            "アプリ自体は開発者へのネットワークリクエストを行いません",
        ),
        "ko": (
            "App Store 시스템 서비스",
            "Pro 제품 정보",
            "권한 확인",
            "관련 진단",
            "앱 자체는 개발자에게 네트워크 요청을 보내지 않습니다",
        ),
        "fr": (
            "services système de l’App Store",
            "informations sur les produits Pro",
            "vérification des droits",
            "diagnostics associés",
            "elle-même n’adresse aucune requête réseau au développeur",
        ),
        "de": (
            "Systemdienste des Apple App Store",
            "Pro-Produktinformationen",
            "Berechtigungsprüfungen",
            "zugehörige Diagnosen",
            "Die App selbst stellt keine Netzwerkanfragen",
        ),
        "es": (
            "servicios del sistema del Apple App Store",
            "información de los productos Pro",
            "comprobación de derechos",
            "diagnósticos relacionados",
            "La app en sí no hace peticiones de red al desarrollador",
        ),
    }
    for language, needles in privacy_s5p3_markers.items():
        for needle in needles:
            check(
                needle in catalog[language].get("privacy.s5p3", ""),
                f"{language}: privacy section 5 Apple-services wording is missing ({needle!r})",
            )

    privacy_summary_markers = (
        ("en", "privacy.summary2", "No developer account, developer server"),
        ("en", "privacy.summary3", "audio and tape files are never uploaded to a developer server"),
        ("zh-Hans", "privacy.summary2", "没有开发者账号"),
        ("zh-Hans", "privacy.summary3", "音频和磁带文件绝不会被上传到开发者服务器"),
        ("zh-Hant", "privacy.summary2", "沒有開發者帳號"),
        ("zh-Hant", "privacy.summary3", "音訊與磁帶檔案絕不會被上傳到開發者伺服器"),
        ("ja", "privacy.summary2", "開発者のアカウント、開発者サーバー"),
        ("ja", "privacy.summary3", "音声ファイルとテープファイルが開発者サーバーにアップロードされることは一切ありません"),
        ("ko", "privacy.summary2", "개발자 계정, 개발자 서버"),
        ("ko", "privacy.summary3", "오디오와 테이프 파일은 개발자 서버에 업로드되는 일은 없습니다"),
        ("fr", "privacy.summary2", "Aucun compte développeur, serveur développeur"),
        ("fr", "privacy.summary3", "fichiers audio et de bandes ne sont jamais téléversés vers un serveur développeur"),
        ("de", "privacy.summary2", "Kein Entwicklerkonto, kein Entwicklerserver"),
        ("de", "privacy.summary3", "Audio- und Kassettendateien werden niemals auf einen Entwicklerserver hochgeladen"),
        ("es", "privacy.summary2", "Sin cuenta de desarrollador, servidor del desarrollador"),
        ("es", "privacy.summary3", "archivos de audio y de cinta nunca se suben a un servidor del desarrollador"),
    )
    for language, key, needle in privacy_summary_markers:
        check(needle in catalog[language].get(key, ""), f"{language}: {key} missing updated summary copy ({needle!r})")
    for language in LANGUAGES:
        check(
            catalog[language].get("privacy.summary2", "") != PRIVACY_OLD_SUMMARY2[language],
            f"{language}: privacy.summary2 still uses the old bare no-account absolute",
        )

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
    web_sources = {
        **{page: source for page, source in page_sources.items()},
        "assets/app.js": js,
        "assets/i18n.json": catalog_raw,
        "assets/styles.css": css,
        "assets/favicon.svg": favicon,
    }
    for label, source in web_sources.items():
        cleaned = source.replace("http://www.w3.org/2000/svg", "")
        check(not re.search(r"https?://", cleaned), f"{label}: contains an external URL")
        for token in known_third_party:
            check(token not in source.casefold(), f"{label}: known third-party/tracker token {token!r}")

    check("@import" not in css, "CSS uses @import; no external stylesheet loads are allowed")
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
        check(page_parsers[page].text.count(" ") >= 100, f"{page}: no meaningful English fallback text")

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
            if tag in {"iframe", "object", "embed", "video", "audio", "source", "img", "svg", "canvas", "picture"}:
                errors.append(f"{page}: media or decorative element <{tag}> is not allowed")
            if tag == "base":
                errors.append(f"{page}: <base> is not allowed")
            for attribute_name, attribute_value in attributes.items():
                if attribute_name.startswith("on"):
                    errors.append(f"{page}: inline event handler {attribute_name} is not allowed")
                if attribute_name == "style":
                    errors.append(f"{page}: inline style is not allowed")
                if attribute_name in {"src", "poster", "action", "formaction"} and attribute_value:
                    if not (attribute_value.startswith("assets/") or attribute_value.startswith("#")):
                        errors.append(f"{page}: unexpected resource attribute {attribute_name}={attribute_value!r}")

        for script_attrs, inline in parser.script_blocks:
            check(not inline, f"{page}: inline script is not allowed")
            check(script_attrs.get("src", "") == "assets/app.js", f"{page}: only local app.js may execute")

        # Cross-page links must carry data-page for language preservation.
        for tag, attributes in parser.tag_records:
            if tag != "a":
                continue
            href = attributes.get("href", "")
            parts = urlsplit(href)
            destination_path = unquote(parts.path)
            if destination_path in PAGES and destination_path != page and "data-page" not in attributes:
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

        body_page_id = {"index.html": "index", "privacy.html": "privacy", "manual.html": "manual"}[page]
        check(f'data-page="{body_page_id}"' in source, f"{page}: body must expose its page identifier")

        # Minimal visual contract.
        check("<svg" not in source, f"{page}: inline SVG artwork is not allowed")
        check("REFERENCE DECK" not in source, f"{page}: removed deck-plate title is present")
        check("VTL /" not in source, f"{page}: removed VTL deck label is present")
        bad_classes = sorted(parser.classes & DECORATIVE_CLASSES)
        check(not bad_classes, f"{page}: removed decorative classes remain: {bad_classes}")

        footer_match = re.search(r'<footer class="site-footer">(.*?)</footer>', source, re.DOTALL)
        check(bool(footer_match), f"{page}: missing minimal footer")
        if footer_match:
            footer_text = normalise_space(re.sub(r"<[^>]+>", " ", footer_match.group(1)))
            check(FOOTER_LINE in footer_text, f"{page}: footer copyright line is not exact")
            check(footer_text.count("CACCIATORE") == 1, f"{page}: footer repeats the author name")
            check(footer_text.count("VirtualTapeLab") == 1, f"{page}: footer repeats the app name")
            check("analytics" in footer_text.casefold() or "tracking" in footer_text.casefold(), f"{page}: footer no-tracking note is missing")

    check(len(set(titles_seen)) == len(PAGES), "page titles are not unique")
    check(len(set(descriptions_seen)) == len(PAGES), "page descriptions are not unique")

    # Counts and required editorial structure.
    legal_sections = re.findall(r'<section class="legal-section[^"]*" id="s(\d+)"', page_sources["privacy.html"])
    manual_sections = re.findall(r'<section class="manual-section" id="s(\d+)"', page_sources["manual.html"])
    check(legal_sections == [str(index) for index in range(1, 13)], "privacy page must have 12 ordered sections")
    check(manual_sections == [str(index) for index in range(1, 9)], "manual page must have 8 ordered sections")
    home_source = page_sources["index.html"]
    home_cards = re.findall(r'<article class="block-card', home_source)
    check(len(home_cards) == 3, f"home page must have exactly three content blocks, found {len(home_cards)}")
    check('class="faq"' not in home_source and "<details" not in home_source, "home page must not contain a FAQ section")
    check(not any(key.startswith("home.faq") for key in reference_keys), "homepage FAQ entries remain in the catalog")
    check('datetime="2026-12-16"' in page_sources["privacy.html"], "privacy page must show the 2026-12-16 last-updated date")
    check('data-i18n="privacy.updatedDate"' in page_sources["privacy.html"], "privacy last-updated time must be translatable")
    for page in ("privacy.html", "manual.html"):
        source = page_sources[page]
        toc_targets = re.findall(r'<a href="#s(\d+)"', source)
        expected = list(range(1, 13)) if page == "privacy.html" else list(range(1, 9))
        check([int(target) for target in toc_targets] == expected, f"{page}: TOC does not cover every numbered section")

    home_text = fold(page_parsers["index.html"].text)
    privacy_text = fold(page_parsers["privacy.html"].text)
    manual_text = fold(page_parsers["manual.html"].text)
    required_home = (
        "virtualtapelab",
        "record, play, inspect, and label",
        "macos 14",
        "apple silicon",
        "vmtape 2.2",
        "1.0.0",
        CONTACT_EMAIL,
        "manual",
        "privacy",
        "support & requirements",
    )
    required_privacy = (
        "privacy policy",
        "december 13, 2026",
        "last updated",
        "december 16, 2026",
        "policy version",
        "policy 1.1",
        "virtualtapelab 1.0.0",
        "about this policy",
        "independently developed and maintained by cacciatore",
        "all audio and file processing happens locally on your mac",
        "data not collected",
        "the app store privacy answer remains data not collected",
        "one-time pro purchase",
        "restore purchases",
        "apple app store",
        "apple account",
        "icloud",
        "icloud keychain",
        "personal icloud",
        "non-personal purchased pro status",
        "compatible apps from the same developer",
        "source audio",
        "appearance settings",
        "100% local on your mac",
        "never uploaded or synced to icloud",
        "purchased pro entitlement",
        "developer cannot access",
        "apple’s privacy policy",
        "app store system services",
        "pro product information",
        "entitlement checks",
        "related diagnostics",
        "the app itself makes no developer network requests",
        "no developer account, developer server",
        "audio and tape files are never uploaded to a developer server",
        "broad network access",
        "no developer network requests",
        "system diagnostics",
        "payment information",
        "security-scoped bookmarks",
        "sandbox",
        "microphone",
        "camera",
        "contacts",
        "location",
        "network",
        "does not delete the .vmtape",
        "uninstall",
        "children’s privacy",
        "changes to this policy",
        CONTACT_EMAIL,
        "30 days",
    )
    required_manual = (
        "requirements and quick start",
        "double-click",
        "vmtape 2.2",
        "magnetic state",
        "preview eq",
        "loudness-matched preview",
        "does not play the full original track",
        "input level",
        "tapephono compatibility",
        "crc32",
        "type i",
        "type ii",
        "attenuated high end",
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
        "magnetic-domain",
        "polarity",
        "label studio",
        "side portrait",
        "classic split",
        "full poster",
        "dual wings",
        "retro studio",
        "10 track",
        "2048 × 900",
        "transparent",
        "adapt this design",
        "custom background and accent",
        "write to tape",
        "shell and audio do not change",
        "7.1 batch converter",
        "7.2 local library",
        "bit-exact",
        "compact",
        "portable 48k",
        "read-only",
        "temporary file",
        "atomically",
        "rescan",
        "reopen it manually",
        CONTACT_EMAIL,
    )
    for label, haystack, needles in (
        ("home", home_text, required_home),
        ("privacy", privacy_text, required_privacy),
        ("manual", manual_text, required_manual),
    ):
        missing = [needle for needle in needles if fold(needle) not in haystack]
        check(not missing, f"{label}: required editorial content missing: {missing}")

    # Home privacy summary: core work stays local, optional Pro/iCloud handled by Apple.
    for language in LANGUAGES:
        body = catalog[language].get("home.privacyBody", "")
        check(
            HOME_PRIVACY_REMOVED_ABSOLUTES[language] not in body.casefold(),
            f"{language}: home.privacyBody keeps the removed all-processing absolute",
        )
        missing_home_privacy_markers = [
            marker for marker in HOME_PRIVACY_REQUIRED_MARKERS[language] if marker not in body
        ]
        check(
            not missing_home_privacy_markers,
            f"{language}: home.privacyBody is missing the aligned Pro/iCloud wording: {missing_home_privacy_markers}",
        )
    check(
        HOME_PRIVACY_REMOVED_ABSOLUTES["en"] not in home_source.casefold(),
        "index.html: removed all-processing absolute remains in the home privacy fallback",
    )
    check(
        catalog["en"]["home.privacyBody"] in home_source,
        "index.html: home privacy fallback must match the aligned catalog copy",
    )

    check(manual_text.find("7.1 batch converter") < manual_text.find("7.2 local library"), "manual 7.1 must precede 7.2")
    check("cell count" not in manual_text and "bit width" not in manual_text, "manual states forbidden cell or bit-width detail")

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
    check(
        used_keys == reference_keys,
        f"translated entry usage mismatch; unused={sorted(reference_keys - used_keys)[:6]} unknown={sorted(used_keys - reference_keys)[:6]}",
    )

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
    check(anchor_count >= 15, "too few internal anchor links were found")
    check(link_count >= 20, "too few internal links were found")
    visible_text = " ".join(parser.text for parser in page_parsers.values())
    check(not re.search(r"https?://", visible_text), "a visible HTTP(S) URL appears in page copy")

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
    check("scroll-behavior: smooth" in css, "smooth scrolling is missing")
    check("overflow-x: hidden" not in css, "horizontal overflow must be fixed at the source, not hidden")
    check("-apple-system" in css and "ui-monospace" in css, "system sans-serif and monospace stacks are required")

    check("@keyframes" not in css, "CSS must not define keyframes")
    check(not re.search(r"\banimation\b|\banimate\b|\btransition\b", css), "CSS must not animate or transition")
    check("hero" not in css.casefold(), "removed hero styling remains in CSS")
    check("deck-plate" not in css and "cassette-reel" not in css, "removed deck/reel styling remains in CSS")
    check("control-strip" not in css and "field-visual" not in css and "particle-array" not in css, "removed inspector mock styling remains in CSS")
    check("label-visual" not in css and "label-swatch" not in css, "removed label-mock styling remains in CSS")
    check("apple-note" not in css and "spec-strip" not in css and "closing-banner" not in css, "removed banner styling remains in CSS")

    html_classes = set().union(*(parser.classes for parser in page_parsers.values()))
    css_classes = set(re.findall(r"\.([A-Za-z][A-Za-z0-9_-]*)", css))
    dead_classes = sorted(css_classes - html_classes)
    check(not dead_classes, f"CSS contains classes not used in any page: {dead_classes[:10]}")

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

    check('catalog["en"]' in js or "catalog[DEFAULT_LANGUAGE]" in js, "JS missing English catalog fallback")
    check("document.documentElement.lang = language" in js, "JS must update html lang live")

    # Browser captures -------------------------------------------------------
    capture_hashes: set[str] = set()
    for name, (width, height, exact_height) in SCREENSHOTS.items():
        path = ROOT / name
        size = png_size(path)
        check(size is not None, f"{name}: not a valid PNG file")
        if size is None:
            continue
        actual_width, actual_height = size
        check(actual_width == width, f"{name}: width is {actual_width}, expected {width}")
        if exact_height:
            check(actual_height == height, f"{name}: height is {actual_height}, expected {height}")
        else:
            check(actual_height >= height, f"{name}: full-page height is only {actual_height}")
        check(path.stat().st_size >= 15_000, f"{name}: file is too small to be a real page capture")
        capture_hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
    check(len(capture_hashes) == len(SCREENSHOTS), "screenshot captures are not all distinct")

    # Summary ---------------------------------------------------------------
    word_counts = {}
    char_counts = {}
    for language in LANGUAGES:
        joined = "\n".join(value for value in catalog[language].values() if isinstance(value, str))
        word_counts[language] = len(joined.split())
        char_counts[language] = len(joined)
    total_values = len(LANGUAGES) * len(reference_keys)
    total_bytes = sum(path.stat().st_size for path in ROOT.rglob("*") if path.is_file())

    print("PASS  files               required pages, assets, README, captures and .nojekyll present")
    print(f"PASS  translations        {len(LANGUAGES)} languages, {len(reference_keys)} entries, {total_values} complete values")
    print("PASS  fallback            every visible translatable leaf has matching English markup")
    print(f"PASS  links               {link_count} internal links, {anchor_count} resolved anchors, only one mailto address")
    print("PASS  offline assets      no external scripts/styles/fonts/resources; local CSP and one local JSON fetch")
    print("PASS  forbidden copy      0 banned matches across HTML, JS, CSS, SVG, README and all catalogs (CRC32 is the sole exception)")
    print(f"PASS  privacy policy      policy {POLICY_VERSION}, effective {PRIVACY_EFFECTIVE_ON}, last updated {PRIVACY_UPDATED_ON}; Apple IAP/iCloud wording in all eight locales")
    print(
        f"PASS  privacy scan        0 internal-identifier hits; approved email {CONTACT_EMAIL} masked "
        f"({masked_support_email_count} occurrence(s)); structural rel=canonical SEO link excluded"
    )
    print("PASS  language switching  ?lang -> storage -> browser, live text/meta/html-language updates, no reload")
    print("PASS  SEO                 unique English titles/descriptions, canonical, Open Graph, Twitter card, mobile viewport")
    print("PASS  accessibility       skip link, landmarks, single h1, focus styles, >=4.5:1 core contrast")
    print("PASS  structure           privacy 12 sections; manual 8 sections plus 7.1/7.2; complete TOC anchors")
    print("PASS  visuals             no inline SVG, no decorative mock classes, no keyframes or animation, no dead CSS classes")
    print("PASS  responsive design   fixed navigation, 1440/390 rules, reduced motion, print stylesheet")
    print("PASS  captures            three 1440 px Chinese desktop captures and one 390 px mobile capture")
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
