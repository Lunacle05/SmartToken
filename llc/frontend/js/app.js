/**
 * SmartSpace entry point.
 * Every page shares shell / CSS / data model; individual page code is isolated.
 */
import { renderShell } from './components/shell.js';
import { initChatPage } from './pages/chat-page.js';
import { initReportsPage } from './pages/reports-page.js';
import { initReportDetailPage } from './pages/report-detail-page.js';
import { initPipelinePage } from './pages/pipeline-page.js';
import { initRecommendationPage } from './pages/recommendation-page.js';

const routes = {
  chat: initChatPage,
  reports: initReportsPage,
  'report-detail': initReportDetailPage,
  pipeline: initPipelinePage,
  recommendations: initRecommendationPage
};
const page = document.body.dataset.page || 'chat';
renderShell(page);
(routes[page] || routes.chat)();
