const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

async function analyzeFrontend() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();
  const page = await context.newPage();

  const baseUrl = 'http://127.0.0.1:8000';
  const errors = [];
  const consoleLogs = [];

  // Capture console and errors
  page.on('console', msg => {
    if (msg.type() === 'error') {
      consoleLogs.push(`[ERROR] ${msg.text()}`);
    }
  });

  page.on('pageerror', exception => {
    errors.push(`Uncaught exception: ${exception.message}`);
  });

  const routes = [
    '/admin/dashboard',
    '/admin/sessions',
    '/admin/subjects',
    '/admin/faculty',
    '/admin/rooms',
    '/admin/groups',
    '/admin/backlogs',
    '/admin/generate'
  ];

  const analysisReport = ['# Frontend Analysis Report\n'];
  
  for (const route of routes) {
    try {
      const url = `${baseUrl}${route}`;
      console.log(`Navigating to ${url}`);
      await page.goto(url, { waitUntil: 'networkidle', timeout: 10000 });
      
      const title = await page.title();
      const content = await page.content();
      const hasHeader = content.includes('page-header');
      
      analysisReport.push(`## ${route}`);
      analysisReport.push(`- **Title**: ${title}`);
      analysisReport.push(`- **Status**: Loaded successfully`);
      
      // Capture screenshot
      const routeName = route.split('/').pop();
      const screenshotPath = path.join(__dirname, '..', `scratch`, `${routeName}_screenshot.png`);
      await page.screenshot({ path: screenshotPath });
      analysisReport.push(`- **Screenshot**: Captured at scratch/${routeName}_screenshot.png`);

    } catch (e) {
      analysisReport.push(`## ${route}`);
      analysisReport.push(`- **Status**: Failed to load`);
      analysisReport.push(`- **Error**: ${e.message}`);
    }
  }

  if (consoleLogs.length > 0 || errors.length > 0) {
    analysisReport.push('\n## Detected Errors');
    if (errors.length > 0) {
      analysisReport.push('### Uncaught Exceptions');
      errors.forEach(e => analysisReport.push(`- ${e}`));
    }
    if (consoleLogs.length > 0) {
      analysisReport.push('### Console Errors');
      consoleLogs.forEach(c => analysisReport.push(`- ${c}`));
    }
  } else {
    analysisReport.push('\n## Errors');
    analysisReport.push('No errors detected during navigation.');
  }

  // Save the report
  const reportPath = path.join(__dirname, '..', 'artifacts', 'frontend_analysis.md');
  fs.writeFileSync('frontend_analysis.md', analysisReport.join('\n'));
  
  await browser.close();
  console.log('Analysis complete!');
}

analyzeFrontend().catch(console.error);
