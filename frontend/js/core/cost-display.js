/** Prices remain USD in records/optimization. Conversion is presentation only. */
import {getLanguage} from './i18n.js';
export const USD_CNY_REFERENCE=Object.freeze({rate:6.7111,date:'2026-11-24',
  source:'https://www.cfets-nex.com.cn/Cms_Data/Contents/Site2019/Folders/Daily/~contents/67A28L63HPWE4MHA/1124fx.pdf',
  basis:'CFETS daily USD/CNY reference; display only, not a live settlement rate'});
export function currencyCode(language=getLanguage()){return language==='en'?'USD':'RMB';}
export function currencyNote(language=getLanguage()){
  return language==='en'?'Prices in USD.':`人民币参考换算：1 USD = ${USD_CNY_REFERENCE.rate} RMB（${USD_CNY_REFERENCE.date}）；非实时结算汇率。`;
}
function money(value,digits,language){return language==='en'?'$'+value.toFixed(digits):'RMB '+(value*USD_CNY_REFERENCE.rate).toFixed(digits);}
export function isUnpricedLocal(value) {
  return value?.cost_basis === 'local_compute_unpriced';
}
export function displayCost(value, basis, language=getLanguage()) {
  const tag = typeof basis === 'string' ? basis : basis?.cost_basis;
  if (tag === 'local_compute_unpriced') return language==='en'?'Unpriced':'未核算';
  return typeof value === 'number' && Number.isFinite(value) ? money(value,8,language) : '—';
}
export function displayPerMillion(value,language=getLanguage()) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0
    ? money(value,value >= 1 ? 2 : 4,language) : '—';
}
