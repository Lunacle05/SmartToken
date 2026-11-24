/* Headless DOM-contract smoke: locale toggles in both directions and preserves task text. */
import assert from 'node:assert/strict';
import {setLanguage,applyLanguage,getLanguage} from '../js/core/i18n.js';
const text=(value,parentElement)=>({nodeType:3,nodeValue:value,parentElement});
function element(nodes=[],attributes={}){
  const el={nodeType:1,childNodes:[],attributes:{...attributes},
    matches:()=>false,closest:()=>null,
    hasAttribute(name){return name in this.attributes},
    getAttribute(name){return this.attributes[name]},
    setAttribute(name,value){this.attributes[name]=value},
    textContent:'',dataset:{}};
  el.childNodes=nodes.map(n=>{const t=text(n,el);return t});
  return el;
}
const title=element(['任务工作台']);
const report=element(['最终方案报告']);
const original=element(['分析订单数据并报告']);
original.matches=selector=>selector.includes('[data-i18n-skip]');
const button=element(['中文 / EN']);button.setAttribute('id','language-toggle');
const body=element();body.childNodes=[title,report,original,button];
const kv=new Map();
globalThis.window={localStorage:{getItem:key=>kv.get(key)||null,setItem:(key,val)=>kv.set(key,val)},dispatchEvent:()=>{}};
globalThis.document={body,documentElement:{lang:'zh-CN'},getElementById:key=>key==='language-toggle'?button:null};
setLanguage('en');
assert.equal(getLanguage(),'en');
assert.equal(title.childNodes[0].nodeValue,'Task Workspace');
assert.equal(report.childNodes[0].nodeValue,'Final Plan Report');
assert.equal(original.childNodes[0].nodeValue,'分析订单数据并报告');
assert.equal(document.documentElement.lang,'en');
assert.equal(button.textContent,'EN / 中文');
setLanguage('zh');
assert.equal(title.childNodes[0].nodeValue,'任务工作台');
assert.equal(report.childNodes[0].nodeValue,'最终方案报告');
assert.equal(document.documentElement.lang,'zh-CN');
assert.equal(button.textContent,'中文 / EN');
console.log('V5.8.5: locale toggle, saved language, original task integrity and reversal PASS');
