/* StudyHelp web front-end
   Vanilla JS - talks to the Flask backend in src/api.py. */

(() => {
  "use strict";

  const SUGGESTIONS = [
    "Explain the most important topics of this subject in simple words.",
    "Give me a 5-mark question with a model answer.",
    "Summarise the chapter I should revise first.",
    "What formulas and definitions should I memorise?",
  ];

  const SUBJECT_KEY = "studyhelp:subject";
  const THEME_KEY = "studyhelp:theme";
  const SIDEBAR_KEY = "studyhelp:sidebar";

  const COPY_ICON = `
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
         stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15V5a2 2 0 0 1 2-2h10" />
    </svg>`;

  const CHEVRON = `
    <svg class="chevron" viewBox="0 0 24 24" width="13" height="13" fill="none"
         stroke="currentColor" stroke-width="2" stroke-linecap="round"
         stroke-linejoin="round" aria-hidden="true">
      <path d="M6 9l6 6 6-6" />
    </svg>`;

  const CARET = `
    <svg viewBox="0 0 24 24" width="12" height="12" fill="none"
         stroke="currentColor" stroke-width="2.2" stroke-linecap="round"
         stroke-linejoin="round" aria-hidden="true">
      <path d="M9 6l6 6-6 6" />
    </svg>`;

  const state = {
    user: null,
    subjects: [],
    aiReady: false,
    subject: null,
    messages: [],
    sending: false,
    canAsk: false,
    expanded: new Set(),
    questions: new Map(),
  };

  /* ------------------------------------------------------------------ */
  /* DOM                                                                 */
  /* ------------------------------------------------------------------ */
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const dom = {
    authView: $("#auth-view"),
    appView: $("#app-view"),
    signinForm: $("#signin-form"),
    signupForm: $("#signup-form"),
    signinError: $("#signin-error"),
    signupError: $("#signup-error"),
    tabs: $$(".auth-tab"),
    panels: $$("[data-auth-panel]"),
    themeToggles: $$("[data-theme-toggle]"),
    userAvatar: $("#user-avatar"),
    userName: $("#user-name"),
    userHandle: $("#user-handle"),
    subjectNav: $("#subject-nav"),
    subjectGrid: $("#subject-grid"),
    newChatBtn: $("#new-chat-btn"),
    brandToggle: $("#brand-toggle"),
    clearChatBtn: $("#clear-chat-btn"),
    signoutBtn: $("#signout-btn"),
    homeView: $("#home-view"),
    chatView: $("#chat-view"),
    chatNotice: $("#chat-notice"),
    messages: $("#messages"),
    composer: $("#composer"),
    composerInput: $("#composer-input"),
    sendBtn: $("#send-btn"),
    topbarTitle: $("#topbar-title"),
    topbarSub: $("#topbar-sub"),
    heroGreeting: $("#hero-greeting"),
    sidebarOpen: $("#sidebar-open"),
    sidebarClose: $("#sidebar-close"),
    scrim: $("#sidebar-scrim"),
    toast: $("#toast"),
  };

  /* ------------------------------------------------------------------ */
  /* Theme                                                               */
  /* ------------------------------------------------------------------ */
  function currentTheme() {
    return document.documentElement.getAttribute("data-theme") === "dark"
      ? "dark"
      : "light";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* private mode - theme still applies for this visit */
    }

    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#171717" : "#ffffff");

    const label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
    dom.themeToggles.forEach((button) => {
      button.setAttribute("aria-label", label);
      button.setAttribute("title", label);
    });
  }

  function toggleTheme() {
    applyTheme(currentTheme() === "dark" ? "light" : "dark");
  }

  dom.themeToggles.forEach((button) => {
    button.addEventListener("click", toggleTheme);
  });
  applyTheme(currentTheme());

  /* ------------------------------------------------------------------ */
  /* Utilities                                                           */
  /* ------------------------------------------------------------------ */
  const escapeHtml = (value) =>
    String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

  const plural = (count, singular, pluralForm = `${singular}s`) =>
    `${count} ${count === 1 ? singular : pluralForm}`;

  function greeting() {
    const hour = new Date().getHours();
    if (hour < 5) return "Hello";
    if (hour < 12) return "Good morning";
    if (hour < 17) return "Good afternoon";
    return "Good evening";
  }

  function firstName() {
    const name = state.user?.display_name || state.user?.username || "there";
    return String(name).trim().split(/\s+/)[0];
  }

  function initials() {
    const name = state.user?.display_name || state.user?.username || "?";
    return String(name).trim().charAt(0).toUpperCase() || "?";
  }

  let toastTimer = null;
  function toast(message) {
    dom.toast.textContent = message;
    dom.toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(
      () => dom.toast.classList.remove("is-visible"),
      4200
    );
  }

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return;
      } catch {
        /* fall back to the older API below */
      }
    }

    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try {
      if (!document.execCommand("copy")) throw new Error("copy failed");
    } finally {
      area.remove();
    }
  }

  async function api(path, { method = "GET", body } = {}) {
    const options = {
      method,
      credentials: "same-origin",
      headers: {},
    };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }

    const response = await fetch(path, options);
    const text = await response.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = null;
      }
    }

    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      if (data && typeof data.detail === "string") message = data.detail;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function handleError(error, fallback = "Something went wrong.") {
    if (error?.status === 401) {
      showAuth();
      return;
    }
    toast(error?.message || fallback);
  }

  /* ------------------------------------------------------------------ */
  /* Auth screen                                                         */
  /* ------------------------------------------------------------------ */
  function showAuth() {
    state.user = null;
    state.subject = null;
    state.messages = [];
    state.subjects = [];
    state.sending = false;
    state.expanded.clear();
    state.questions.clear();
    dom.appView.classList.add("hidden");
    dom.authView.classList.remove("hidden");
    closeSidebar();
    dom.signinError.textContent = "";
    dom.signupError.textContent = "";
  }

  function showApp() {
    dom.authView.classList.add("hidden");
    dom.appView.classList.remove("hidden");
  }

  function setUser(user) {
    state.user = user;
    dom.userAvatar.textContent = initials();
    dom.userName.textContent = user.display_name || user.username;
    dom.userHandle.textContent = `@${user.username}`;
    dom.heroGreeting.textContent = `${greeting()}, ${firstName()} 👋`;
  }

  function switchAuthTab(tabName) {
    dom.tabs.forEach((tab) => {
      const active = tab.dataset.authTab === tabName;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    dom.panels.forEach((panel) => {
      panel.classList.toggle("hidden", panel.dataset.authPanel !== tabName);
    });
    dom.signinError.textContent = "";
    dom.signupError.textContent = "";
  }

  function setFormBusy(form, busy) {
    const button = form.querySelector('button[type="submit"]');
    if (button) button.disabled = busy;
  }

  dom.tabs.forEach((tab) => {
    tab.addEventListener("click", () => switchAuthTab(tab.dataset.authTab));
  });

  dom.signinForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const formData = new FormData(dom.signinForm);
    const username = String(formData.get("username") || "").trim();
    const password = String(formData.get("password") || "");

    dom.signinError.textContent = "";
    if (!username || !password) {
      dom.signinError.textContent = "Enter your username and password.";
      return;
    }

    setFormBusy(dom.signinForm, true);
    try {
      await api("/api/auth/login", {
        method: "POST",
        body: { username, password },
      });
      dom.signinForm.reset();
      await boot();
    } catch (error) {
      dom.signinError.textContent = error.message;
    } finally {
      setFormBusy(dom.signinForm, false);
    }
  });

  dom.signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const formData = new FormData(dom.signupForm);
    const displayName = String(formData.get("display_name") || "").trim();
    const username = String(formData.get("username") || "").trim();
    const password = String(formData.get("password") || "");
    const confirm = String(formData.get("confirm") || "");

    dom.signupError.textContent = "";
    if (password !== confirm) {
      dom.signupError.textContent = "Passwords do not match.";
      return;
    }

    setFormBusy(dom.signupForm, true);
    try {
      await api("/api/auth/signup", {
        method: "POST",
        body: {
          username,
          password,
          display_name: displayName || null,
        },
      });
      dom.signupForm.reset();
      await boot();
    } catch (error) {
      dom.signupError.textContent = error.message;
    } finally {
      setFormBusy(dom.signupForm, false);
    }
  });

  /* ------------------------------------------------------------------ */
  /* Boot + subjects                                                     */
  /* ------------------------------------------------------------------ */
  async function boot() {
    try {
      const data = await api("/api/me");
      setUser(data.user);
      showApp();
      await loadSubjects();

      const saved = localStorage.getItem(SUBJECT_KEY);
      const target = state.subjects.find((subject) => subject.id === saved);
      if (target) await openSubject(target.id);
      else goHome();
    } catch (error) {
      showAuth();
      if (error?.status !== 401) {
        toast("Could not reach the StudyHelp server.");
      }
    }
  }

  async function loadSubjects() {
    const data = await api("/api/subjects");
    state.subjects = Array.isArray(data.subjects) ? data.subjects : [];
    state.aiReady = Boolean(data.ai_ready);
    renderSubjectNav();
    renderSubjectGrid();
  }

  function renderSubjectNav() {
    dom.subjectNav.replaceChildren();
    for (const subject of state.subjects) {
      const group = document.createElement("div");
      group.className = "subject-group";

      const row = document.createElement("div");
      row.className = "subject-row";

      const expanded = state.expanded.has(subject.id);
      const expand = document.createElement("button");
      expand.type = "button";
      expand.className = "subject-expand";
      expand.setAttribute("aria-expanded", String(expanded));
      expand.setAttribute(
        "aria-label",
        `${expanded ? "Hide" : "Show"} your ${subject.name} questions`
      );
      expand.title = expanded ? "Hide questions" : "Show questions";
      expand.innerHTML = CARET;
      expand.addEventListener("click", () => toggleSubjectQuestions(subject.id));

      const button = document.createElement("button");
      button.type = "button";
      button.className =
        "subject-item" + (state.subject === subject.id ? " is-active" : "");
      button.title = subject.name;
      button.innerHTML = `
        <span class="subject-icon">${escapeHtml(subject.icon)}</span>
        <span class="subject-name">${escapeHtml(subject.name)}</span>
      `;
      button.addEventListener("click", () => openSubject(subject.id));

      row.append(expand, button);
      group.appendChild(row);

      if (expanded) group.appendChild(questionListElement(subject.id));
      dom.subjectNav.appendChild(group);
    }
  }

  function questionListElement(subjectId) {
    const list = document.createElement("ul");
    list.className = "question-list";

    if (!state.questions.has(subjectId)) {
      const loading = document.createElement("li");
      loading.className = "question-empty";
      loading.textContent = "Loading your questions…";
      list.appendChild(loading);
      return list;
    }

    const questions = state.questions.get(subjectId);
    if (!questions.length) {
      const empty = document.createElement("li");
      empty.className = "question-empty";
      empty.textContent = "No questions yet";
      list.appendChild(empty);
      return list;
    }

    for (const question of questions) {
      const item = document.createElement("li");
      const link = document.createElement("button");
      link.type = "button";
      link.className = "question-link";
      link.textContent = question.content;
      link.title = question.content;
      link.addEventListener("click", () =>
        openQuestion(subjectId, question.id)
      );
      item.appendChild(link);
      list.appendChild(item);
    }

    return list;
  }

  async function toggleSubjectQuestions(subjectId) {
    if (state.expanded.has(subjectId)) {
      state.expanded.delete(subjectId);
      renderSubjectNav();
      return;
    }

    state.expanded.add(subjectId);
    renderSubjectNav();
    if (!state.questions.has(subjectId)) await loadQuestions(subjectId);
  }

  async function loadQuestions(subjectId) {
    try {
      const data = await api(
        `/api/chats/${encodeURIComponent(subjectId)}/questions`
      );
      state.questions.set(
        subjectId,
        Array.isArray(data.questions) ? data.questions : []
      );
    } catch (error) {
      state.questions.set(subjectId, []);
      handleError(error, "Could not load your questions.");
    }
    if (state.expanded.has(subjectId)) renderSubjectNav();
  }

  async function openQuestion(subjectId, messageId) {
    await openSubject(subjectId);
    if (state.subject !== subjectId) return;

    const node = dom.messages.querySelector(
      `[data-message-id="${messageId}"]`
    );
    if (!node) return;

    // openSubject() schedules its own scroll-to-bottom, so wait for it.
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        node.scrollIntoView({ block: "center", behavior: "smooth" });
      });
    });
    node.classList.add("is-highlighted");
    window.setTimeout(() => node.classList.remove("is-highlighted"), 1600);
  }

  function renderSubjectGrid() {
    dom.subjectGrid.replaceChildren();
    for (const subject of state.subjects) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "subject-card";
      card.innerHTML = `
        <span class="subject-icon">${escapeHtml(subject.icon)}</span>
        <span class="subject-body">
          <span class="subject-name">${escapeHtml(subject.name)}</span>
          <span class="subject-meta">
            ${plural(subject.chapters, "chapter")} · Ask anything
          </span>
        </span>
        <span class="subject-arrow">→</span>
      `;
      card.addEventListener("click", () => openSubject(subject.id));
      dom.subjectGrid.appendChild(card);
    }
  }

  function currentSubject() {
    return state.subjects.find((subject) => subject.id === state.subject) || null;
  }

  function goHome() {
    state.subject = null;
    state.messages = [];
    localStorage.removeItem(SUBJECT_KEY);

    dom.homeView.classList.remove("hidden");
    dom.chatView.classList.add("hidden");
    dom.clearChatBtn.hidden = true;
    dom.topbarTitle.textContent = "StudyHelp";
    dom.topbarSub.textContent = "Class 12 · NCERT · RAG tutor";
    dom.heroGreeting.textContent = `${greeting()}, ${firstName()} 👋`;

    renderSubjectNav();
    closeSidebar();
  }

  async function openSubject(subjectId) {
    const subject = state.subjects.find((item) => item.id === subjectId);
    if (!subject) return;

    state.subject = subjectId;
    localStorage.setItem(SUBJECT_KEY, subjectId);
    dom.homeView.classList.add("hidden");
    dom.chatView.classList.remove("hidden");
    dom.clearChatBtn.hidden = false;

    renderSubjectNav();
    updateChatHeader(subject);
    updateComposerState(subject);
    closeSidebar();

    try {
      await loadMessages();
    } catch (error) {
      handleError(error, "Could not load this conversation.");
    }

    dom.composerInput.value = "";
    autoResize();
    dom.composerInput.focus({ preventScroll: true });
  }

  async function loadMessages() {
    if (!state.subject) return;
    const data = await api(`/api/chats/${encodeURIComponent(state.subject)}`);
    state.messages = Array.isArray(data.messages) ? data.messages : [];

    const subject = currentSubject();
    if (subject) {
      subject.chapters = data.chapters;
      subject.ready = data.ready;
      updateChatHeader(subject);
      updateComposerState(subject);
      renderSubjectNav();
    }

    renderMessages();
    scrollToBottom();
  }

  function updateChatHeader(subject) {
    dom.topbarTitle.textContent = `${subject.icon} ${subject.name}`;
    dom.topbarSub.textContent = `${plural(
      subject.chapters,
      "chapter PDF"
    )} · saved to your account`;
  }

  function updateComposerState(subject) {
    state.canAsk = state.aiReady && Boolean(subject?.ready);
    dom.composerInput.disabled = !state.canAsk || state.sending;
    dom.sendBtn.disabled = !state.canAsk || state.sending;
    dom.composerInput.placeholder = state.canAsk
      ? `Ask a ${subject?.name || ""} question…`
      : "Answers are unavailable right now";

    if (!state.aiReady) {
      showNotice(
        "The server is missing its GROQ_API_KEY, so answers cannot be generated. Add it to your .env file and restart the API."
      );
    } else if (!subject?.ready) {
      showNotice(
        "The knowledge base for this subject has not been built yet. Run python src/book_vectorized.py to index the PDFs."
      );
    } else {
      hideNotice();
    }
  }

  function showNotice(message) {
    dom.chatNotice.textContent = message;
    dom.chatNotice.classList.remove("hidden");
  }

  function hideNotice() {
    dom.chatNotice.classList.add("hidden");
    dom.chatNotice.textContent = "";
  }

  /* ------------------------------------------------------------------ */
  /* Messages                                                            */
  /* ------------------------------------------------------------------ */
  // Markdown treats \( and \[ as escaped brackets and eats the backslashes, so
  // maths has to be lifted out before parsing and put back afterwards.
  const MATH_PATTERN =
    /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$(?!\s)((?:\\.|[^$\\\n])+?)(?<!\s)\$/g;

  function extractMath(source) {
    const blocks = [];
    const text = source.replace(MATH_PATTERN, (match, display1, display2, inline, dollar) => {
      let tex = display1 ?? display2 ?? inline ?? dollar ?? "";
      const display = display1 !== undefined || display2 !== undefined;
      tex = tex.trim();
      if (!tex) return match;
      const index = blocks.push({ tex, display }) - 1;
      return `MATHPLACEHOLDER${index}END`;
    });
    return { text, blocks };
  }

  function mathToHtml(block) {
    if (!window.katex) return escapeHtml(block.tex);
    try {
      return window.katex.renderToString(block.tex, {
        displayMode: block.display,
        throwOnError: false,
        strict: "ignore",
        output: "html",
      });
    } catch {
      return escapeHtml(block.tex);
    }
  }

  function restoreMath(html, blocks) {
    if (!blocks.length) return html;

    html = html.replace(/<p>\s*MATHPLACEHOLDER(\d+)END\s*<\/p>/g, (match, index) => {
      const block = blocks[Number(index)];
      if (!block) return match;
      if (!block.display) return `<p>${mathToHtml(block)}</p>`;
      return `<div class="math-block">${mathToHtml(block)}</div>`;
    });

    return html.replace(/MATHPLACEHOLDER(\d+)END/g, (match, index) => {
      const block = blocks[Number(index)];
      return block ? mathToHtml(block) : match;
    });
  }

  function renderMarkdown(text) {
    const source = String(text || "");
    if (!window.marked || !window.DOMPurify) {
      const paragraph = document.createElement("p");
      paragraph.textContent = source;
      paragraph.style.whiteSpace = "pre-wrap";
      return paragraph.outerHTML;
    }

    const { text: withoutMath, blocks } = extractMath(source);

    let html;
    try {
      const raw = window.marked.parse(withoutMath, { gfm: true, breaks: true });
      html = window.DOMPurify.sanitize(raw, { USE_PROFILES: { html: true } });
    } catch {
      const paragraph = document.createElement("p");
      paragraph.textContent = source;
      paragraph.style.whiteSpace = "pre-wrap";
      return paragraph.outerHTML;
    }

    html = restoreMath(html, blocks);

    const holder = document.createElement("div");
    holder.innerHTML = html;
    holder.querySelectorAll("a").forEach((anchor) => {
      anchor.target = "_blank";
      anchor.rel = "noopener noreferrer";
    });

    return holder.innerHTML;
  }

  function sourcesElement(sources) {
    const wrap = document.createElement("div");
    wrap.className = "sources";

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "sources-toggle";
    toggle.setAttribute("aria-expanded", "false");
    toggle.innerHTML = `<span aria-hidden="true">📖</span><span>${plural(
      sources.length,
      "source"
    )}</span>${CHEVRON}`;

    const panel = document.createElement("div");
    panel.className = "sources-panel hidden";

    for (const source of sources) {
      const card = document.createElement("div");
      card.className = "source-card";

      const chapter = document.createElement("div");
      chapter.className = "source-chapter";
      chapter.textContent = source.chapter || "Textbook";
      card.appendChild(chapter);

      if (source.page) {
        const page = document.createElement("div");
        page.className = "source-page";
        page.textContent = `Page ${source.page}`;
        card.appendChild(page);
      }

      if (source.snippet) {
        const snippet = document.createElement("p");
        snippet.className = "source-snippet";
        snippet.textContent = source.snippet;
        card.appendChild(snippet);
      }

      panel.appendChild(card);
    }

    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      panel.classList.toggle("hidden", open);
    });

    wrap.append(toggle, panel);
    return wrap;
  }

  function messageElement(message) {
    const article = document.createElement("article");
    article.className = `message message-${message.role}`;
    if (message.id !== undefined && message.id !== null) {
      article.dataset.messageId = String(message.id);
    }

    if (message.role === "assistant") {
      const avatar = document.createElement("div");
      avatar.className = "msg-avatar";
      avatar.textContent = "📚";
      article.appendChild(avatar);
    }

    const content = document.createElement("div");
    content.className = "msg-content";

    const body = document.createElement("div");
    body.className = "msg-body";
    if (message.role === "assistant") {
      body.innerHTML = renderMarkdown(message.content);
    } else {
      body.textContent = message.content || "";
    }
    content.appendChild(body);

    if (message.role === "assistant") {
      if (Array.isArray(message.sources) && message.sources.length) {
        content.appendChild(sourcesElement(message.sources));
      }

      const actions = document.createElement("div");
      actions.className = "msg-actions";

      const copyButton = document.createElement("button");
      copyButton.type = "button";
      copyButton.className = "icon-btn";
      copyButton.title = "Copy answer";
      copyButton.setAttribute("aria-label", "Copy answer");
      copyButton.innerHTML = COPY_ICON;
      copyButton.addEventListener("click", () => {
        copyText(message.content || "")
          .then(() => toast("Copied to clipboard."))
          .catch(() => toast("Could not copy the answer."));
      });
      actions.appendChild(copyButton);
      content.appendChild(actions);
    }

    article.appendChild(content);
    return article;
  }

  function renderMessages() {
    dom.messages.replaceChildren();
    if (!state.messages.length) {
      renderEmptyState();
      return;
    }
    for (const message of state.messages) {
      dom.messages.appendChild(messageElement(message));
    }
  }

  function renderEmptyState() {
    const subject = currentSubject();
    const wrap = document.createElement("div");
    wrap.className = "empty-state";
    wrap.innerHTML = `
      <div class="empty-icon" aria-hidden="true">${escapeHtml(subject?.icon || "📘")}</div>
      <h2>No questions yet in ${escapeHtml(subject?.name || "this subject")}</h2>
      <p>Ask a doubt, request a summary, or ask for the most important questions. This conversation will be waiting for you next time.</p>
      <div class="suggestions"></div>
    `;

    const grid = wrap.querySelector(".suggestions");
    for (const suggestion of SUGGESTIONS) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "suggestion";
      button.textContent = suggestion;
      button.disabled = !state.canAsk;
      button.addEventListener("click", () => {
        dom.composerInput.value = suggestion;
        autoResize();
        sendQuestion();
      });
      grid.appendChild(button);
    }

    dom.messages.appendChild(wrap);
  }

  function appendMessage(message) {
    const empty = dom.messages.querySelector(".empty-state");
    if (empty) empty.remove();
    const node = messageElement(message);
    dom.messages.appendChild(node);
    return node;
  }

  function typingElement() {
    const article = document.createElement("article");
    article.className = "message message-assistant";
    article.innerHTML = `
      <div class="msg-avatar" aria-hidden="true">📚</div>
      <div class="msg-content">
        <div class="msg-body">
          <div class="typing" aria-label="StudyHelp is typing">
            <span></span><span></span><span></span>
          </div>
        </div>
      </div>
    `;
    return article;
  }

  function scrollToBottom() {
    window.requestAnimationFrame(() => {
      dom.messages.scrollTop = dom.messages.scrollHeight;
    });
  }

  /* ------------------------------------------------------------------ */
  /* Asking questions                                                    */
  /* ------------------------------------------------------------------ */
  async function sendQuestion() {
    const question = dom.composerInput.value.trim();
    if (!question || state.sending || !state.subject || !state.canAsk) return;

    state.sending = true;
    dom.composerInput.value = "";
    autoResize();
    dom.composerInput.disabled = true;
    dom.sendBtn.disabled = true;

    const optimistic = { role: "user", content: question, sources: [] };
    state.messages.push(optimistic);
    const questionNode = appendMessage(optimistic);

    const typing = typingElement();
    dom.messages.appendChild(typing);
    scrollToBottom();

    try {
      const data = await api(
        `/api/chats/${encodeURIComponent(state.subject)}/messages`,
        { method: "POST", body: { question } }
      );

      typing.remove();
      if (data.question_id !== undefined && data.question_id !== null) {
        optimistic.id = data.question_id;
        questionNode.dataset.messageId = String(data.question_id);
      }
      const answer = {
        id: data.answer_id,
        role: "assistant",
        content: data.answer,
        sources: Array.isArray(data.sources) ? data.sources : [],
      };
      state.messages.push(answer);
      appendMessage(answer);

      const subject = currentSubject();
      if (subject) {
        updateChatHeader(subject);
        // The question list is cached; refresh it so the new doubt appears.
        state.questions.delete(subject.id);
        renderSubjectNav();
        if (state.expanded.has(subject.id)) loadQuestions(subject.id);
      }
      scrollToBottom();
    } catch (error) {
      typing.remove();
      if (error?.status === 401) {
        showAuth();
        return;
      }
      toast(error?.message || "Could not generate an answer. Please try again.");
      // The server saves the question before calling the LLM, so resync.
      try {
        await loadMessages();
      } catch {
        /* keep the optimistic view */
      }
    } finally {
      state.sending = false;
      const subject = currentSubject();
      updateComposerState(subject);
      if (state.subject) dom.composerInput.focus({ preventScroll: true });
    }
  }

  function autoResize() {
    const input = dom.composerInput;
    input.style.height = "auto";
    const next = Math.min(input.scrollHeight, 180);
    input.style.height = `${next}px`;
    // Only show a scrollbar once the text is taller than the maximum height.
    input.style.overflowY = input.scrollHeight > 180 ? "auto" : "hidden";
  }

  dom.composer.addEventListener("submit", (event) => {
    event.preventDefault();
    sendQuestion();
  });

  dom.composerInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendQuestion();
    }
  });

  dom.composerInput.addEventListener("input", autoResize);

  /* ------------------------------------------------------------------ */
  /* Sidebar + actions                                                   */
  /* ------------------------------------------------------------------ */
  function openSidebar() {
    dom.appView.classList.add("sidebar-open");
    dom.scrim.hidden = false;
  }

  function closeSidebar() {
    dom.appView.classList.remove("sidebar-open");
    dom.scrim.hidden = true;
  }

  function sidebarCollapsed() {
    return document.documentElement.classList.contains("sidebar-collapsed");
  }

  function applySidebarCollapsed(collapsed) {
    document.documentElement.classList.toggle("sidebar-collapsed", collapsed);
    try {
      localStorage.setItem(SIDEBAR_KEY, collapsed ? "1" : "0");
    } catch {
      /* private mode - still collapse for this visit */
    }
    const label = collapsed ? "Expand sidebar" : "Collapse sidebar";
    dom.brandToggle.setAttribute("aria-label", label);
    dom.brandToggle.title = label;
  }

  function toggleSidebarCollapsed() {
    if (window.innerWidth <= 900) {
      closeSidebar();
      return;
    }
    applySidebarCollapsed(!sidebarCollapsed());
  }

  applySidebarCollapsed(sidebarCollapsed());

  dom.sidebarOpen.addEventListener("click", openSidebar);
  dom.sidebarClose.addEventListener("click", closeSidebar);
  dom.scrim.addEventListener("click", closeSidebar);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeSidebar();
  });

  dom.newChatBtn.addEventListener("click", goHome);
  dom.brandToggle.addEventListener("click", toggleSidebarCollapsed);

  dom.clearChatBtn.addEventListener("click", async () => {
    if (!state.subject) return;
    const subject = currentSubject();
    const name = subject?.name || "this";
    if (!window.confirm(`Delete your saved ${name} conversation? This cannot be undone.`)) {
      return;
    }

    try {
      await api(`/api/chats/${encodeURIComponent(state.subject)}`, {
        method: "DELETE",
      });
      state.messages = [];
      if (subject) {
        state.questions.set(subject.id, []);
        updateChatHeader(subject);
      }
      renderSubjectNav();
      renderMessages();
      toast("Chat cleared.");
    } catch (error) {
      handleError(error, "Could not clear this chat.");
    }
  });

  dom.signoutBtn.addEventListener("click", async () => {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {
      /* sign out locally even if the request fails */
    }
    showAuth();
  });

  /* ------------------------------------------------------------------ */
  /* Start                                                               */
  /* ------------------------------------------------------------------ */
  boot();
})();
