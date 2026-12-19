// Isolated DOM, GeoMet and Notification fixtures. No network, browser or OS permissions.
const assert = require('node:assert/strict'), vm = require('node:vm'), fs = require('node:fs'), path = require('node:path');
const root = path.join(__dirname,'..');
const now = Date.now(), iso = (offset=0) => new Date(now+offset*60000).toISOString();
const val = (en,fr=en) => ({en,fr});
const fixture = {
  identifier:'on-143',lastUpdated:iso(-10),warnings:[],
  currentConditions:{timestamp:val(iso(-25)),condition:val('Light Snow','Neige faible'),temperature:{value:val(0)},wind:{speed:{value:val(7)}}},
  forecastGroup:{timestamp:val(iso(-100)),forecasts:[{period:{textForecastName:val('Today')},
    textSummary:val('Snow. Amount 5 cm.'),precipitation:{accumulation:{name:val('snow'),amount:{value:val(5),units:val('cm')}}}}]},
  hourlyForecastGroup:{timestamp:val(iso(-100)),hourlyForecasts:[{timestamp:iso(60),condition:val('Flurries'),lop:{value:val(40)}}]}
};
const warning = {description:val('Snowfall warning'),eventIssue:val(iso(-60)),expiryTime:val(iso(120)),url:val('https://weather.gc.ca/warnings/example')};
class Element {
  constructor() { this.children=[];this.dataset={};this.handlers={};this.attrs={};this.textContent='';}
  setAttribute(k,v){this.attrs[k]=v;}
  getAttribute(k){return this.attrs[k];}
  addEventListener(k,f){this.handlers[k]=f;}
  click(){return this.handlers.click();}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;this.textContent='';}
  contains(node){return this.children.includes(node);}
  add(){const el=new Element();this.append(el);return el;}
  createTHead(){return this.add();}createTBody(){return this.add();}insertRow(){return this.add();}insertCell(){return this.add();}
  text(){return [this.textContent,...this.children.map(c=>c.text())].join(' ');}
  all(){return [this,...this.children.flatMap(c=>c.all())];}
}
async function test(sample,lang='en') {
  const market = Object.entries(data.cities).find(([slug,c])=>c.station.id===sample.identifier)?.[0] || 'toronto';
  const box=new Element();box.dataset={wx:market,topic:'snow-forecast'};box.classList={contains:()=>false};
  const elements={};
  const find=key => elements[key] ??= new Element();
  box.querySelector=find;
  const tabs=['snow-forecast','snowfall-accumulation','storm-tracker','snow-radar','snow-alerts'].map(k=>{
    const el=new Element();el.dataset.wxTab=k;return el;
  });
  box.querySelectorAll=()=>tabs;
  const notes=[],requests=[];
  const ctx={URL,URLSearchParams,AbortController,setTimeout,clearTimeout,console,Image:Element,
    location:{search:''},isSecureContext:true,addEventListener(){},setInterval(){},SnowWeatherData:data,
    DOMParser:class{parseFromString(){return {querySelector:()=>({getAttribute:()=>iso(-6)})};}},
    Notification:class{static requestPermission(){return Promise.resolve('granted');}constructor(title){notes.push(title);}},
    document:{documentElement:{lang},querySelectorAll:()=>[box],createElement:()=>new Element(),createElementNS:()=>new Element(),addEventListener(){}},
    fetch:async url=>{requests.push(url);return {ok:true,json:async()=>({properties:sample}),text:async()=>''};}
  };
  ctx.window=ctx;
  vm.runInNewContext(fs.readFileSync(path.join(root,'assets/weather.js'),'utf8'),ctx);
  const flush=()=>new Promise(resolve=>setImmediate(resolve));
  await flush();
  const view=find('[data-wx-body]'), refresh=find('[data-wx-refresh]');
  assert.ok(view.text().includes('ECCC') || find('[data-wx-status]').text().includes('ECCC'),find('[data-wx-status]').text());
  const lookup=ctx.SnowWeather.lookup;
  for(const [key,slug] of Object.entries({'M5V 2T6':'toronto','h2x':'montreal','T2P':'calgary','K2K':'kanata','A1C':'st-johns','H0H 0H0':'','N2L':'','ZZZ':'','M5V fake':''}))assert.equal(lookup(key),slug);
  for(const [prefix,slug] of Object.entries(data.prefixes)) assert.equal(lookup(prefix),slug);
  for(const t of tabs) {
    t.click();await flush();
    if(t===tabs[3]) {
      assert.ok(view.all().some(el=>el.src?.includes('Radar_1km_SfcPrecipType') && el.src.includes('TIME=')));
      assert.ok(view.all().some(el=>el.attrs.href==='/assets/weather-map.svg#'+market));
    }
    if(sample===fixture && t===tabs[0])assert.ok(view.text().includes('0°C'));
    if(sample===fixture && t===tabs[1])assert.ok(view.all().some(el=>el.textContent==='5 cm'));
    if(sample===fixture && t===tabs[2])assert.ok(view.text().includes('40%'));
  }
  if(sample!==fixture) return;
  await find('[data-wx-notify]').click();
  sample.warnings=[warning,{...warning,description:val('Expired'),expiryTime:val(iso(-5))}];
  await refresh.click(); await refresh.click();
  assert.deepEqual(notes,['Snowfall warning']);
  assert.ok(!view.text().includes('Expired'));
  await find('[data-wx-notify]').click();
  find('[data-wx-postal]').value='H2X 1Y4';
  find('[data-wx-find]').click();
  await flush();
  assert.ok(requests.some(url=>url==='/weather.php?city=montreal'));
  assert.ok(!requests.some(url=>url.includes('H2X')||url.includes('1Y4')));
  assert.ok(find('[data-wx-status]').text().includes('unavailable'));
  sample.lastUpdated=iso(-500);
  find('[data-wx-postal]').value='M5V';
  find('[data-wx-find]').click();
  await flush();
  assert.ok(find('[data-wx-status]').text().includes('unavailable'));
}
const ctx={window:{}};
vm.runInNewContext(fs.readFileSync(process.argv[2]||path.join(root,'out/public/assets/weather-data.js'),'utf8'),ctx);
const data=ctx.window.SnowWeatherData;
(async()=>{
  await test(fixture);
  for (const filename of process.argv.slice(3)) {
    const p=JSON.parse(fs.readFileSync(filename,'utf8')).properties;
    await test(p,'en'); await test(p,'fr');
  }
  console.log('Weather UI passed: five views, stale feed, private lookup, opt-in notices, '+Object.keys(data.prefixes).length+' prefixes; '+Math.max(0,process.argv.length-3)+' GeoMet responses.');
})().catch(e=>{console.error(e);process.exitCode=1;});
