// Run against a local static server with Playwright and Chromium.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
 try {
 for(const width of [320,390,1280]){
 const page=await browser.newPage({viewport:{width,height:800},locale:'en-US',ignoreHTTPSErrors:true});
 page.setDefaultTimeout(6000);
 page.on('pageerror',error=>console.error(error.message));
 page.on('requestfailed',req=>console.error(req.url().slice(0,75),req.failure().errorText));
 await page.goto(process.env.GURUMAP_TEST_URL||'http://127.0.0.1:8139/',{waitUntil:'domcontentloaded'});
 const click=s=>page.locator(s).click();
 async function change(id,lang){
   const btn='#'+id+' .popup-lang button[lang="'+lang+'"]';
   await click(btn);
   assert.equal(await page.locator(btn).getAttribute('aria-pressed'),'true');
   assert.equal(await page.locator('html').getAttribute('lang'),lang);
   assert(await page.locator('#'+id).isVisible());
   assert(await page.locator('#'+id).evaluate(el=>el.scrollWidth<=el.clientWidth+1));
 }
 await change('welcome-modal','ko');
 await click('#welcome-quick');
 for(const ticker of ['NVDA','AMD','AAPL']){
   await page.fill('#quick-search',ticker);
   await click('#quick-list button:has(strong:text-is("'+ticker+'"))');
 }
 await page.fill('#quick-search','SOXL');
 await change('quick-dialog','en');
 assert.equal(await page.inputValue('#quick-search'),'SOXL');
 assert.equal(await page.locator('#quick-chips button').count(),3);
 await click('#quick-submit');
 await page.waitForSelector('#share-card-modal:not(.hidden)');
 assert.equal(await page.locator('#share-roast').getAttribute('aria-pressed'),'true');
 await page.evaluate(()=>{
   Object.defineProperty(navigator,'canShare',{configurable:true,value:()=>true});
   Object.defineProperty(navigator,'share',{configurable:true,value:async ({files,text})=>{
     window.shared=[files[0].type,files[0].size,text];
   }});
 });
 await click('#share-friend');
 const [type,size,text]=await page.evaluate(()=>window.shared);
 assert.equal(type,'image/png');assert(size>0 && text.includes('GuruMap'));
 await click('#share-classic');
 const ready=()=>page.waitForSelector('#btn-download-persona-png:enabled');
 await ready();
 const snapshot=()=>page.evaluate(()=>document.querySelector('canvas#persona-share-canvas').toDataURL());
 const initial=await snapshot();
 await change('share-card-modal','ko');await ready();
 assert.notEqual(await snapshot(),initial);
 await click('#share-roast');await ready();await click('#share-next');await ready();
 const roast=await snapshot();
 await change('share-card-modal','en');await ready();
 assert.notEqual(await snapshot(),roast);
 await change('share-card-modal','ko');await ready();
 assert.equal(await snapshot(),roast);
 await click('#share-details');
 assert(await page.locator('#share-card-modal').isHidden());
 await click('#btn-open-share-card');
 await ready();
 assert.equal(await page.locator('#share-roast').getAttribute('aria-pressed'),'true');
 await page.reload({waitUntil:'domcontentloaded'});
 await page.waitForSelector('#welcome-modal .popup-lang [lang=ko][aria-pressed=true]');
 console.log(width,'passed');await page.close();
 }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
