// Render a brand page to frames and an mp4.
//   node render.cjs <brand>            -> media/<brand>.mp4 + media/<brand>-first-frame.jpg
//   node render.cjs <brand> --first    -> only media/<brand>-first-frame.jpg (for first-frame review)
//   node render.cjs <brand> --check    -> 361 frames at 1x in frames/check-<brand> (for check_motion.py)
// The page exposes window.render(t); every card is a pure function of t, so frames
// can be rendered out of order and in parallel. L = 12 s loop, 30 fps.
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');const {execFileSync}=require('child_process');
const brand=process.argv[2];const check=process.argv.includes('--check');const first=process.argv.includes('--first');
if(!brand){console.error('usage: node render.cjs <brand> [--check]');process.exit(1)}
const page=path.join(__dirname,'out',brand+'.html');if(!fs.existsSync(page)){console.error('missing',page,'- run python3 build.py first');process.exit(1)}
const FPS=30,N=check?361:first?1:360,scale=check?1:2,W=4;
const dir=path.join(__dirname,'frames',(check?'check-':'')+brand);fs.rmSync(dir,{recursive:true,force:true});fs.mkdirSync(dir,{recursive:true});
(async()=>{
 // one browser per worker: several pages in one headless browser can paint incomplete frames
 await Promise.all([...Array(W)].map(async(_,w)=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1350},deviceScaleFactor:scale});
  const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto('file://'+page);await p.evaluate(()=>document.fonts.ready);
  for(let i=w;i<N;i+=W){await p.evaluate(t=>render(t),i/FPS);await p.screenshot({path:path.join(dir,String(i).padStart(4,'0')+'.png')})}
  if(errs.length)throw new Error(errs.join('; '));
  if(check&&w===0){const r=await p.evaluate(()=>[...document.querySelectorAll('.c')].map(e=>{const b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height].map(Math.round)}));fs.writeFileSync(path.join(dir,'rects.json'),JSON.stringify(r))}
  await b.close()}));
 if(check){console.log('check frames ->',dir);return}
 const media=path.join(__dirname,'media');fs.mkdirSync(media,{recursive:true});
 if(!first)execFileSync('ffmpeg',['-y','-loglevel','error','-framerate',String(FPS),'-i',path.join(dir,'%04d.png'),'-vf','scale=1080:1350:flags=lanczos','-c:v','libx264','-preset','slow','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',path.join(media,brand+'.mp4')]);
 execFileSync('ffmpeg',['-y','-loglevel','error','-i',path.join(dir,'0000.png'),'-q:v','3',path.join(media,brand+'-first-frame.jpg')]);
 console.log('->',path.join(media,first?brand+'-first-frame.jpg':brand+'.mp4'))})().catch(e=>{console.error(e);process.exit(1)});
