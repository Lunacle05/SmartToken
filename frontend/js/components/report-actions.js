/**
 * Shared export actions used on both report pages.
 */
import { downloadMarkdown } from '../services/markdown-export.js';
import { downloadPdf } from '../services/pdf-export.js';
import { showToast } from './shell.js';
import {getLanguage} from '../core/i18n.js';
import {prepareReportLanguage} from '../services/report-language.js';

export function bindReportDownloads(scope, getReport) {
  scope.querySelectorAll('[data-download]').forEach(button => {
    button.addEventListener('click', async (event) => {
      event.preventDefault();
      button.disabled = true;
      const language=getLanguage();
      try {
        const report = getReport(button);
        if (!report) { showToast('请先生成或选择一份报告'); return; }
        const localized=await prepareReportLanguage(report,language);
        let filename;
        if (button.dataset.download === 'md') {
          filename=downloadMarkdown(localized,language);
        } else {
          showToast('正在制作 PDF…');
          filename=await downloadPdf(localized,{language});
        }
        showToast(`已发起下载：${filename}。请在浏览器下载记录（Ctrl+J）查看。`,6000);
      } catch (error) {
        console.error('[SmartToken] Export failed', error);
        showToast(error.message||'报告导出失败，请重试。',6000);
      } finally {
        button.disabled = false;
      }
    });
  });
}
