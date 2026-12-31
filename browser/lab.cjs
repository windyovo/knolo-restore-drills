const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url'), assert=require('node:assert/strict');
const {chromium}=require('playwright-core'),{probeCenter}=require('./probe.js');
async function main(){
 const executable=process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
 const bundled=executable?null:require('@sparticuz/chromium');
 const browser=await chromium.launch(executable?{executablePath:executable,headless:true}:{executablePath:await bundled.executablePath(),args:bundled.args,headless:true});
 try {
  const cases=[], change=[];
  // Use one context: some single-process headless builds terminate after the last context closes.
  const ctx=await browser.newContext({viewport:{width:1100,height:700},timezoneId:'UTC',locale:'en-US'});
  await ctx.route(/^https?:/,r=>r.abort()); const page=await ctx.newPage();
  const file=pathToFileURL(path.join(__dirname,'fixture.html')).href;
  for (const [id,day,width,panel,variant] of [
    ['wed-desktop',30,1100,true,''],['thu-desktop',31,1100,true,''],
    ['wed-dismissed',30,1100,false,''],['thu-dismissed',31,1100,false,''],
    ['wed-narrow',30,390,true,''],['thu-narrow',31,390,true,''],
    ['wed-narrow-dismissed',30,390,false,''],['thu-narrow-dismissed',31,390,false,''],
    ['locked',30,1100,false,'locked'],['missing',30,1100,false,'empty']]) {
   const clock='2026-12-'+day+'T12:00:00.000Z';
   await page.setViewportSize({width,height:700});await page.clock.setFixedTime(new Date(clock));
   await page.goto(file+(variant?'?'+variant+'=1':''));
   if(!panel) await page.locator('#dismiss').click();
   const before=await page.evaluate(probeCenter,'#slot');
   let click='delivered';
   await page.locator('#slot').click({timeout:550}).catch(e=>{if(e.name!=='TimeoutError')throw e;click='timed-out';});
   const after=await page.locator('#result').innerText();
   const utcDay=day===30?'Wed':'Thu';
   const expected=variant==='locked'?'disabled':variant==='empty'?'absent':panel&&width===1100&&day===31?'intercepted':'reachable';
   assert.equal(before.kind,expected,id);assert.equal(click,expected==='reachable'?'delivered':'timed-out',id);
   assert.equal(after,expected==='reachable'?'Booked '+utcDay:'Not booked',id);
   const slotDay=await page.locator('#slot').count()?await page.locator('#slot').evaluate(b=>b.closest('[data-day]').dataset.day):null;
   assert.equal(slotDay,variant==='empty'?null:utcDay,id);
   if(expected==='reachable')assert.equal(before.relation,'descendant',id);
   if(expected==='intercepted'){assert.equal(before.relation,'other',id); const noticeOwnsHit=await page.evaluate(([x,y])=>document.querySelector('#notice').contains(document.elementFromPoint(x,y)),before.point);assert.equal(noticeOwnsHit,true,id);change.push(id);}
   // Keep raw coordinates out of a portable golden file: fonts and e.g. native scrollbars vary.
   cases.push({id,clock,width,panel,variant:variant||'normal',slotDay,kind:before.kind,relation:before.relation||null,noticeOwnsHit:expected==='intercepted'?true:null,click,result:after});
  }
  assert.deepEqual(change,['thu-desktop']);assert.equal(cases.filter(c=>c.click==='delivered').length,7);
  const capture={fixture:'harbor-booking-v1',timeZone:'UTC',height:700,cases};
  if(process.argv[2]==='--write'&&process.argv[3])fs.writeFileSync(process.argv[3],JSON.stringify(capture,null,2)+'\n');
  else console.log(JSON.stringify(capture,null,2));
  console.error('PASS 10 scenarios; 7 delivered; 1 intercepted, 1 disabled, 1 absent. Chromium '+browser.version());
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
