/** Render the two reviewed Markdown outlines as self-contained HTML documents. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const modulePath = process.argv[2];
if (!modulePath) throw new Error('Pass the installed marked module path as the first argument.');
const { marked } = await import(pathToFileURL(path.resolve(modulePath)).href);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const stems = ['TREATMENTRX_DISCUSSION_OUTLINE_EN_20261023', 'TREATMENTRX_DISCUSSION_OUTLINE_BILINGUAL_20261023'];
const escape = value => value.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
const styles = `
:root{--ink:#172b3a;--muted:#536776;--navy:#122c3b;--teal:#127b78;--line:#dbe4e8;--paper:#fff;--wash:#f3f7f8}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:30px}body{margin:0;background:var(--wash);color:var(--ink);font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif}
a{color:#096c79;text-decoration-thickness:1px;text-underline-offset:3px}a:hover{color:#043f49}a:focus-visible,button:focus-visible{outline:3px solid #e6ac46;outline-offset:4px}
.topbar{background:var(--navy);color:#fff;padding:18px 32px;display:flex;gap:20px;align-items:center;justify-content:space-between}.brand{font-weight:750;font-size:21px;letter-spacing:-.5px}.edition{font-size:12px;letter-spacing:1.3px;text-transform:uppercase;opacity:.78}.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center}.tools a,.tools button{color:#fff;border:1px solid #72909c;border-radius:6px;background:transparent;padding:7px 12px;font:inherit;font-size:13px;text-decoration:none;cursor:pointer}
.layout{max-width:1580px;margin:auto;display:grid;grid-template-columns:270px minmax(0,1fr);gap:32px;padding:32px}.sidebar{position:sticky;top:26px;align-self:start;max-height:calc(100vh - 52px);overflow:auto;padding:12px 0 20px}.nav-label{font-size:11px;letter-spacing:1.8px;font-weight:750;color:var(--muted);margin:0 0 14px}.sidebar a{display:block;padding:9px 12px;border-left:2px solid var(--line);font-size:13px;line-height:1.5;text-decoration:none;color:var(--muted)}.sidebar a:hover{border-color:var(--teal);color:var(--teal);background:#e8f1f2}.sidebar .source{font-size:12px;margin-top:24px;color:var(--muted)}
main{min-width:0;background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:44px 48px;box-shadow:0 6px 30px #19374606}h1{font-size:34px;line-height:1.2;letter-spacing:-.8px;margin:0 0 22px;max-width:850px}h2{font-size:24px;line-height:1.35;margin:48px 0 20px;padding-top:24px;border-top:2px solid var(--line);letter-spacing:-.35px}h3{font-size:18px;line-height:1.5;margin:30px 0 14px}p{margin:12px 0 18px}strong{font-weight:700}ul,ol{padding-left:25px;margin:14px 0 24px}li{margin:9px 0;padding-left:3px}li::marker{color:var(--teal);font-weight:650}
blockquote{border-left:4px solid var(--teal);background:#eff8f7;margin:24px 0;padding:16px 23px;border-radius:0 8px 8px 0}blockquote p{margin:8px 0}code{font: .86em/1.5 "SFMono-Regular",Consolas,monospace;background:#edf2f4;padding:2px 5px;border-radius:4px;overflow-wrap:anywhere}pre{padding:23px;background:var(--navy);color:#edf8fa;border-radius:8px;overflow:auto;font-size:12px;line-height:1.7}pre code{background:none;padding:0;color:inherit;white-space:pre;overflow-wrap:normal;font-size:inherit}
.table-wrap{overflow-x:auto;margin:22px 0 30px;border:1px solid var(--line);border-radius:8px}table{border-collapse:collapse;width:100%;font-size:13px;line-height:1.65}th{background:#eaf2f4;text-align:left;color:#153e4b;font-weight:700}td,th{padding:13px 14px;border-bottom:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}tbody tr:last-child td{border-bottom:0}tbody tr:nth-child(even){background:#f8fafb}th:first-child{min-width:135px}td:first-child{font-weight:550}table code{font-size:11px}footer{border-top:1px solid var(--line);margin-top:40px;padding-top:18px;font-size:11px;color:var(--muted);overflow-wrap:anywhere}.skip{position:absolute;left:-9999px}.skip:focus{left:16px;top:10px;z-index:2;background:white;padding:10px}
@media(min-width:1500px){main{padding:52px 60px}}@media(max-width:1050px){.layout{grid-template-columns:220px minmax(0,1fr);gap:20px;padding:24px}main{padding:32px 26px}.topbar{padding:16px 24px}}@media(max-width:760px){.layout{display:block;padding:16px}.sidebar{position:static;max-height:none;padding:4px 0 18px}.sidebar nav{display:grid;grid-template-columns:1fr 1fr;gap:2px}.sidebar .source{display:none}main{padding:28px 20px}h1{font-size:28px}h2{font-size:22px}.topbar{align-items:flex-start;padding:16px;flex-direction:column;gap:12px}table{min-width:640px}pre{font-size:11px}}
@media print{@page{size:A4 landscape;margin:13mm}body{background:white;font-size:10pt;line-height:1.5}.topbar,.sidebar,.skip{display:none}.layout{display:block;max-width:none;padding:0}main{padding:0;border:0;box-shadow:none}h1{font-size:23pt}h2{font-size:16pt;margin-top:22pt;padding-top:12pt;break-after:avoid}h3{font-size:12pt;break-after:avoid}p,li{orphans:3;widows:3}.table-wrap{overflow:visible;border-radius:0}table{font-size:8.5pt;min-width:0}td,th{padding:7px 9px}thead{display:table-header-group}tr{break-inside:avoid}pre{white-space:pre-wrap;overflow:visible;background:#f2f5f6;color:#172b3a;font-size:8pt;break-inside:avoid}pre code{white-space:pre-wrap}blockquote{break-inside:avoid}a{color:inherit}footer{font-size:8pt}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
`;

for (const [index, stem] of stems.entries()) {
  const bilingual = index === 1;
  const source = path.join(root, 'docs', `${stem}.md`);
  const markdown = fs.readFileSync(source, 'utf8');
  const hash = createHash('sha256').update(markdown).digest('hex');
  const toc = [];
  let number = 0;
  let content = marked.parse(markdown, { gfm: true });
  // The English edition is standalone, without cross-language navigation.
  if (!bilingual) content = content.replace(/\nCompanion: <a href="TREATMENTRX_DISCUSSION_OUTLINE_BILINGUAL_20261023\.md">English–Chinese version<\/a>\./, '');
  content = content.replace(/<h([123])>([\s\S]*?)<\/h\1>/g, (_, depth, text) => {
    const id = `section-${++number}`;
    if (depth === '2') toc.push(`<a href="#${id}">${text}</a>`);
    return `<h${depth} id="${id}">${text}</h${depth}>`;
  });
  content = content.replace(/<table>/g, '<div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable discussion table"><table>')
    .replace(/<\/table>/g, '</table></div>');
  for (const name of stems) content = content.replaceAll(`href="${name}.md"`, `href="${name}.html"`);
  const title = bilingual ? 'TreatmentRx discussion outline — English / 中文' : 'TreatmentRx discussion outline — English';
  const html = `<!doctype html>
<html lang="${bilingual ? 'zh-CN' : 'en'}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><meta name="description" content="TreatmentRx architecture, layer status, workflows, research evidence and decisions for discussion, October 23, 2026."><title>${escape(title)}</title><style>${styles}</style></head>
<body><a class="skip" href="#content">${bilingual ? '跳转至正文 / Skip to content' : 'Skip to content'}</a>
<header class="topbar"><div><div class="brand">TreatmentRx</div><div class="edition">Discussion notes · 23 October 2026</div></div><div class="tools">${bilingual ? `<a href="${stems[0]}.html">English edition</a>` : ''}<a href="${stem}.md">Markdown</a><button type="button" onclick="window.print()">${bilingual ? '打印 / Save PDF' : 'Print / Save PDF'}</button></div></header>
<div class="layout"><aside class="sidebar"><p class="nav-label">${bilingual ? 'CONTENTS / 目录' : 'CONTENTS'}</p><nav aria-label="${bilingual ? '目录 / Contents' : 'Contents'}">${toc.join('\n')}</nav><p class="source">${bilingual ? '代码与结果审阅快照<br>Repository snapshot' : 'Code and results reviewed<br>Repository snapshot'} <code>9757b81</code></p></aside>
<main id="content">${content}<footer>${bilingual ? '由配套 Markdown 生成，正文内容一致。' : 'Generated from the accompanying Markdown; body content preserved.'}<br>Source: ${stem}.md<br>SHA-256: ${hash}</footer></main></div></body></html>\n`;
  const output = path.join(root, 'docs', `${stem}.html`);
  fs.writeFileSync(output, html);
  console.log(`${output} (${toc.length} sections)`);
}
