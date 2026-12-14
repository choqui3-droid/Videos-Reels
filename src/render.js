// Renderiza los fotogramas del canvas con Chromium headless y los envía a FFmpeg.
// Uso: node render.js timeline.json salida.mp4            (vídeo completo, sin audio)
//      node render.js timeline.json --preview dir t1 t2 ... (PNG sueltos para QA)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');

(async () => {
  const [tlPath, out, ...rest] = process.argv.slice(2);
  const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('console', m => console.log('[page]', m.text()));
  page.on('pageerror', e => { console.error('[pageerror]', e); process.exit(1); });
  await page.goto('file://' + path.resolve(__dirname, 'render.html'));
  await page.evaluate(t => window.setTimeline(t), tl);
  if (!(await page.evaluate(() => window.fontsReady()))) throw new Error('fuentes no cargadas');
  const clip = { x: 0, y: 0, width: 1080, height: 1920 };

  if (out === '--preview') {
    const [dir, ...times] = rest; fs.mkdirSync(dir, { recursive: true });
    for (const t of times) {
      await page.evaluate(t => window.renderFrame(t), parseFloat(t));
      await page.screenshot({ path: path.join(dir, `t_${parseFloat(t).toFixed(2)}.png`), clip });
    }
    await browser.close(); return;
  }
  const fps = tl.fps, n = Math.round(tl.duration * fps);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => window.renderFrame(t), i / fps);
    const buf = await page.screenshot({ clip, type: 'png' });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 60 === 0) console.log(`frame ${i}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end();
  await new Promise(r => ff.on('close', r));
  await browser.close();
  console.log('listo', out);
})();
