/**
 * Shared export actions used on both report pages.
 */
import { downloadMarkdown } from '../services/markdown-export.js';
import { downloadPdf } from '../services/pdf-export.js';
import { showToast } from './shell.js';

export function bindReportDownloads(scope, getReport) {
  scope.querySelectorAll('[data-download]').forEach(button => {
    button.addEventListener('click', async (event) => {
      event.preventDefault();
      const report = getReport(button);
      if (!report) { showToast('请先生成或选择一份报告'); return; }
      button.disabled = true;
      try {
        if (button.dataset.download === 'md') {
          downloadMarkdown(report);
          showToast('Markdown 报告已下载');
        } else {
          showToast('正在制作 PDF…');
          await downloadPdf(report);
          showToast('PDF 报告已下载');
        }
      } catch (error) {
        console.error('[SmartToken] Export failed', error);
        showToast('导出失败，请检查浏览器设置后重试');
      } finally {
        button.disabled = false;
      }
    });
  });
}
