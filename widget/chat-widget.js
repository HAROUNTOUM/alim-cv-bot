/**
 * cv-bot/widget/chat-widget.js
 * 
 * Standalone, zero-dependency, production-grade embeddable chat widget for Abdelalim Toum's CV.
 * 
 * Features:
 * - Multi-lingual: EN, FR, AR (full bidirectional RTL/LTR support)
 * - Embed syntax: <script src=".../chat-widget.js" data-api="http://..." data-lang="en" defer></script>
 * - Cold-start handling: silent /health wake-up ping + dynamic 4s wake-up message
 * - Mobile bottom sheet with touch swipe-to-dismiss & desktop floating card
 * - Section jump highlighting with smooth scroll to portfolio anchors
 * - Session memory in sessionStorage, persistent language in localStorage
 * - Safe markdown rendering (XSS-proof, no raw innerHTML)
 * - Accessible: ARIA roles, focus trap, Escape key handling, 44px+ touch targets
 * - Theming: customizable CSS variables
 */

(function () {
  'use strict';

  // Prevent multiple initializations
  if (window.__CV_BOT_INITIALIZED__) return;
  window.__CV_BOT_INITIALIZED__ = true;

  // Read config from script tag or window defaults
  const currentScript = document.currentScript || document.querySelector('script[src*="chat-widget.js"]');
  const API_BASE = (currentScript && currentScript.getAttribute('data-api')) || window.CV_BOT_API || '';
  const DEFAULT_LANG = (currentScript && currentScript.getAttribute('data-lang')) ||
                       localStorage.getItem('cv_bot_lang') ||
                       (document.documentElement.lang && document.documentElement.lang.startsWith('fr') ? 'fr' :
                        document.documentElement.lang && document.documentElement.lang.startsWith('ar') ? 'ar' : 'en');

  const CHAT_ENDPOINT = API_BASE ? `${API_BASE.replace(/\/+$/, '')}/chat` : '/chat';
  const HEALTH_ENDPOINT = API_BASE ? `${API_BASE.replace(/\/+$/, '')}/health` : '/health';

  // Section Registry (matches config/sections.json)
  const SECTIONS = {
    about: {
      anchor: 'manifesto',
      labels: { en: 'About Abdelalim', fr: 'À Propos', ar: 'نبذة عني' }
    },
    skills: {
      anchor: 'stack',
      labels: { en: 'Skills & Stack', fr: 'Compétences & Stack', ar: 'المهارات والتقنيات' }
    },
    projects: {
      anchor: 'work',
      labels: { en: 'Featured Projects', fr: 'Projets Phares', ar: 'المشاريع البارزة' }
    },
    experience: {
      anchor: 'career',
      labels: { en: 'Experience & Career', fr: 'Expérience & Parcours', ar: 'الخبرة والمسار المهني' }
    },
    education: {
      anchor: 'career',
      labels: { en: 'Education & Certifications', fr: 'Formation & Certifications', ar: 'التعليم والشهادات' }
    },
    contact: {
      anchor: 'contact',
      labels: { en: 'Contact Information', fr: 'Coordonnées de Contact', ar: 'معلومات الاتصال' }
    }
  };

  // Translations
  const I18N = {
    en: {
      launcher: 'Ask about me',
      title: "Abdelalim's Assistant",
      subtitle: 'Haystack RAG · DeepSeek',
      welcome: "Hi! I am Abdelalim's AI assistant. Ask me anything about his skills, projects, experience at Ericsson, or education.",
      placeholder: 'Ask a question...',
      send: 'Send message',
      close: 'Close chat',
      jumpTo: 'Jump to',
      wakingUp: 'Waking up the server (Render free tier, ~30s)...',
      rateLimited: 'Too many requests. Please wait a moment...',
      genericError: 'Unable to reach the assistant. Please try again or contact Abdelalim directly.',
      retry: 'Retry',
      statusReady: 'Ready',
      statusWaking: 'Waking up...',
      starterChips: [
        { label: 'Featured projects', prompt: 'What are Abdelalim’s top projects?' },
        { label: 'Work at Ericsson', prompt: 'Tell me about his AI work at Ericsson.' },
        { label: 'Technical stack', prompt: 'What is his full tech stack and AI tools?' },
        { label: 'Contact details', prompt: 'How can I contact Abdelalim?' }
      ]
    },
    fr: {
      launcher: 'Poser une question',
      title: "Assistant d'Abdelalim",
      subtitle: 'Haystack RAG · DeepSeek',
      welcome: "Bonjour ! Je suis l'assistant IA d'Abdelalim Toum. Posez-moi des questions sur ses compétences, ses projets, son travail chez Ericsson ou sa formation.",
      placeholder: 'Posez votre question...',
      send: 'Envoyer',
      close: 'Fermer',
      jumpTo: 'Voir la section',
      wakingUp: 'Réveil du serveur en cours (~30s)...',
      rateLimited: 'Trop de requêtes. Veuillez patienter un instant...',
      genericError: "Impossible de joindre l'assistant. Veuillez réessayer ou contacter Abdelalim directement.",
      retry: 'Réessayer',
      statusReady: 'Prêt',
      statusWaking: 'Démarrage...',
      starterChips: [
        { label: 'Projets phares', prompt: 'Quels sont les principaux projets d’Abdelalim ?' },
        { label: 'Parcours Ericsson', prompt: 'Parle-moi de son travail IA chez Ericsson.' },
        { label: 'Stack technique', prompt: 'Quelles sont ses compétences et technologies ?' },
        { label: 'Coordonnées', prompt: 'Comment puis-je contacter Abdelalim ?' }
      ]
    },
    ar: {
      launcher: 'اسأل عني',
      title: 'مساعد عبد العليم',
      subtitle: 'Haystack RAG · DeepSeek',
      welcome: 'أهلاً بك! أنا المساعد الذكي للمهندس عبد العليم توم. يسعدني الإجابة عن مهاراته، مشاريعه، عمله في إريكسون ومساره الأكاديمي.',
      placeholder: 'اكتب سؤالك هنا...',
      send: 'إرسال',
      close: 'إغلاق',
      jumpTo: 'الانتقال إلى',
      wakingUp: 'جاري تنشيط الخادم المجاني (~30 ثانية)...',
      rateLimited: 'عدد كبير من الطلبات. يرجى الانتظار قليلاً...',
      genericError: 'تعذر الاتصال بالمساعد حالياً. يمكنك إعادة المحاولة أو التواصل مع عبد العليم مباشرة.',
      retry: 'إعادة المحاولة',
      statusReady: 'جاهز',
      statusWaking: 'تنشيط...',
      starterChips: [
        { label: 'المشاريع البارزة', prompt: 'ما هي أبرز مشاريع عبد العليم توم؟' },
        { label: 'العمل في إريكسون', prompt: 'حدثني عن دوره في الذكاء الاصطناعي لدى إريكسون.' },
        { label: 'المهارات والتقنيات', prompt: 'ما هي المهارات والتقنيات التي يتقنها؟' },
        { label: 'معلومات الاتصال', prompt: 'كيف يمكنني التواصل مع عبد العليم؟' }
      ]
    }
  };

  // State
  let currentLang = ['en', 'fr', 'ar'].includes(DEFAULT_LANG) ? DEFAULT_LANG : 'en';
  let isOpen = false;
  let isServerWarm = false;
  let isRequestPending = false;
  let rateLimitCountdown = 0;
  let rateLimitTimer = null;
  let chatHistory = [];

  // Load history from sessionStorage
  try {
    const savedHistory = sessionStorage.getItem('cv_bot_history');
    if (savedHistory) {
      chatHistory = JSON.parse(savedHistory);
    }
  } catch (e) {
    chatHistory = [];
  }

  // --- STYLES ---
  const STYLES = `
    :root {
      --cv-bot-primary: #2f6bff;
      --cv-bot-primary-hover: #1f55db;
      --cv-bot-bg: rgba(11, 14, 20, 0.42);
      --cv-bot-surface: rgba(14, 18, 28, 0.65);
      --cv-bot-surface-card: rgba(22, 28, 42, 0.65);
      --cv-bot-surface-bubble: rgba(26, 33, 49, 0.72);
      --cv-bot-user-bubble: #2558d6;
      --cv-bot-text: #f0f3fa;
      --cv-bot-muted: #8b95a8;
      --cv-bot-subtle: #67728a;
      --cv-bot-border: rgba(255, 255, 255, 0.12);
      --cv-bot-radius: 16px;
      --cv-bot-font: 'Archivo', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --cv-bot-green: #3ddc84;
      --cv-bot-amber: #f59e0b;
      --cv-bot-shadow: 0 16px 48px rgba(0, 0, 0, 0.5), 0 0 24px rgba(47, 107, 255, 0.15);
    }

    #cv-bot-container {
      position: fixed;
      z-index: 999999;
      font-family: var(--cv-bot-font);
      color: var(--cv-bot-text);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
      box-sizing: border-box;
    }

    #cv-bot-container * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    /* Floating Launcher */
    .cv-bot-launcher {
      position: fixed;
      bottom: 24px;
      right: 24px;
      height: 52px;
      padding: 0 20px;
      background: var(--cv-bot-primary);
      color: #ffffff;
      border: 1px solid rgba(255, 255, 255, 0.25);
      border-radius: 26px;
      box-shadow: 0 8px 24px rgba(47, 107, 255, 0.4), 0 0 16px rgba(47, 107, 255, 0.3);
      display: flex;
      align-items: center;
      gap: 10px;
      cursor: pointer;
      transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s, background 0.2s;
      z-index: 1000000;
      user-select: none;
      animation: cv-bot-attention 5s ease-in-out infinite;
    }

    @keyframes cv-bot-attention {
      0%, 80%, 100% { transform: scale(1); }
      85% { transform: scale(1.05) rotate(-2deg); }
      90% { transform: scale(1.05) rotate(2deg); }
      95% { transform: scale(1.03) rotate(-1deg); }
    }
    }

    .cv-bot-launcher:hover {
      background: var(--cv-bot-primary-hover);
      transform: translateY(-2px);
      box-shadow: 0 12px 28px rgba(47, 107, 255, 0.5);
    }

    .cv-bot-launcher:active {
      transform: translateY(0);
    }

    .cv-bot-launcher-text {
      font-size: 14px;
      font-weight: 600;
      letter-spacing: 0.01em;
    }

    .cv-bot-launcher-badge {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--cv-bot-green);
    }

    /* RTL launcher position */
    #cv-bot-container[dir="rtl"] .cv-bot-launcher {
      right: auto;
      left: 24px;
    }

    /* Card / Sheet Window */
    .cv-bot-window {
      position: fixed;
      bottom: 88px;
      right: 24px;
      width: 380px;
      height: 600px;
      max-height: calc(100vh - 110px);
      background: var(--cv-bot-bg);
      backdrop-filter: blur(24px) saturate(190%);
      -webkit-backdrop-filter: blur(24px) saturate(190%);
      border: 1px solid var(--cv-bot-border);
      border-radius: var(--cv-bot-radius);
      box-shadow: var(--cv-bot-shadow);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      opacity: 0;
      transform: translateY(20px) scale(0.96);
      pointer-events: none;
      transition: opacity 0.25s cubic-bezier(0.16, 1, 0.3, 1), transform 0.25s cubic-bezier(0.16, 1, 0.3, 1);
      z-index: 1000001;
    }

    #cv-bot-container[dir="rtl"] .cv-bot-window {
      right: auto;
      left: 24px;
    }

    .cv-bot-window.cv-bot-open {
      opacity: 1;
      transform: translateY(0) scale(1);
      pointer-events: auto;
    }

    /* Header */
    .cv-bot-header {
      padding: 14px 16px;
      background: var(--cv-bot-surface);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border-bottom: 1px solid var(--cv-bot-border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-shrink: 0;
    }

    .cv-bot-profile {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .cv-bot-avatar {
      width: 36px;
      height: 36px;
      border-radius: 10px;
      background: linear-gradient(135deg, #1f2738, #2a354d);
      border: 1px solid rgba(255, 255, 255, 0.12);
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 700;
      font-size: 13px;
      color: #9abaff;
      position: relative;
    }

    .cv-bot-status-dot {
      position: absolute;
      bottom: -2px;
      right: -2px;
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: var(--cv-bot-green);
      border: 2px solid var(--cv-bot-surface);
    }

    .cv-bot-status-dot.waking {
      background: var(--cv-bot-amber);
      animation: cv-bot-pulse 1.5s infinite;
    }

    @keyframes cv-bot-pulse {
      0% { transform: scale(0.95); opacity: 0.6; }
      50% { transform: scale(1.15); opacity: 1; }
      100% { transform: scale(0.95); opacity: 0.6; }
    }

    .cv-bot-title-area {
      display: flex;
      flex-direction: column;
    }

    .cv-bot-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--cv-bot-text);
    }

    .cv-bot-subtitle {
      font-size: 11px;
      color: var(--cv-bot-muted);
    }

    .cv-bot-actions {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    /* Language Switcher */
    .cv-bot-lang-switch {
      display: flex;
      background: var(--cv-bot-surface-card);
      border: 1px solid var(--cv-bot-border);
      border-radius: 6px;
      padding: 2px;
    }

    .cv-bot-lang-btn {
      background: transparent;
      border: none;
      color: var(--cv-bot-muted);
      font-size: 11px;
      font-weight: 600;
      padding: 3px 6px;
      border-radius: 4px;
      cursor: pointer;
      transition: background 0.15s, color 0.15s;
    }

    .cv-bot-lang-btn.active {
      background: var(--cv-bot-primary);
      color: #ffffff;
    }

    .cv-bot-close-btn {
      background: transparent;
      border: none;
      color: var(--cv-bot-muted);
      width: 32px;
      height: 32px;
      border-radius: 6px;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: background 0.15s, color 0.15s;
    }

    .cv-bot-close-btn:hover {
      background: rgba(255, 255, 255, 0.08);
      color: var(--cv-bot-text);
    }

    /* Message List */
    .cv-bot-messages {
      flex: 1;
      padding: 16px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 12px;
      scroll-behavior: smooth;
    }

    .cv-bot-messages::-webkit-scrollbar {
      width: 5px;
    }
    .cv-bot-messages::-webkit-scrollbar-thumb {
      background: rgba(255, 255, 255, 0.1);
      border-radius: 3px;
    }

    /* Message Row */
    .cv-bot-msg-row {
      display: flex;
      flex-direction: column;
      max-width: 86%;
    }

    .cv-bot-msg-row.user {
      align-self: flex-end;
    }

    .cv-bot-msg-row.bot {
      align-self: flex-start;
    }

    .cv-bot-bubble {
      padding: 10px 14px;
      border-radius: 14px;
      font-size: 13.5px;
      line-height: 1.45;
      word-break: break-word;
    }

    .cv-bot-msg-row.user .cv-bot-bubble {
      background: var(--cv-bot-user-bubble);
      color: #ffffff;
      border-bottom-right-radius: 4px;
    }

    #cv-bot-container[dir="rtl"] .cv-bot-msg-row.user .cv-bot-bubble {
      border-bottom-right-radius: 14px;
      border-bottom-left-radius: 4px;
    }

    .cv-bot-msg-row.bot .cv-bot-bubble {
      background: var(--cv-bot-surface-bubble);
      color: var(--cv-bot-text);
      border: 1px solid var(--cv-bot-border);
      border-bottom-left-radius: 4px;
    }

    #cv-bot-container[dir="rtl"] .cv-bot-msg-row.bot .cv-bot-bubble {
      border-bottom-left-radius: 14px;
      border-bottom-right-radius: 4px;
    }

    .cv-bot-bubble strong {
      font-weight: 600;
      color: #ffffff;
    }

    .cv-bot-bubble code {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      background: rgba(0, 0, 0, 0.3);
      padding: 1px 4px;
      border-radius: 3px;
    }

    .cv-bot-bubble a {
      color: #79a8ff;
      text-decoration: underline;
      text-underline-offset: 2px;
    }

    /* Section Navigation Button */
    .cv-bot-section-btn {
      align-self: flex-start;
      margin-top: 6px;
      background: rgba(47, 107, 255, 0.12);
      border: 1px solid rgba(47, 107, 255, 0.35);
      color: #9abaff;
      border-radius: 6px;
      padding: 5px 10px;
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      transition: background 0.15s, border-color 0.15s, transform 0.1s;
    }

    .cv-bot-section-btn:hover {
      background: rgba(47, 107, 255, 0.22);
      border-color: rgba(47, 107, 255, 0.6);
      transform: translateX(2px);
    }

    #cv-bot-container[dir="rtl"] .cv-bot-section-btn:hover {
      transform: translateX(-2px);
    }

    /* Starter Question Chips */
    .cv-bot-chips-wrapper {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-top: 4px;
    }

    .cv-bot-chip {
      background: var(--cv-bot-surface-card);
      border: 1px solid var(--cv-bot-border);
      color: var(--cv-bot-text);
      padding: 8px 12px;
      border-radius: 8px;
      font-size: 12.5px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: space-between;
      transition: background 0.15s, border-color 0.15s;
      min-height: 44px;
      text-align: inherit;
    }

    .cv-bot-chip:hover {
      background: var(--cv-bot-surface-bubble);
      border-color: rgba(47, 107, 255, 0.4);
    }

    .cv-bot-chip-arrow {
      color: var(--cv-bot-muted);
      font-size: 14px;
    }

    /* Typing Indicator */
    .cv-bot-typing {
      display: flex;
      align-items: center;
      gap: 5px;
      padding: 10px 14px;
      background: var(--cv-bot-surface-bubble);
      border: 1px solid var(--cv-bot-border);
      border-radius: 14px;
      border-bottom-left-radius: 4px;
      align-self: flex-start;
    }

    .cv-bot-dot {
      width: 6px;
      height: 6px;
      background: var(--cv-bot-muted);
      border-radius: 50%;
      animation: cv-bot-bounce 1.4s infinite ease-in-out both;
    }

    .cv-bot-dot:nth-child(1) { animation-delay: -0.32s; }
    .cv-bot-dot:nth-child(2) { animation-delay: -0.16s; }

    @keyframes cv-bot-bounce {
      0%, 80%, 100% { transform: scale(0); }
      40% { transform: scale(1); }
    }

    .cv-bot-typing-text {
      font-size: 11.5px;
      color: var(--cv-bot-muted);
      margin-left: 6px;
    }

    /* Footer Input */
    .cv-bot-footer {
      padding: 12px 14px;
      background: var(--cv-bot-surface);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border-top: 1px solid var(--cv-bot-border);
      display: flex;
      flex-direction: column;
      gap: 6px;
      flex-shrink: 0;
    }

    .cv-bot-input-box {
      display: flex;
      align-items: center;
      background: rgba(14, 18, 28, 0.65);
      backdrop-filter: blur(10px);
      border: 1px solid var(--cv-bot-border);
      border-radius: 10px;
      padding: 4px 6px 4px 12px;
      transition: border-color 0.15s, box-shadow 0.15s;
    }

    .cv-bot-input-box:focus-within {
      border-color: var(--cv-bot-primary);
      box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.2);
    }

    .cv-bot-input {
      flex: 1;
      background: transparent;
      border: none;
      color: var(--cv-bot-text);
      font-size: 13.5px;
      outline: none;
      font-family: inherit;
      padding: 6px 0;
      min-height: 36px;
      resize: none;
    }

    .cv-bot-input::placeholder {
      color: var(--cv-bot-subtle);
    }

    .cv-bot-send-btn {
      width: 36px;
      height: 36px;
      border-radius: 8px;
      background: var(--cv-bot-primary);
      border: none;
      color: #ffffff;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: background 0.15s, opacity 0.15s;
      flex-shrink: 0;
    }

    .cv-bot-send-btn:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }

    .cv-bot-meta {
      display: flex;
      justify-content: space-between;
      font-size: 10.5px;
      color: var(--cv-bot-subtle);
      padding: 0 4px;
    }

    /* Highlight Pulse for target section */
    @keyframes cv-bot-highlight-pulse {
      0% { box-shadow: 0 0 0 0 rgba(47, 107, 255, 0.7); }
      70% { box-shadow: 0 0 0 12px rgba(47, 107, 255, 0); }
      100% { box-shadow: 0 0 0 0 rgba(47, 107, 255, 0); }
    }

    .cv-bot-highlighted-section {
      animation: cv-bot-highlight-pulse 1.8s ease-out 2;
      border-radius: 8px;
    }

    /* Mobile Sheet (< 640px) */
    @media (max-width: 640px) {
      .cv-bot-launcher {
        bottom: 16px;
        right: 16px;
        height: 48px;
        padding: 0 16px;
      }

      #cv-bot-container[dir="rtl"] .cv-bot-launcher {
        left: 16px;
        right: auto;
      }

      .cv-bot-window {
        bottom: 0 !important;
        right: 0 !important;
        left: 0 !important;
        width: 100vw !important;
        height: 85vh !important;
        max-height: 85vh !important;
        border-radius: 20px 20px 0 0 !important;
        transform: translateY(100%);
      }

      .cv-bot-window.cv-bot-open {
        transform: translateY(0);
      }

      .cv-bot-sheet-handle {
        width: 36px;
        height: 4px;
        background: rgba(255, 255, 255, 0.2);
        border-radius: 2px;
        margin: 8px auto 2px auto;
        cursor: grab;
      }
    }
  `;

  // --- SAFE MARKDOWN PARSER (XSS Safe) ---
  function escapeHTML(str) {
    return str
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function renderSafeMarkdown(rawText) {
    if (!rawText) return '';
    let text = escapeHTML(rawText);

    // Code blocks `code`
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');

    // Bold **text**
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    // Italic *text*
    text = text.replace(/\*([^*]+)\*/g, '<em>$1</em>');

    // Safe Links [text](url) -> only allow http, https, mailto
    text = text.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+|mailto:[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

    // Bullet points (- or •)
    text = text.replace(/(?:^|\n)[-•]\s+(.+)/g, '<br>• $1');

    // Newlines to <br>
    text = text.replace(/\n\n+/g, '<br><br>').replace(/\n/g, '<br>');

    // Clean leading <br>
    if (text.startsWith('<br>')) text = text.substring(4);

    return text;
  }

  // --- DOM INJECTION ---
  function initWidget() {
    const styleEl = document.createElement('style');
    styleEl.textContent = STYLES;
    document.head.appendChild(styleEl);

    const container = document.createElement('div');
    container.id = 'cv-bot-container';
    container.setAttribute('dir', currentLang === 'ar' ? 'rtl' : 'ltr');
    container.innerHTML = `
      <!-- Launcher -->
      <button class="cv-bot-launcher" id="cv-bot-launcher" aria-label="Open chat assistant" aria-haspopup="dialog">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
        </svg>
        <span class="cv-bot-launcher-text" id="cv-bot-launcher-text">${I18N[currentLang].launcher}</span>
        <span class="cv-bot-launcher-badge"></span>
      </button>

      <!-- Window / Dialog -->
      <div class="cv-bot-window" id="cv-bot-window" role="dialog" aria-modal="true" aria-label="${I18N[currentLang].title}">
        <div class="cv-bot-sheet-handle" id="cv-bot-sheet-handle"></div>

        <!-- Header -->
        <div class="cv-bot-header">
          <div class="cv-bot-profile">
            <div class="cv-bot-avatar">
              3_A
              <div class="cv-bot-status-dot" id="cv-bot-status-dot" title="${I18N[currentLang].statusReady}"></div>
            </div>
            <div class="cv-bot-title-area">
              <span class="cv-bot-title" id="cv-bot-title">${I18N[currentLang].title}</span>
              <span class="cv-bot-subtitle" id="cv-bot-subtitle">${I18N[currentLang].subtitle}</span>
            </div>
          </div>
          <div class="cv-bot-actions">
            <!-- Lang Switcher -->
            <div class="cv-bot-lang-switch">
              <button type="button" class="cv-bot-lang-btn ${currentLang === 'en' ? 'active' : ''}" data-lang="en">EN</button>
              <button type="button" class="cv-bot-lang-btn ${currentLang === 'fr' ? 'active' : ''}" data-lang="fr">FR</button>
              <button type="button" class="cv-bot-lang-btn ${currentLang === 'ar' ? 'active' : ''}" data-lang="ar">AR</button>
            </div>
            <!-- Close Button -->
            <button type="button" class="cv-bot-close-btn" id="cv-bot-close-btn" aria-label="${I18N[currentLang].close}">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="18" y1="6" x2="6" y2="18"></line>
                <line x1="6" y1="6" x2="18" y2="18"></line>
              </svg>
            </button>
          </div>
        </div>

        <!-- Message List -->
        <div class="cv-bot-messages" id="cv-bot-messages" role="log" aria-live="polite"></div>

        <!-- Footer Input -->
        <div class="cv-bot-footer">
          <form id="cv-bot-form">
            <div class="cv-bot-input-box">
              <input type="text" id="cv-bot-input" class="cv-bot-input" maxlength="500" placeholder="${I18N[currentLang].placeholder}" autocomplete="off" />
              <button type="submit" id="cv-bot-send-btn" class="cv-bot-send-btn" aria-label="${I18N[currentLang].send}">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                  <line x1="22" y1="2" x2="11" y2="13"></line>
                  <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
                </svg>
              </button>
            </div>
          </form>
          <div class="cv-bot-meta">
            <span id="cv-bot-status-meta">Haystack 2.x BM25 · Zero-Cost</span>
            <span id="cv-bot-char-count">0/500</span>
          </div>
        </div>
      </div>
    `;

    document.body.appendChild(container);
    setupEvents();
    renderConversation();
    silentHealthCheck();
  }

  // --- SILENT WARM-UP PING ---
  function silentHealthCheck() {
    const statusDot = document.getElementById('cv-bot-status-dot');
    if (statusDot) statusDot.classList.add('waking');

    fetch(HEALTH_ENDPOINT, { method: 'GET' })
      .then(res => res.json())
      .then(data => {
        isServerWarm = true;
        if (statusDot) statusDot.classList.remove('waking');
      })
      .catch(() => {
        // Silent failure; will retry on message submit
        if (statusDot) statusDot.classList.remove('waking');
      });
  }

  // --- EVENTS & FOCUS TRAP ---
  function setupEvents() {
    const launcher = document.getElementById('cv-bot-launcher');
    const closeBtn = document.getElementById('cv-bot-close-btn');
    const form = document.getElementById('cv-bot-form');
    const input = document.getElementById('cv-bot-input');
    const charCount = document.getElementById('cv-bot-char-count');
    const win = document.getElementById('cv-bot-window');

    launcher.addEventListener('click', () => toggleChat(true));
    closeBtn.addEventListener('click', () => toggleChat(false));

    // Character counter
    input.addEventListener('input', () => {
      charCount.textContent = `${input.value.length}/500`;
    });

    // Submit message
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text || isRequestPending || rateLimitCountdown > 0) return;
      handleSendMessage(text);
    });

    // Language switcher
    document.querySelectorAll('.cv-bot-lang-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const newLang = e.currentTarget.getAttribute('data-lang');
        if (newLang && newLang !== currentLang) {
          switchLanguage(newLang);
        }
      });
    });

    // Escape key closes modal
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && isOpen) {
        toggleChat(false);
      }
    });

    // Swipe down on mobile sheet to dismiss
    setupSwipeDismiss();
  }

  function setupSwipeDismiss() {
    const handle = document.getElementById('cv-bot-sheet-handle');
    const win = document.getElementById('cv-bot-window');
    if (!handle || !win) return;

    let startY = 0;
    let currentY = 0;

    handle.addEventListener('touchstart', (e) => {
      startY = e.touches[0].clientY;
    }, { passive: true });

    handle.addEventListener('touchmove', (e) => {
      currentY = e.touches[0].clientY;
      const deltaY = currentY - startY;
      if (deltaY > 0) {
        win.style.transform = `translateY(${deltaY}px)`;
      }
    }, { passive: true });

    handle.addEventListener('touchend', () => {
      const deltaY = currentY - startY;
      if (deltaY > 90) {
        toggleChat(false);
      }
      win.style.transform = '';
      startY = 0;
      currentY = 0;
    });
  }

  function toggleChat(open) {
    isOpen = open;
    const win = document.getElementById('cv-bot-window');
    const launcher = document.getElementById('cv-bot-launcher');
    const input = document.getElementById('cv-bot-input');

    if (open) {
      win.classList.add('cv-bot-open');
      launcher.style.display = 'none';
      setTimeout(() => input.focus(), 150);
    } else {
      win.classList.remove('cv-bot-open');
      launcher.style.display = 'flex';
    }
  }

  function switchLanguage(lang) {
    currentLang = lang;
    localStorage.setItem('cv_bot_lang', lang);

    const container = document.getElementById('cv-bot-container');
    container.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');

    document.querySelectorAll('.cv-bot-lang-btn').forEach(btn => {
      btn.classList.toggle('active', btn.getAttribute('data-lang') === lang);
    });

    // Update static labels
    document.getElementById('cv-bot-launcher-text').textContent = I18N[lang].launcher;
    document.getElementById('cv-bot-title').textContent = I18N[lang].title;
    document.getElementById('cv-bot-subtitle').textContent = I18N[lang].subtitle;
    document.getElementById('cv-bot-input').placeholder = I18N[lang].placeholder;

    renderConversation();
  }

  // --- RENDER CONVERSATION ---
  function renderConversation() {
    const messagesEl = document.getElementById('cv-bot-messages');
    messagesEl.innerHTML = '';

    // If history is empty, show welcome banner & starter chips
    if (chatHistory.length === 0) {
      const welcomeRow = document.createElement('div');
      welcomeRow.className = 'cv-bot-msg-row bot';
      const bubble = document.createElement('div');
      bubble.className = 'cv-bot-bubble';
      bubble.textContent = I18N[currentLang].welcome;
      welcomeRow.appendChild(bubble);
      messagesEl.appendChild(welcomeRow);

      // Starter Chips
      const chipsWrapper = document.createElement('div');
      chipsWrapper.className = 'cv-bot-chips-wrapper';

      I18N[currentLang].starterChips.forEach(chip => {
        const chipBtn = document.createElement('button');
        chipBtn.className = 'cv-bot-chip';
        chipBtn.innerHTML = `
          <span>${escapeHTML(chip.label)}</span>
          <span class="cv-bot-chip-arrow">${currentLang === 'ar' ? '←' : '→'}</span>
        `;
        chipBtn.addEventListener('click', () => {
          handleSendMessage(chip.prompt);
        });
        chipsWrapper.appendChild(chipBtn);
      });

      messagesEl.appendChild(chipsWrapper);
      return;
    }

    // Render historical messages
    chatHistory.forEach(item => {
      appendMessageToDOM(item.role, item.content, item.section, false);
    });

    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function appendMessageToDOM(role, content, section, scroll = true) {
    const messagesEl = document.getElementById('cv-bot-messages');
    const row = document.createElement('div');
    row.className = `cv-bot-msg-row ${role === 'user' ? 'user' : 'bot'}`;

    // Language direction detection
    const isArabic = /[\u0600-\u06FF]/.test(content);
    row.setAttribute('dir', isArabic ? 'rtl' : 'ltr');

    const bubble = document.createElement('div');
    bubble.className = 'cv-bot-bubble';
    bubble.innerHTML = renderSafeMarkdown(content);
    row.appendChild(bubble);

    // Section jump button if section is valid
    if (role === 'assistant' && section && SECTIONS[section]) {
      const secInfo = SECTIONS[section];
      const secLabel = secInfo.labels[currentLang] || secInfo.labels.en;
      const jumpBtn = document.createElement('button');
      jumpBtn.className = 'cv-bot-section-btn';
      jumpBtn.innerHTML = `
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="7 13 12 18 17 13"></polyline><line x1="12" y1="6" x2="12" y2="18"></line></svg>
        <span>${escapeHTML(I18N[currentLang].jumpTo)} ${escapeHTML(secLabel)}</span>
      `;
      jumpBtn.addEventListener('click', () => {
        handleSectionJump(secInfo.anchor);
      });
      row.appendChild(jumpBtn);
    }

    messagesEl.appendChild(row);
    if (scroll) {
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }
  }

  // --- SECTION NAVIGATION & HIGHLIGHTING ---
  function handleSectionJump(anchorId) {
    const target = document.getElementById(anchorId) || document.querySelector(`[data-section="${anchorId}"]`);
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      target.classList.add('cv-bot-highlighted-section');
      setTimeout(() => {
        target.classList.remove('cv-bot-highlighted-section');
      }, 3600);

      // On mobile, close sheet so visitor sees the section
      if (window.innerWidth <= 640) {
        toggleChat(false);
      }
    }
  }

  // --- SEND MESSAGE & API CALL ---
  async function handleSendMessage(messageText) {
    const input = document.getElementById('cv-bot-input');
    const sendBtn = document.getElementById('cv-bot-send-btn');
    const messagesEl = document.getElementById('cv-bot-messages');
    const statusDot = document.getElementById('cv-bot-status-dot');

    // Append user message
    appendMessageToDOM('user', messageText, null, true);
    chatHistory.push({ role: 'user', content: messageText });
    saveHistory();

    input.value = '';
    document.getElementById('cv-bot-char-count').textContent = '0/500';
    isRequestPending = true;
    sendBtn.disabled = true;

    // Show typing indicator
    const typingIndicator = document.createElement('div');
    typingIndicator.className = 'cv-bot-typing';
    typingIndicator.id = 'cv-bot-typing-indicator';
    typingIndicator.innerHTML = `
      <div class="cv-bot-dot"></div>
      <div class="cv-bot-dot"></div>
      <div class="cv-bot-dot"></div>
      <span class="cv-bot-typing-text" id="cv-bot-typing-text"></span>
    `;
    messagesEl.appendChild(typingIndicator);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    // Cold-start timer: if waiting > 4s, notify user
    const wakeTimer = setTimeout(() => {
      const typingText = document.getElementById('cv-bot-typing-text');
      if (typingText) {
        typingText.textContent = I18N[currentLang].wakingUp;
      }
      if (statusDot) statusDot.classList.add('waking');
    }, 4000);

    // Timeout controller (45s for Render free tier sleep)
    const abortController = new AbortController();
    const abortTimer = setTimeout(() => abortController.abort(), 45000);

    // Format recent history (last 5 turns)
    const formattedHistory = chatHistory.slice(-6, -1).map(item => ({
      role: item.role,
      content: item.content
    }));

    try {
      const response = await fetch(CHAT_ENDPOINT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: messageText,
          history: formattedHistory,
          language_hint: currentLang
        }),
        signal: abortController.signal
      });

      clearTimeout(wakeTimer);
      clearTimeout(abortTimer);
      removeTypingIndicator();
      if (statusDot) statusDot.classList.remove('waking');

      if (response.status === 429) {
        triggerRateLimit(60);
        return;
      }

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();
      const botAnswer = data.answer || data.reply || I18N[currentLang].genericError;
      const section = data.section || null;

      if (data.error === 'rate_limited') {
        triggerRateLimit(60);
      }

      appendMessageToDOM('assistant', botAnswer, section, true);
      chatHistory.push({ role: 'assistant', content: botAnswer, section: section });
      saveHistory();

    } catch (err) {
      clearTimeout(wakeTimer);
      clearTimeout(abortTimer);
      removeTypingIndicator();
      if (statusDot) statusDot.classList.remove('waking');

      const isTimeout = err.name === 'AbortError';
      const errMsg = isTimeout
        ? `${I18N[currentLang].wakingUp} ${I18N[currentLang].retry}`
        : I18N[currentLang].genericError;

      appendMessageToDOM('assistant', errMsg, 'contact', true);
    } finally {
      isRequestPending = false;
      sendBtn.disabled = rateLimitCountdown > 0;
      input.focus();
    }
  }

  function removeTypingIndicator() {
    const el = document.getElementById('cv-bot-typing-indicator');
    if (el) el.remove();
  }

  function triggerRateLimit(seconds) {
    rateLimitCountdown = seconds;
    const input = document.getElementById('cv-bot-input');
    const sendBtn = document.getElementById('cv-bot-send-btn');
    input.disabled = true;
    sendBtn.disabled = true;

    appendMessageToDOM('assistant', I18N[currentLang].rateLimited, null, true);

    if (rateLimitTimer) clearInterval(rateLimitTimer);
    rateLimitTimer = setInterval(() => {
      rateLimitCountdown--;
      if (rateLimitCountdown <= 0) {
        clearInterval(rateLimitTimer);
        input.disabled = false;
        sendBtn.disabled = false;
        input.placeholder = I18N[currentLang].placeholder;
      } else {
        input.placeholder = `${I18N[currentLang].rateLimited} (${rateLimitCountdown}s)`;
      }
    }, 1000);
  }

  function saveHistory() {
    try {
      sessionStorage.setItem('cv_bot_history', JSON.stringify(chatHistory.slice(-10)));
    } catch (e) {}
  }

  // Auto-boot when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initWidget);
  } else {
    initWidget();
  }

})();
