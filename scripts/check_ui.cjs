// Local browser smoke test. Playwright is a development-only optional tool.
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
(async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL || 'msedge'});
  try {
  const page=await browser.newPage({viewport:{width:1440,height:1100}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(process.env.CALLGUARD_URL || 'http://127.0.0.1:8080');
  await page.waitForFunction(()=>document.querySelector('#total').textContent !== '—');
  await page.locator('.row').filter({hasText:'demo-no_consent'}).click();
  await page.getByRole('button',{name:'Verify audit chain'}).click();
  await page.waitForFunction(()=>document.querySelector('#integrity').textContent.includes('verified'));
  await page.screenshot({path:'docs/dashboard.png',fullPage:true});
  await page.getByRole('button',{name:'Run safety audit'}).click();
  await page.waitForFunction(()=>document.querySelector('#message').textContent.includes('Audit recorded: PASS'));
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:'tmp/mobile.png',fullPage:true});
  if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))errors.push('Mobile horizontal overflow');
  if(errors.length)throw Error(errors.join('\n'));
  console.log('Dashboard passed: render, evidence, integrity, submission, mobile overflow, JS errors.');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
