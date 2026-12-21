window.APP_I18N = {
 "Cybersecurity Leader · CISO · Builder": "Cybersecurity-leider · CISO · Bouwer",
 "Seasoned cybersecurity expert turning security strategy into working tools.": "Ervaren cybersecurity-expert die beveiligingsstrategie omzet in werkende tools.",
 "I lead complex security operations and transformations on an international scale, bridging deep technical execution with executive-level strategy. Alongside that work I build and maintain open-source security tools, several of which you can try right here in your browser.": "Ik leid complexe beveiligingsoperaties en transformaties op internationale schaal en overbrug diepgaande technische uitvoering met strategie op directieniveau. Daarnaast bouw en onderhoud ik open-source beveiligingstools; verschillende kun je direct in je browser proberen.",
 "Live Projects & Tools": "Live projecten & tools",
 "Open source, tested and deployed - click through to try each one.": "Open source, getest en gedeployed - klik door om ze te proberen.",
 "Live demo": "Live demo",
 "Code": "Code",
 "Docs": "Documentatie",
 "View repository": "Bekijk repository",
 "All repositories": "Alle repositories",
 "Background & Expertise": "Achtergrond & expertise",
 "Experience": "Ervaring",
 "Experience with leading companies, such as Verizon and Accenture": "Ervaring bij toonaangevende bedrijven zoals Verizon en Accenture",
 "Specializes in operational cybersecurity for large organizations": "Gespecialiseerd in operationele cybersecurity voor grote organisaties",
 "Bridges deep technical execution with executive-level security strategy": "Verbindt diepgaande technische uitvoering met beveiligingsstrategie op directieniveau",
 "Passionate about mentoring and training the next generation of cybersecurity specialists": "Gepassioneerd over het coachen en opleiden van de volgende generatie cybersecurityspecialisten",
 "Utilizes industry standards like ISO, NIST and CIS Controls for best practices": "Gebruikt industriestandaarden zoals ISO, NIST en CIS Controls voor best practices",
 "Accolades & Activities": "Prijzen & activiteiten",
 "Named one of the 50 most talented young leaders in the Netherlands by MT Magazine": "Uitgeroepen tot een van de 50 meest getalenteerde jonge leiders van Nederland door MT Magazine",
 "Received the Goudhaantje Award in 2019": "Ontving de Goudhaantje Award in 2019",
 "Actively participates in OSINT tasks for continuous learning and professional growth": "Doet actief mee aan OSINT-taken voor continu leren en professionele groei",
 "Builds and maintains open-source security tools and hands-on labs": "Bouwt en onderhoudt open-source beveiligingstools en hands-on labs",
 "Geography": "Geografie",
 "Benelux, Middle-East & Nordics (Belgium, Netherlands, Luxembourg, Denmark, Norway, Sweden, Finland, Egypt, Monaco, Vatican City)": "Benelux, Midden-Oosten & Noord-Europa (België, Nederland, Luxemburg, Denemarken, Noorwegen, Zweden, Finland, Egypte, Monaco, Vaticaanstad)",
 "Active security clearance": "Actieve veiligheidsmachtiging",
 "Download CV": "Download cv",
 "Case studies": "Casestudies",
 "How I built the flagship tools - architecture, trade-offs and verification.": "Hoe ik de belangrijkste tools bouwde - architectuur, afwegingen en verificatie.",
 "Live status": "Live status",
 "Health of all 24 public repositories, refreshed daily from GitHub Actions.": "Status van alle 24 openbare repositories, dagelijks bijgewerkt via GitHub Actions.",
 "Read case study": "Lees casestudy",
 "Repository health is loading...": "Repositorystatus wordt geladen...",
 "Refresh": "Vernieuwen",
 "Privacy-Friendly": "Privacyvriendelijk",
 "Security Tooling & Packages": "Beveiligingstools & pakketten",
 "Blue-team, DFIR and agent-security tools - CLI, desktop and MCP, shipped with tests, releases and packages.": "Blue-team-, DFIR- en agent-beveiligingstools - CLI, desktop en MCP, geleverd met tests, releases en pakketten.",
 "Public repositories": "Openbare repositories",
 "PyPI & npm packages": "PyPI- & npm-pakketten",
 "Live browser apps & demos": "Live browser-apps & demo's",
 "OSINT tools catalogued": "OSINT-tools gecatalogiseerd",
 "Awesome Cyber Skills": "Awesome Cyber Skills",
 "Release": "Release",
 "Releases": "Releases",
 "All 24 repositories": "Alle 24 repositories"
};
(function () {
  "use strict";
  var dict = window.APP_I18N || {};
  var lang = "en";
  try { lang = localStorage.getItem("app-lang") || "en"; } catch (e) { lang = "en"; }
  if (lang !== "nl") lang = "en";
  var meta = typeof WeakMap !== "undefined" ? new WeakMap() : null;

  function translateTextNode(node) {
    var current = node.nodeValue;
    var original = meta ? (meta.get(node) || current) : current;
    if (meta && !meta.has(node)) meta.set(node, current);
    var trimmed = String(original).trim();
    if (!trimmed) return;
    var out = original;
    if (lang === "nl" && Object.prototype.hasOwnProperty.call(dict, trimmed)) {
      var idx = original.indexOf(trimmed);
      out = original.slice(0, idx) + dict[trimmed] + original.slice(idx + trimmed.length);
    }
    if (node.nodeValue !== out) node.nodeValue = out;
  }

  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { translateTextNode(root); return; }
    if (root.nodeType !== 1 && root.nodeType !== 11) return;
    if (root.nodeType === 1 && /^(SCRIPT|STYLE|NOSCRIPT)$/.test(root.tagName)) return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var n;
    while ((n = walker.nextNode())) translateTextNode(n);
    if (root.nodeType === 1) {
      var ph = root.getAttribute("placeholder");
      if (ph) {
        var key = root.getAttribute("data-i18n-ph") || ph;
        root.setAttribute("data-i18n-ph", key);
        var next = lang === "nl" && Object.prototype.hasOwnProperty.call(dict, key) ? dict[key] : key;
        if (root.placeholder !== next) root.placeholder = next;
      }
    }
  }

  function updateButton() {
    var btn = document.getElementById("lang-toggle");
    if (!btn) return;
    btn.textContent = lang === "nl" ? "EN" : "NL";
    btn.title = lang === "nl" ? "Switch to English" : "Schakel naar Nederlands";
    btn.setAttribute("aria-pressed", lang === "nl" ? "true" : "false");
  }

  function setLang(next) {
    lang = next === "nl" ? "nl" : "en";
    try { localStorage.setItem("app-lang", lang); } catch (e) { /* ignore */ }
    document.documentElement.lang = lang;
    updateButton();
    walk(document.body);
  }

  function addButton() {
    if (document.getElementById("lang-toggle")) return;
    var btn = document.createElement("button");
    btn.id = "lang-toggle";
    btn.type = "button";
    btn.setAttribute("aria-label", "Switch language / Wissel taal");
    btn.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:9999;padding:8px 12px;border-radius:999px;border:1px solid rgba(148,178,255,.4);background:#0f172a;color:#eef3ff;font:600 12px system-ui,sans-serif;cursor:pointer;box-shadow:0 6px 18px rgba(0,0,0,.35)";
    btn.addEventListener("click", function () { setLang(lang === "nl" ? "en" : "nl"); });
    document.body.appendChild(btn);
    updateButton();
  }

  function start() {
    addButton();
    document.documentElement.lang = lang;
    if (lang === "nl") walk(document.body);
    if (typeof MutationObserver !== "undefined") {
      var obs = new MutationObserver(function (muts) {
        if (lang !== "nl") return;
        muts.forEach(function (m) {
          if (m.type === "characterData") translateTextNode(m.target);
          m.addedNodes.forEach(function (n) { walk(n); });
        });
      });
      obs.observe(document.body, { childList: true, subtree: true, characterData: true });
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
