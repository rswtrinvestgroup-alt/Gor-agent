/**
 * Gor Landing Page Widget
 * Kullanım:
 *   <script src="https://YOUR-API-HOST/static/gor-widget.js"
 *           data-mode="hybrid"
 *           data-api-url="https://YOUR-API-HOST"
 *           data-campaign="roi_tr"
 *           data-lang="TR"></script>
 *
 * Modlar:
 *   telegram – sadece Telegram deep link butonu
 *   chat     – sayfa içi AI sohbet (API gerekir)
 *   hybrid   – sohbet + Telegram'a devam et (varsayılan)
 */
(function () {
  "use strict";

  var SCRIPT = document.currentScript;
  var MODE = (SCRIPT && SCRIPT.getAttribute("data-mode")) || "hybrid";
  var API_URL = (SCRIPT && SCRIPT.getAttribute("data-api-url")) || "";
  var CAMPAIGN = (SCRIPT && SCRIPT.getAttribute("data-campaign")) || "roi_analysis";
  var LANG = (SCRIPT && SCRIPT.getAttribute("data-lang")) || "TR";
  var BOT_USERNAME = "Gor_OffLife_kartvisit_bot";

  var TEXTS = {
    TR: {
      title: "Gor AI Danışman",
      subtitle: "ROI odaklı operasyonel analiz · 7/24",
      placeholder: "Darboğazınızı yazın...",
      send: "Gönder",
      welcome:
        "Merhaba! Wildberries/Ozon satıcıları ve B2B imalatçılar için operasyonel darboğaz analizi yapıyorum.\n\nSektörünüzü ve en büyük sürtünme noktanızı yazın.",
      telegram: "Telegram'da devam et →",
      cta: "Yapay Zeka ile ROI Analizi Başlat",
      loading: "Analiz ediliyor...",
      error: "Bağlantı hatası. Telegram üzerinden deneyin.",
    },
    EN: {
      title: "Gor AI Consultant",
      subtitle: "ROI-focused ops analysis · 24/7",
      placeholder: "Describe your bottleneck...",
      send: "Send",
      welcome:
        "Hello! I analyze operational bottlenecks for marketplace sellers and B2B manufacturers.\n\nTell me your sector and main friction point.",
      telegram: "Continue on Telegram →",
      cta: "Start AI ROI Analysis",
      loading: "Analyzing...",
      error: "Connection error. Try via Telegram.",
    },
    ES: {
      title: "Consultor IA Gor",
      subtitle: "Análisis ROI · 24/7",
      placeholder: "Describa su cuello de botella...",
      send: "Enviar",
      welcome: "¡Hola! Analizo cuellos de botella operativos. Indique su sector y punto de fricción.",
      telegram: "Continuar en Telegram →",
      cta: "Iniciar Análisis ROI con IA",
      loading: "Analizando...",
      error: "Error de conexión. Pruebe por Telegram.",
    },
    RU: {
      title: "ИИ-консультант Gor",
      subtitle: "ROI-анализ · 24/7",
      placeholder: "Опишите узкое место...",
      send: "Отправить",
      welcome: "Здравствуйте! Анализирую операционные узкие места. Укажите сектор и главную проблему.",
      telegram: "Продолжить в Telegram →",
      cta: "Начать ROI-анализ с ИИ",
      loading: "Анализ...",
      error: "Ошибка соединения. Попробуйте Telegram.",
    },
    HY: {
      title: "Gor AI Խորհրդատու",
      subtitle: "ROI վերլուծություն · 24/7",
      placeholder: "Նկարագրեք բարդությունը...",
      send: "Ուղարկել",
      welcome: "Բարև! Վերլուծում եմ օպերացիոն բարդությունները: Նշեք ձեր ոլորտը:",
      telegram: "Շարունակել Telegram-ում →",
      cta: "Սկսել AI ROI Վերլուծությունը",
      loading: "Վերլուծում...",
      error: "Կապի սխալ: Փորձեք Telegram-ով:",
    },
  };

  var t = TEXTS[LANG] || TEXTS.TR;
  var sessionId = null;
  var deepLink = "https://t.me/" + BOT_USERNAME + "?start=" + CAMPAIGN;

  function loadCSS() {
    if (document.getElementById("gor-widget-css")) return;
    var link = document.createElement("link");
    link.id = "gor-widget-css";
    link.rel = "stylesheet";
    var base = API_URL || (SCRIPT && SCRIPT.src.replace(/gor-widget\.js.*$/, "")) || "";
    link.href = base.replace(/\/$/, "") + "/static/gor-widget.css";
    if (!link.href.startsWith("http")) {
      link.href = "/static/gor-widget.css";
    }
    document.head.appendChild(link);
  }

  function iconSpark() {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l1.5 5.5L19 10l-5.5 1.5L12 17l-1.5-5.5L5 10l5.5-1.5L12 3z"/><path d="M19 15l.75 2.25L22 18l-2.25.75L19 21l-.75-2.25L16 18l2.25-.75L19 15z"/></svg>';
  }

  function createCTAButton(container) {
    var a = document.createElement("a");
    a.className = "gor-cta";
    a.href = deepLink;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.innerHTML = iconSpark() + " " + t.cta;
    (container || document.body).appendChild(a);
    return a;
  }

  function addMessage(container, text, role) {
    var div = document.createElement("div");
    div.className = "gor-msg gor-msg--" + role;
    div.textContent = text;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
    return div;
  }

  function createWidget() {
    loadCSS();
    var root = document.createElement("div");
    root.id = "gor-widget-root";

    if (MODE === "telegram") {
      var fab = document.createElement("a");
      fab.className = "gor-widget-toggle";
      fab.href = deepLink;
      fab.target = "_blank";
      fab.rel = "noopener noreferrer";
      fab.title = t.cta;
      fab.innerHTML = iconSpark();
      root.appendChild(fab);
      document.body.appendChild(root);
      return;
    }

    var toggle = document.createElement("button");
    toggle.className = "gor-widget-toggle";
    toggle.type = "button";
    toggle.setAttribute("aria-label", t.cta);
    toggle.innerHTML = iconSpark();

    var panel = document.createElement("div");
    panel.className = "gor-widget-panel";
    panel.innerHTML =
      '<div class="gor-widget-header"><h3>' +
      t.title +
      '</h3><p>' +
      t.subtitle +
      '</p></div>' +
      '<div class="gor-widget-messages"></div>' +
      '<div class="gor-widget-typing" style="display:none"></div>' +
      (MODE === "hybrid"
        ? '<div class="gor-widget-telegram-bar"><a href="' +
          deepLink +
          '" target="_blank" rel="noopener">' +
          t.telegram +
          "</a></div>"
        : "") +
      '<div class="gor-widget-input-row">' +
      '<input type="text" maxlength="2000" placeholder="' +
      t.placeholder +
      '" />' +
      "<button type=\"button\">" +
      t.send +
      "</button></div>";

    root.appendChild(panel);
    root.appendChild(toggle);
    document.body.appendChild(root);

    var messages = panel.querySelector(".gor-widget-messages");
    var input = panel.querySelector("input");
    var sendBtn = panel.querySelector("button");
    var typing = panel.querySelector(".gor-widget-typing");

    addMessage(messages, t.welcome, "bot");

    toggle.addEventListener("click", function () {
      panel.classList.toggle("open");
      if (panel.classList.contains("open")) input.focus();
    });

    function send() {
      var text = input.value.trim();
      if (!text) return;

      addMessage(messages, text, "user");
      input.value = "";
      sendBtn.disabled = true;
      typing.style.display = "block";
      typing.textContent = t.loading;

      if (!API_URL) {
        typing.style.display = "none";
        sendBtn.disabled = false;
        window.open(deepLink, "_blank");
        addMessage(messages, t.telegram, "bot");
        return;
      }

      fetch(API_URL.replace(/\/$/, "") + "/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          session_id: sessionId,
          user_name: "Guest",
          campaign: CAMPAIGN,
          lang: LANG,
        }),
      })
        .then(function (r) {
          if (!r.ok) throw new Error("API error");
          return r.json();
        })
        .then(function (data) {
          sessionId = data.session_id;
          if (data.telegram_deep_link) deepLink = data.telegram_deep_link;
          var tgLink = panel.querySelector(".gor-widget-telegram-bar a");
          if (tgLink) tgLink.href = deepLink;
          addMessage(messages, data.reply, "bot");
        })
        .catch(function () {
          addMessage(messages, t.error, "bot");
        })
        .finally(function () {
          typing.style.display = "none";
          sendBtn.disabled = false;
          input.focus();
        });
    }

    sendBtn.addEventListener("click", send);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") send();
    });
  }

  window.GorWidget = {
    init: createWidget,
    createCTA: createCTAButton,
    getDeepLink: function (campaign) {
      return "https://t.me/" + BOT_USERNAME + "?start=" + (campaign || CAMPAIGN);
    },
  };

  if (SCRIPT && SCRIPT.getAttribute("data-auto-init") !== "false") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", createWidget);
    } else {
      createWidget();
    }
  }
})();
