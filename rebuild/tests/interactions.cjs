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
const endpoint='https://formspree.io/f/xqpbdvav',preview='http://127.0.0.1:8798';
let sent=0,reply;
const formsOnly=process.argv.includes('--forms-only');
const goto=async url=>{await p.goto('https://snow.ca'+url);await p.evaluate(()=>document.fonts.ready)};
await p.route('**/*',async route=>{
 const request=route.request(),url = new URL(request.url());
 if(url.href===endpoint){
   const headers={'Access-Control-Allow-Origin':'https://snow.ca'};
   assert.equal(request.method(),'POST');
   assert.equal(request.headers().accept,'application/json');
   assert.match(request.headers()['content-type'],/^multipart\/form-data; boundary=/);
   sent++;
   const body=request.postDataBuffer().toString();
   for(const key of ['kind','locale','page','_gotcha','_subject','email']) assert.ok(body.includes('name="'+key+'"'),key);
   assert.match(body,/name="_subject"\r\n\r\nSnow.ca \| /);
   assert.match(body,/name="_gotcha"\r\n\r\n\r\n/);
   const urlPath=new URL(p.url()).pathname,fr=urlPath.startsWith('/fr/');
   assert.ok(body.includes('name="page"\r\n\r\n'+urlPath));
   assert.ok(body.includes('name="locale"\r\n\r\n'+(fr?'fr':'en')));
   if(body.includes('name="scope"')){
     assert.ok(body.includes('name="images[]"; filename="apple-touch-icon.png"'));
     assert.ok(body.includes('name="city"\r\n\r\nMontréal'));
     assert.ok(body.includes('name="postal"\r\n\r\nH2X 1Y4'));
   }
   assert.ok(reply,'Unexpected submission');
   const result=reply;
   reply=null;
   return route.fulfill({...result,headers});
 }
 if(!['https://snow.ca',preview].includes(url.origin)||request.method()!=='GET'){
   issues.push([request.method(),url.origin]);return route.abort();
 }
 const file=path.join(root,url.pathname,path.extname(url.pathname)?'':'index.html');
 assert.ok(file.startsWith(root+path.sep));
 if(!fs.existsSync(file)){issues.push('missing '+url.pathname);return route.abort()}
 return route.fulfill({path:file});
});
if(process.argv.includes('--proofs'))fs.mkdirSync(screens,{recursive:true});
if(!formsOnly)for(const width of [320,390,768,1024,1100,1280,1440]){
 await p.setViewportSize({width,height:width<650?844:960});
 for(const url of cases){
  await goto(url);
  let errors=await p.evaluate(()=>{
    const errors=[];
    if(document.documentElement.scrollWidth>innerWidth+1)errors.push('overflow '+document.documentElement.scrollWidth);
    if(!document.querySelector('main h1'))errors.push('heading');
    if(!document.querySelector('.sitefoot a[href^="tel:"]'))errors.push('missing phone');
    for(const a of document.querySelectorAll('a[href^="tel:"]')){
      if(a.getAttribute('href')!=='tel:+18884717669'||a.textContent.trim()!=='(888) 471 - SNOW (7669)')errors.push('phone link');
    }
    if(/888-471-(SNOW|7669)/.test(document.body.innerText))errors.push('old phone display');
    const brand=document.querySelector('.brand'),actions=document.querySelector('.head-actions');
    if(brand.getBoundingClientRect().right>actions.getBoundingClientRect().left)errors.push('nav');
    for(const img of document.images)if(img.loading!=='lazy'&&img.complete&&!img.naturalWidth)errors.push(img.src);
    return errors
  });
  if(errors.length)issues.push([width,url,errors]);
  const shot=screensFor[width+url];
  if(shot&&process.argv.includes('--proofs')){
    await p.evaluate(()=>Promise.all(Array.from(document.images)
      .filter(img=>img.getBoundingClientRect().top<innerHeight&&img.getClientRects().length)
      .map(img=>img.decode())));
    await p.screenshot({path:path.join(screens,shot+'.jpg'),quality:87});
  }
 }
}
if(!formsOnly)for(const width of [390,1280]){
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
 const kind=await form.getAttribute('data-kind'),fr=url.startsWith('/fr/');
 assert.equal(await form.getAttribute('action'),endpoint);
 assert.equal(await form.getAttribute('method'),'post');
 const send=form.locator('[type=submit]'),status=form.locator('[role=status]');
 const before=sent;
 await send.click();
 assert.match(await form.locator('.field-error').first().innerText(),fr?/obligatoire/:/required/);
 if(kind==='quote'){
  assert.match(await send.innerText(),fr?/Envoyer ma demande/:/Request a quote/);
  await fill('city','Montréal');await fill('postal','000 000');await fill('address','1 Example');
  for(let n of ['property_type','scope'])await p.selectOption('[name='+n+']',{index:1});
  await fill('notes','short');
  await p.setInputFiles('[type=file]',{name:'bad.txt',mimeType:'text/plain',buffer:Buffer.from('invalid')});
  await send.click();
  for(const selector of ['[type=file]','[name=postal]','[name=notes]'])assert.equal(await form.locator(selector).getAttribute('aria-invalid'),'true');
  await fill('postal','H2X 1Y4');await fill('notes','Offline only test message');
  await p.setInputFiles('[type=file]',path.join(root,'apple-touch-icon.png'));
 }
 if(kind==='contact')await fill('message','Offline test');
 if(kind!=='notify')await fill('name','Preview');
 await fill('email','preview@example.invalid');
 await form.locator('[name=_gotcha]').evaluate(input=>input.value='bot');
 await send.click();
 assert.match(await status.innerText(),/info@snow.ca/);
 await form.locator('[name=_gotcha]').evaluate(input=>input.value='');
 assert.equal(sent,before);
 reply={status:422,json:{errors:[{field:'email',message:'Raw provider message'}]}};
 await form.evaluate(el=>{el.requestSubmit();el.requestSubmit()});
 await p.waitForSelector('input[name=email][aria-invalid=true]');
 assert.equal(sent,before+1);
 assert.equal(await p.evaluate(()=>document.activeElement.name),'email');
 assert.match(await form.locator('.field-error').innerText(),fr?/courriel/:/email/);
 assert.ok(!(await form.innerText()).includes('Raw provider'));
 await fill('email','other@example.invalid');
 if(kind==='contact'){
  reply={status:429,json:{error:'Rate limited'}};
  await send.click();
  await p.waitForFunction(()=>document.querySelector('.request [role=status]').textContent.includes('minutes'));
  assert.equal(await p.inputValue('[name=message]'),'Offline test');
  reply={status:200,body:'Not JSON'};
  await send.click();
  await p.waitForFunction(()=>document.querySelector('.request [role=status]').textContent.includes('info@snow.ca'));
  assert.equal(await status.locator('a[href="tel:+18884717669"]').innerText(),'(888) 471 - SNOW (7669)');
  assert.equal(await status.locator('a[href="mailto:info@snow.ca"]').innerText(),'info@snow.ca');
  assert.equal(await p.inputValue('[name=email]'),'other@example.invalid');
 }
 reply={status:200,json:fr?{next:'/thanks'}:{ok:true}};
 await send.click();
 await p.waitForSelector('.done [role=status]');
 assert.match(await status.innerText(),fr?/Merci/:/Thank you/);
 assert.equal(await p.inputValue('[name=email]'),'');
 await form.evaluate(el=>el.requestSubmit());
 assert.equal(sent,before+(kind==='contact'?4:2));
}
for(const url of ['/crew','/fr/equipage']){
 await p.goto(preview+url);
 await p.fill('[name=email]','preview@example.invalid');
 await p.click('form.request [type=submit]');
 assert.match(await p.locator('form.request [role=status]').innerText(),url==='/crew'?/Preview only/:/Aperçu seulement/);
}
assert.equal(sent,24);
assert.deepEqual(issues,[]);
if(!formsOnly)console.log(cases.length*7,'layout checks, mobile and desktop menus, city keyboard search, bilingual navigation, filters and quote selection passed');
console.log(sent,'mock Formspree POSTs, field validation, duplicate protection and preview checks passed');
}finally{await b.close()}
})().catch(e=>{console.error(e,issues.slice(0,10));process.exitCode=1})
