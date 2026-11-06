// Uses the existing developer browser test runtime; installs nothing.
const path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||path.join(process.env.USERPROFILE,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
 const context=await browser.newContext({viewport:{width:1440,height:1100}});
 const errors=[],external=[];
 await context.route('**/*',route=>{
  const url=new URL(route.request().url());
  if(url.hostname==='127.0.0.1')return route.continue();
  external.push(url.hostname);return route.abort();
 });
 await context.addInitScript(()=>{
  window.gpsCalls=0;
  Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition:(_success,error)=>{window.gpsCalls++;error({code:1});}},configurable:true});
 });
 const page=await context.newPage();
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:5173');
 await page.getByRole('button',{name:/추천 검색/}).click();
 await page.locator('.hospital-card').first().waitFor();
 assert.equal(await page.locator('.hospital-card').count(),5);
 assert.match(await page.locator('.hospital-card').first().innerText(),/제타/);
 assert.equal(await page.evaluate(()=>window.gpsCalls),0);
 await page.screenshot({path:'output/web-desktop.png',fullPage:true});
 await page.getByLabel('가상 교통 지연').check();
 await page.waitForFunction(()=>document.querySelector('.hospital-card')?.textContent.includes('베타'));
 await page.getByRole('combobox').selectOption('busan');
 await page.waitForFunction(()=>document.querySelector('.hospital-card')?.textContent.includes('부산'));
 await page.locator('.procedure-picker summary').click();
 await page.getByLabel('중증질환 28개 항목').selectOption('MKioskTy2');
 await page.getByText('확인된 추천이 없습니다',{exact:true}).waitFor();
 await page.getByRole('button',{name:'선택 해제'}).click();
 await page.locator('.hospital-card').first().waitFor();
 await page.getByRole('button',{name:/현재 위치로 검색/}).click();
 await page.getByRole('alert').waitFor();
 assert.match(await page.getByRole('alert').innerText(),/지역/);
 assert.equal(await page.evaluate(()=>window.gpsCalls),1);
 await page.getByRole('button',{name:/추천 검색/}).click();
 await page.locator('.hospital-card').first().waitFor();
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:'output/web-mobile.png',fullPage:true});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false);
 assert.deepEqual(errors,[]);
 assert.deepEqual(external,[]);
 console.log(JSON.stringify({browser:'Edge',top5:true,trafficRankingChanged:true,regionChanged:true,severeUnknown:true,gpsConsentBoundary:true,mobileNoHorizontalOverflow:true,browserErrors:errors,externalRequests:external}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error.message);process.exitCode=1;});
