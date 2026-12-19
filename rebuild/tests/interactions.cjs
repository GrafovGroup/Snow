// All requests, including production-origin examples, are served from the local export.
const {chromium} = require('playwright');
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const root=path.resolve(__dirname,'../out/public'),screens=path.resolve(__dirname,'../previews');
const cases=['/','/fr','/cities','/fr/villes','/cities/toronto','/toronto/snow-removal','/services','/fr/services','/supplies','/equipment/rentals','/fr/montreal/deneigement','/fr/equipement/location/bobcat','/tenders/on','/resources','/resources/guides/roof-snow-load','/fr/ressources/couts/cout-deneigement','/crew','/fr/marche','/cabinet','/fr/contact','/quote','/fr/soumission','/privacy','/fr/conditions','/montreal/snow-forecast','/technology/weather-intelligence','/insurance','/about','/fr/a-propos'];
const screensFor={'1440/':'desktop','390/':'mobile','1280/fr':'french','1280/quote':'quote','390/fr/montreal/deneigement':'montreal','1280/services':'services'};
const issues=[];
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--disable-sync','--mute-audio','--host-resolver-rules=MAP * ~NOTFOUND']});
try{
const p=await b.newPage({serviceWorkers:'block'});
p.on('pageerror',e=>issues.push(e.message));
p.setDefaultTimeout(4000);
let sent=0;
const goto=async url=>{await p.goto('https://snow.ca'+url);await p.evaluate(()=>document.fonts.ready)};
await p.route('**/*',async route=>{
 const request=route.request(),url = new URL(request.url());
 if(url.origin!=='https://snow.ca'){issues.push(url.origin);return route.abort()}
 if(request.method()==='POST'){
   assert.equal(url.pathname,'/submit.php');
   sent++;
   const body=request.postDataBuffer().toString();
   assert.ok(body.includes('name="kind"'));
   if(body.includes('name="scope"')) assert.ok(body.includes('name="image_count"'));
   if(sent%2===1)return route.fulfill({status:422,json:{ok:false,code:'invalid',fields:['email'],message:'Review your email.'}});
   return route.fulfill({status:200,json:{ok:true}});
 }
 const file=path.join(root,url.pathname,path.extname(url.pathname)?'':'index.html');
 assert.ok(file.startsWith(root+path.sep));
 if(!fs.existsSync(file)){issues.push('missing '+url.pathname);return route.abort()}
 return route.fulfill({path:file});
});
if(process.argv.includes('--proofs'))fs.mkdirSync(screens,{recursive:true});
for(const width of [320,390,768,1024,1100,1280,1440]){
 await p.setViewportSize({width,height:width<650?844:960});
 for(const url of cases){
  await goto(url);
  let errors=await p.evaluate(()=>{
    const errors=[];
    if(document.documentElement.scrollWidth>innerWidth+1)errors.push('overflow '+document.documentElement.scrollWidth);
    if(!document.querySelector('main h1'))errors.push('heading');
    const brand=document.querySelector('.brand'),actions=document.querySelector('.head-actions');
    if(brand.getBoundingClientRect().right>actions.getBoundingClientRect().left)errors.push('nav');
    for(const img of document.images)if(img.loading!=='lazy'&&img.complete&&!img.naturalWidth)errors.push(img.src);
    return errors
  });
  if(errors.length)issues.push([width,url,errors]);
  const shot=screensFor[width+url];
  if(shot&&process.argv.includes('--proofs'))await p.screenshot({path:path.join(screens,shot+'.jpg'),quality:87});
 }
}
for(const width of [390,1280]){
 await p.setViewportSize({width,height:840});await goto('/');
 if(width<1000)await p.click('.burger');
 await p.locator('.navgroup summary').first().click();
 await p.locator('.navgroup a[href="/services"]').click();
 assert.equal(new URL(p.url()).pathname,'/services');
 await goto('/');
 await p.fill('.citybar input','montreal');
 await p.press('.citybar input','Enter');
 await p.waitForURL('https://snow.ca/cities/montreal');
 await p.click('.locale');
 await p.waitForURL('https://snow.ca/fr/villes/montreal');
 await goto('/cities');
 await p.fill('.ip-search input','toronto');
 assert.equal(await p.locator('[data-item]:visible').count(),1);
 await goto('/fr');
 await p.fill('.citybar input','quebec');
 await p.press('.citybar input','ArrowDown');await p.keyboard.press('Enter');
 await p.waitForURL('https://snow.ca/fr/villes/quebec');
 await goto('/');await p.click('a[href*="property_type=Commercial"]');
 assert.match(await p.inputValue('[name=property_type]'),/^Commercial/);
 await goto('/toronto/snow-removal');await p.locator('main a[href*="/quote?"]').first().click();
 assert.equal(await p.inputValue('[name=city]'),'Toronto');
}
for(const url of ['/quote','/fr/soumission','/contact','/fr/contact','/crew','/fr/equipage','/cabinet','/fr/cabinet','/marketplace','/fr/marche']){
 await goto(url);
 const fill=async(k,v)=>p.fill('[name="'+k+'"]',v);
 const form=p.locator('form.request');
 assert.equal(await form.count(),1);
 const kind=await form.getAttribute('data-kind');
 if(kind==='quote'){
  await fill('city','Montréal');await fill('postal','H2X 1Y4');await fill('address','1 Example');
  for(let n of ['property_type','scope'])await p.selectOption('[name='+n+']',{index:1});
  await fill('notes','Offline only test message');
  await p.setInputFiles('[type=file]',path.join(root,'apple-touch-icon.png'));
 }
 if(kind==='contact')await fill('message','Offline test');
 if(kind!=='notify')await fill('name','Preview');
 await fill('email','preview@example.invalid');
 await form.locator('[type=submit]').click();
 await p.waitForSelector('input[aria-invalid=true]');
 await fill('email','other@example.invalid');
 await form.locator('[type=submit]').click();
 await p.waitForSelector('.done [role=status]');
}
assert.equal(sent,20);
assert.deepEqual(issues,[]);
console.log(cases.length*7,'layout checks, mobile and desktop menus, city keyboard search, bilingual navigation, filters, quote selection and',sent,'mock POSTs passed');
}finally{await b.close()}
})().catch(e=>{console.error(e,issues.slice(0,10));process.exitCode=1})
