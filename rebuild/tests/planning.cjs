// Isolated browser checks. Never call a live form, analytics endpoint or weather service.
const {chromium} = require('playwright');
const assert = require('node:assert/strict'), path = require('node:path'), fs = require('node:fs');
const root = path.resolve(__dirname,'../out/public');
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args:['--disable-background-networking','--disable-sync','--mute-audio','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND']});
  try {
    const p = await browser.newPage({serviceWorkers:'block'});
    const errors = [], records = [];
    p.on('pageerror', err => errors.push(err.message));
    p.setDefaultTimeout(4000);
    await p.route('**/*', async route => {
      const r = route.request(), u = new URL(r.url());
      assert.equal(u.origin,'https://snow.ca');
      if (u.pathname === '/metrics.php') {
        assert.equal(r.method(),'POST');
        records.push(r.postDataJSON());
        return route.fulfill({status:204});
      }
      assert.equal(r.method(),'GET');
      const file=path.join(root,u.pathname,path.extname(u.pathname)?'':'index.html');
      assert.ok(file.startsWith(root+path.sep) && fs.existsSync(file), u.pathname);
      return route.fulfill({path:file});
    });
    const go=async url => {await p.goto('https://snow.ca'+url); await p.evaluate(()=>document.fonts.ready);};
    const field=(id,name) => p.locator('#'+id+' [data-field="'+name+'"]');
    const fill=async (id,values) => {
      for (const [key,v] of Object.entries(values)) await field(id,key).fill(String(v));
    };
    const calculate=async id => {
      await p.locator('#'+id+' button[type=submit]').click();
      return p.locator('#'+id+' .pt-result').innerText();
    };
    const models='/resources/guides/best-snow-blower-2026';
    for(const width of [320,390,768,1280]) {
      await p.setViewportSize({width,height:850});
      for(const url of ['/tools','/fr/outils',models,'/fr/ressources/guides/meilleure-souffleuse-2026',
        '/resources/guides/best-snow-blower','/supplies/rock-salt','/tenders','/fr/appels-offres']) {
        await go(url);
        assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),width+' '+url);
        if (url.includes('2026')) assert.equal(await p.locator('#models .ed-ask').count(),6);
      }
    }
    await go('/tools');
    await fill('cost',{visit:'85.25',visits:10,season:800,extra:52.5});
    assert.match(await calculate('cost'),/Equal cost.*visit 10\./s);
    await fill('cost',{visits:11});
    assert.match(await calculate('cost'),/Seasonal saves \$85\.25/);
    await fill('salt',{kg:25,price:11,weight:1.01,bulk:250,bagFee:12,bulkFee:120});
    assert.match(await calculate('salt'),/\$90.50.*41 × 25 kg.*\$463.00.*\$372.50/s);
    await field('blower','snow').selectOption('heavy');
    assert.match(await calculate('blower'),/Two-stage/);
    await p.locator('#blower .pt-quote').click();
    assert.equal(await p.locator('input[name=source]').inputValue(),'/tools');
    assert.match(await p.locator('input[name=selection]').inputValue(),/Two-stage/);
    assert.equal(await p.locator('input[name=topic]').inputValue(),'snow-blowers');
    await go('/fr/outils');
    assert.match(await calculate('blower'),/une phase/);
    await go('/tenders');
    await fill('tracker',{ref:'Buyer A №45',due:'2027-02-21',url:'https://example.org/bid'});
    await p.locator('#tracker button[type=submit]').click();
    await go('/fr/appels-offres/on');
    assert.match(await p.locator('[data-bids]').innerText(),/Buyer A/);
    const getting=p.waitForEvent('download');
    await p.locator('[data-bids] button').first().click();
    const file=await getting;
    assert.match(fs.readFileSync(await file.path(),'utf8'),/DTSTART;VALUE=DATE:20270221\r\n/);
    await p.locator('[data-bids] button').last().click();
    await p.reload();
    assert.equal(await p.locator('[data-bids]').innerText(),'');
    await go('/toronto/snow-removal');
    await p.locator('main a[href$="#cost"]').click();
    await fill('cost',{visit:100,visits:10,season:955,extra:45});
    await calculate('cost');
    await p.locator('#cost .pt-quote').click();
    assert.equal(await p.locator('input[name=city]').inputValue(),'Toronto');
    assert.equal(await p.locator('input[name=source]').inputValue(),'/toronto/snow-removal');
    assert.ok(records.some(r=>r.event==='tender'));
    assert.ok(records.some(r=>r.event==='cost'));
    assert.ok(records.every(r=>Object.keys(r).sort().join(',')==='device,event,lang,path,topic'));
    assert.ok(!/Buyer|1\.01|85\.25|2027-02-21|example.org|selection|\?/.test(JSON.stringify(records)));
    assert.deepEqual(errors,[]);
    console.log('32 layout checks, 12 model actions, bilingual selectors, exact crossover, delivered pricing, calendar, local storage and counters passed.');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
