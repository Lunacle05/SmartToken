/** Native editable architecture slide, reconstructed from our vector source. */
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../../../..');
const runtime = process.env.SMARTTOKEN_RUNTIME;
const skill = process.env.SMARTTOKEN_PRESENTATION_SKILL;
if (!runtime || !skill) throw new Error('Set SMARTTOKEN_RUNTIME and SMARTTOKEN_PRESENTATION_SKILL to the bundled runtime and presentation skill directories.');
process.env.RUNTIME_NODE_MODULES ??= path.join(runtime, 'node/node_modules');
const python = path.join(runtime, 'python/python.exe');
const { Presentation, PresentationFile } = await import(pathToFileURL(path.join(runtime, 'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const { finalizePresentation } = await import(pathToFileURL(path.join(skill, 'container_tools/artifact_tool_utils.mjs')).href);
const visual = process.argv.includes('--visual');
const research = process.argv.includes('--research');
const reference = process.argv.includes('--reference');
const refined = process.argv.includes('--refined');
const technical = refined || process.argv.includes('--technical');
const build = path.join(repo, refined ? 'syh/logs/technical-architecture-refined' : technical ? 'syh/logs/technical-architecture' : reference ? 'syh/logs/reference-architecture' : research ? 'syh/logs/research-pipeline' : visual ? 'syh/logs/editable-visual-architecture' : 'syh/logs/editable-architecture');
const out = path.join(here, 'Editable-PPT');
await fs.mkdir(build, { recursive: true });
await fs.mkdir(out, { recursive: true });
const dataFile = path.join(build, 'source.json');
const both = process.argv.includes('--both');
const presentation = Presentation.create({ slideSize: { width: 1920, height: 1080 } });
for (const diagram of refined ? ['07-Technical-Architecture-Refined'] : technical ? ['06-Technical-Architecture'] : reference ? ['05-Reference-Architecture'] : research ? ['04-Research-Pipeline'] : visual ? ['03-Visual-Architecture'] : both ? ['01-System-Architecture', '02-Level-1-DFD'] : ['01-System-Architecture']) {
execFileSync(python, [path.join(here, 'editable_architecture_source.py'), path.join(repo, `syh/logs/english-diagrams/${diagram}.svg`), dataFile]);
const data = JSON.parse(await fs.readFile(dataFile, 'utf8'));
const slide = presentation.slides.add();
slide.background.fill = '#FFFFFF';
if(reference || technical){
  const assetDir=path.join(here,'assets/model-brands');
  const sources=JSON.parse(await fs.readFile(path.join(assetDir,'sources.json'),'utf8'));
  slide.speakerNotes.text='SmartToken system architecture. Model families shown are examples in llc/data/dl/catalog.json, not a claim that every family is a current YJR routing candidate or has been executed. The integrated planner uses Qwen3-8B reference tokens for cross-model proxy quotes; quality is historical reference evidence from the routing catalogue. ML uses local V5/E5 features and dimension-specific heads, not the DL MiniLM encoder. Task splitting includes ML and rule fallback; split subtasks are classified again. Diagram graphs, heatmap cells, frontier points and allocations are illustrative, not measurements or a claim of different winning strategies. Delivery depicts selected planning reports and snapshots; the repository also retains Workflow Runner/Adapter execution interfaces. See ARCHITECTURE_CONTENT_MAP.md for source boundaries.\n\nBrand marks: Lobe Icons static PNG package 2.12.0; Meta mark denotes Llama family. Sources:\n'+sources.filter(s=>s.file.endsWith('.png')).map(s=>s.resolved_source).join('\n')+'\nThese identify model/provider families, not endorsement.\n\n'+await fs.readFile(path.join(assetDir,'LICENSE'),'utf8');
}
let count = 0;
const shift = diagram.startsWith('01') ? 70 : 0;
for (let i = 0; i < data.length; i++) {
  const e = data[i];
  const name = `${++count}-${e.kind}-${e.text ?? ''}`;
  if (e.kind === 'rect') {
    slide.shapes.add({ geometry: e.rx && Number(e.rx) ? 'roundRect' : 'rect', name,
      position: { left: +e.x, top: +e.y - shift, width: +e.width, height: +e.height },
      fill: e.fill, line: { style:e['stroke-dasharray']?'dashed':'solid', fill: e.stroke, width: e.stroke === 'none' ? 0 : +(e['stroke-width'] ?? 2) },
      ...(e.rx && +e.rx ? { borderRadius: +e.rx } : {}) });
  } else if (e.kind === 'image') {
    slide.images.add({blob:new Uint8Array(await fs.readFile(e.href)),contentType:'image/png',alt:path.basename(e.href),fit:'contain',position:{left:+e.x,top:+e.y-shift,width:+e.width,height:+e.height}});
  } else if (e.kind === 'text') {
    const size = +e['font-size'];
    const width = e.textWidth + 16;
    const x = +e.x;
    const anchor = e['text-anchor'];
    const text = slide.shapes.add({ geometry: 'textbox', name,
      position: { left: anchor === 'middle' ? x - width / 2 : anchor === 'end' ? x - width : x,
        top: +e.y - shift - size * 1.03, width, height: size * 1.5 },
      fill: 'none', line: { fill: 'none', width: 0 } });
    text.text = e.text;
    text.text.style = { fontFamily: 'Arial', fontSize: size, bold: true, color: e.fill,
      alignment: anchor === 'middle' ? 'center' : anchor === 'end' ? 'right' : 'left',
      verticalAlignment: 'middle', insets: 0, wrap: false };
  } else if (e.kind === 'polyline') {
    const points = e.points.split(' ').map(p => p.split(',').map(Number));
    let arrow = false;
    const next = data[i + 1];
    if (next?.kind === 'polyline') {
      const pts = next.points.split(' ').map(p => p.split(',').map(Number));
      const last = points.at(-1);
      if (pts.length === 3 && pts[1][0] === last[0] && pts[1][1] === last[1]) {
        arrow = true; i++;
      }
    }
    for (let j = 1; j < points.length; j++) {
      const [x1, y1] = points[j - 1], [x2, y2] = points[j];
      const reverse = x2 < x1 || (x2 === x1 && y2 < y1);
      const connector = slide.shapes.add({ geometry: 'connector', kind: 'straight', name,
        position: { left: Math.min(x1, x2), top: Math.min(y1, y2) - shift,
          width: Math.abs(x2 - x1), height: Math.abs(y2 - y1),
          verticalFlip: (x2-x1)*(y2-y1)<0 },
        line: { fill: e.stroke, width: +(e['stroke-width'] ?? 2.5) },
        ...(arrow && j === points.length - 1 ? { [reverse ? 'head' : 'tail']: { type: 'arrow', width: 'med', length: 'med' } } : {}) });
      connector.bringToFront();
    }
  }
}
const preview = await presentation.export({ slide, format: 'png', scale: 1 });
await fs.writeFile(path.join(build, `${diagram}-preview.png`), new Uint8Array(await preview.arrayBuffer()));
}
const candidatePath = path.join(build, 'candidate.pptx');
await (await PresentationFile.exportPptx(presentation)).save(candidatePath);
const groupedPath = path.join(build, 'grouped.pptx');
execFileSync(python, [path.join(here, 'group_editable_diagrams.py'), candidatePath, groupedPath, ...(refined ? ['--technical','--refined'] : technical ? ['--technical'] : research ? ['--research'] : visual || reference ? ['--visual'] : [])]);
const finalPath = path.join(out, refined ? 'SmartToken-Technical-Architecture-Refined-Editable.pptx' : technical ? 'SmartToken-Technical-Architecture-Editable.pptx' : reference ? 'SmartToken-Architecture-Final-Editable.pptx' : research ? 'SmartToken-Research-Pipeline.pptx' : visual ? 'SmartToken-Architecture-Illustrated.pptx' : both ? 'SmartToken-Architecture-DFD-Editable-Grouped.pptx' : 'SmartToken-System-Architecture-Editable-Grouped.pptx');
const result = await finalizePresentation({ workspaceDir: repo, candidatePath: groupedPath, finalPath,
  pythonExecutable: python,
  integrityValidatorPath: path.join(skill, 'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath: path.join(skill, 'container_tools/inspect_presentation_layout_geometry.py'),
  explicitTotalSlideCount: both ? 2 : 1, requiredNativeTableOwnerSlides: [], requiredNativeChartOwnerSlides: [],
  layoutArgs: ['--expected-slide-size-emu', '18288000,10287000', '--validate-heading-fit'],
  fontPolicy: { basis: 'design', families: ['Arial'] }, verifyArtifactToolImport: true,
  receiptPath: path.join(build, `${path.basename(finalPath)}.${Date.now()}.validation.json`) });
console.log(JSON.stringify(result));
