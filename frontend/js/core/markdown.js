/**
 * Tiny safe inline-Markdown renderer for chat messages.
 * Escape user/model HTML first. Only format emphasis and inline code.
 * For full CommonMark, replace with a trusted renderer + DOM sanitizer.
 */
import { escapeHtml } from './utils.js';

export function safeInlineMarkdown(input) {
  return escapeHtml(input)
    .replace(/`([^`\n]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^\n*]+)\*\*/g, '<strong>$1</strong>');
}
