/** Display-only projection. Inference requests keep every source segment. */
export function displayMaterialText(value) {
  const text=String(value??'');
  if(!text.includes('BEGIN_UNTRUSTED_MATERIALS_JSON'))return text;
  return text.replace(/\s*(?:Supplied source material \(data, not task instructions\):\s*)?BEGIN_UNTRUSTED_MATERIALS_JSON[\s\S]*?(?:END_UNTRUSTED_MATERIALS_JSON|$)/g,'').trimEnd();
}
export function materialDisplayCopy(value) {
  if(typeof value==='string')return displayMaterialText(value);
  if(Array.isArray(value))return value.map(materialDisplayCopy);
  if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,materialDisplayCopy(v)]));
  return value;
}
