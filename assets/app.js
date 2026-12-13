/* VirtualTapeLab static documentation
   Language selection is local and client-side. No third-party code. */

(function () {
  "use strict";

  var SUPPORTED_LANGUAGES = ["en", "zh-Hans", "zh-Hant", "ja", "ko", "fr", "de", "es"];
  var DEFAULT_LANGUAGE = "en";
  var STORAGE_KEY = "vtl.legal.language";
  var PAGE = document.body.getAttribute("data-page") || "index";
  var OPEN_GRAPH_LOCALES = {
    en: "en_US",
    "zh-Hans": "zh_CN",
    "zh-Hant": "zh_TW",
    ja: "ja_JP",
    ko: "ko_KR",
    fr: "fr_FR",
    de: "de_DE",
    es: "es_ES"
  };

  var select = document.getElementById("language-select");
  var catalog = null;
  var currentLanguage = DEFAULT_LANGUAGE;
  var queryHadLanguage = false;
  var languageWasChosen = false;

  function canonicalLanguage(value) {
    if (typeof value !== "string") {
      return null;
    }

    var tag = value.trim().replace(/_/g, "-").toLowerCase();
    if (!tag) {
      return null;
    }

    for (var index = 0; index < SUPPORTED_LANGUAGES.length; index += 1) {
      if (SUPPORTED_LANGUAGES[index].toLowerCase() === tag) {
        return SUPPORTED_LANGUAGES[index];
      }
    }

    if (/^en(?:-|$)/.test(tag)) return "en";
    if (/^fr(?:-|$)/.test(tag)) return "fr";
    if (/^de(?:-|$)/.test(tag)) return "de";
    if (/^es(?:-|$)/.test(tag)) return "es";
    if (/^ja(?:-|$)/.test(tag)) return "ja";
    if (/^ko(?:-|$)/.test(tag)) return "ko";

    if (/^zh(?:-|$)/.test(tag)) {
      if (/(?:hant|tw|hk|mo)/.test(tag)) return "zh-Hant";
      if (/(?:hans|cn|sg|my)/.test(tag)) return "zh-Hans";
      return "zh-Hans";
    }

    return null;
  }

  function readStoredLanguage() {
    try {
      return canonicalLanguage(window.localStorage.getItem(STORAGE_KEY));
    } catch (error) {
      return null;
    }
  }

  function storeLanguage(language) {
    try {
      window.localStorage.setItem(STORAGE_KEY, language);
    } catch (error) {
      /* Storage can be unavailable in privacy modes. The page still works. */
    }
  }

  function preferredBrowserLanguage() {
    var candidates = [];
    if (window.navigator.languages && window.navigator.languages.length) {
      candidates = Array.prototype.slice.call(window.navigator.languages);
    } else if (window.navigator.language) {
      candidates = [window.navigator.language];
    }

    for (var index = 0; index < candidates.length; index += 1) {
      var match = canonicalLanguage(candidates[index]);
      if (match) return match;
    }
    return null;
  }

  function resolveInitialLanguage() {
    var parameters = new URLSearchParams(window.location.search);
    var queryValue = parameters.get("lang");
    queryHadLanguage = queryValue !== null;

    var queryLanguage = canonicalLanguage(queryValue);
    if (queryLanguage) {
      languageWasChosen = true;
      return queryLanguage;
    }

    var storedLanguage = readStoredLanguage();
    if (storedLanguage) {
      return storedLanguage;
    }

    var browserLanguage = preferredBrowserLanguage();
    if (browserLanguage) {
      return browserLanguage;
    }

    return DEFAULT_LANGUAGE;
  }

  function getString(key) {
    if (catalog && catalog[currentLanguage] && catalog[currentLanguage][key]) {
      return catalog[currentLanguage][key];
    }
    if (catalog && catalog[DEFAULT_LANGUAGE] && catalog[DEFAULT_LANGUAGE][key]) {
      return catalog[DEFAULT_LANGUAGE][key];
    }
    return "";
  }

  function setMetaContent(selector, value) {
    if (!value) return;
    var nodes = document.querySelectorAll(selector);
    for (var index = 0; index < nodes.length; index += 1) {
      nodes[index].setAttribute("content", value);
    }
  }

  function updateMetadata() {
    var metaBase = PAGE === "index" ? "home" : PAGE;
    var title = getString(metaBase + ".meta.title");
    var description = getString(metaBase + ".meta.description");

    if (title) {
      document.title = title;
      setMetaContent('meta[property="og:title"]', title);
      setMetaContent('meta[name="twitter:title"]', title);
    }
    if (description) {
      setMetaContent('meta[name="description"]', description);
      setMetaContent('meta[property="og:description"]', description);
      setMetaContent('meta[name="twitter:description"]', description);
    }
    setMetaContent('meta[property="og:locale"]', OPEN_GRAPH_LOCALES[currentLanguage] || "en_US");
  }

  function applyTranslations() {
    var textNodes = document.querySelectorAll("[data-i18n]");
    for (var index = 0; index < textNodes.length; index += 1) {
      var node = textNodes[index];
      var translated = getString(node.getAttribute("data-i18n"));
      if (translated) {
        node.textContent = translated;
      }
    }

    var ariaNodes = document.querySelectorAll("[data-i18n-aria]");
    for (var ariaIndex = 0; ariaIndex < ariaNodes.length; ariaIndex += 1) {
      var ariaNode = ariaNodes[ariaIndex];
      var ariaLabel = getString(ariaNode.getAttribute("data-i18n-aria"));
      if (ariaLabel) {
        ariaNode.setAttribute("aria-label", ariaLabel);
      }
    }

    if (select) {
      select.value = currentLanguage;
    }
    updateMetadata();
    updatePageLinks();
  }

  function shouldCarryLanguage() {
    return currentLanguage !== DEFAULT_LANGUAGE || queryHadLanguage || languageWasChosen;
  }

  function updatePageLinks() {
    var links = document.querySelectorAll("a[data-page]");
    var carryLanguage = shouldCarryLanguage();

    for (var index = 0; index < links.length; index += 1) {
      var link = links[index];
      var destination = link.getAttribute("data-page");
      var hash = link.getAttribute("data-hash");
      if (!destination) continue;

      var nextHref = destination;
      if (carryLanguage) {
        nextHref += "?lang=" + encodeURIComponent(currentLanguage);
      }
      if (hash) {
        nextHref += "#" + encodeURIComponent(hash);
      }
      link.setAttribute("href", nextHref);
    }
  }

  function setLanguage(language) {
    if (SUPPORTED_LANGUAGES.indexOf(language) === -1) return;
    currentLanguage = language;
    document.documentElement.lang = language;
    document.documentElement.setAttribute("data-language", language);
    if (catalog) applyTranslations();
  }

  function commitChoice(language) {
    if (SUPPORTED_LANGUAGES.indexOf(language) === -1) return;

    currentLanguage = language;
    languageWasChosen = true;
    storeLanguage(language);

    var nextUrl = new URL(window.location.href);
    nextUrl.searchParams.set("lang", language);
    window.history.replaceState(null, "", nextUrl);

    setLanguage(language);
  }

  function bindLanguagePicker() {
    if (!select) return;

    select.addEventListener("change", function () {
      var nextLanguage = canonicalLanguage(select.value);
      if (!nextLanguage) {
        select.value = currentLanguage;
        return;
      }
      commitChoice(nextLanguage);
    });
  }

  async function loadCatalog() {
    try {
      var response = await window.fetch("assets/i18n.json", {
        cache: "no-cache",
        credentials: "same-origin"
      });
      if (!response.ok) {
        throw new Error("The local language catalog could not be loaded.");
      }
      var parsed = await response.json();
      if (!parsed || !parsed[DEFAULT_LANGUAGE]) {
        throw new Error("The local language catalog is incomplete.");
      }
      catalog = parsed;
      return true;
    } catch (error) {
      /* Keep the full English markup already in the page. */
      return false;
    }
  }

  async function start() {
    currentLanguage = resolveInitialLanguage();
    document.documentElement.lang = currentLanguage;
    document.documentElement.setAttribute("data-language", currentLanguage);
    if (select) select.value = currentLanguage;
    bindLanguagePicker();

    var loaded = await loadCatalog();
    if (!loaded) {
      currentLanguage = DEFAULT_LANGUAGE;
      document.documentElement.lang = DEFAULT_LANGUAGE;
      document.documentElement.setAttribute("data-language", DEFAULT_LANGUAGE);
      if (select) select.value = DEFAULT_LANGUAGE;
      updatePageLinks();
      return;
    }

    setLanguage(currentLanguage);
  }

  start();
})();
