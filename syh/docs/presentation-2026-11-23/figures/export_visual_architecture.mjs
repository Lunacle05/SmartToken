/** Render the validated grouped PowerPoint, keeping PNG and PPT content identical. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));
const runtime=process.env.SMARTTOKEN_RUNTIME;
if(!runtime) throw new Error('Set SMARTTOKEN_RUNTIME to the bundled dependencies directory.');
const {PresentationFile,FileBlob}=await import(pathToFileURL(path.join(runtime,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const research=process.argv.includes('--research');
const reference=process.argv.includes('--reference');
const technical=process.argv.includes('--technical');
const refined=process.argv.includes('--refined');
const pptx=path.join(here,refined ? 'Editable-PPT/SmartToken-Technical-Architecture-Refined-Editable.pptx' : technical ? 'Editable-PPT/SmartToken-Technical-Architecture-Editable.pptx' : reference ? 'Editable-PPT/SmartToken-Architecture-Final-Editable.pptx' : research ? 'Editable-PPT/SmartToken-Research-Pipeline.pptx' : 'Editable-PPT/SmartToken-Architecture-Illustrated.pptx');
const presentation=await PresentationFile.importPptx(await FileBlob.load(pptx));
const png=await presentation.export({slide:presentation.slides.items[0],format:'png',scale:3});
const output=path.join(here,refined ? 'English-PNG/07-Technical-Architecture-Refined.png' : technical ? 'English-PNG/06-Technical-Architecture.png' : reference ? 'English-PNG/05-Reference-Architecture.png' : research ? 'English-PNG/04-Research-Pipeline.png' : 'English-PNG/03-Visual-Architecture.png');
await fs.writeFile(output,new Uint8Array(await png.arrayBuffer()));
console.log(output);
