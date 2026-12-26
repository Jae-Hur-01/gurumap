const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({channel:'chrome'});
  try {
    const page = await browser.newPage({viewport:{width:360,height:780}});
    page.on('pageerror', e=>console.error(e.message));
    await page.goto('http://127.0.0.1:8140/', {waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>!document.body.classList.contains('feed-pending'),null,{timeout:20000});
    const result = await page.evaluate(async()=>{
      state.matchPreview=quickRows(['NVDA','AMD','MSFT'],quickCatalog());
      const cards=[];
      for (const lang of ['en','ko']) {
        state.lang=lang;
        renderAll();
        document.querySelector('#legend-choices button').click();
        if (!document.querySelector('#legend-result').textContent.includes(lang==='ko'?'린치':'Lynch')) throw Error('Archive');
        for (const mode of ['roast','classic']) {
          await renderShare(mode);
          const canvas=document.querySelector('#persona-share-canvas');
          cards.push(canvas.toDataURL().length);
        }
      }
      for (const src of Object.values(investorArt)) {
        const img=new Image();
        img.src=src;
        await img.decode();
      }
      return {cards,count:ALL_ENTITIES.length,official:FILING_ENTITIES.filter(investor=>filingMatch({investor})).map(e=>e.id)};
    });
    console.log(result);
    assert.equal(result.cards.length,4);
    assert(result.cards.every(size=>size>20000));
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
