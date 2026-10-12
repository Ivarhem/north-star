from pathlib import Path
old=Path('paper-trader/scripts/browser_investment_evidence.mjs').read_text()
prefix=old[:old.index('let report;')]
prefix=prefix.replace("const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');", "const project = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');\nconst root = path.resolve(process.argv[3] || project);\nconst baseline = process.argv.includes('--baseline');\nconst fixtureRoot = path.join(project, '../artifacts/ui-fixture');")
prefix=prefix.replace("path.join(root, '../artifacts/browser')", "path.join(project, '../artifacts/ui-browser')")
prefix=prefix.replace("path.join(root, '../artifacts/smoke/view.json')", "path.join(fixtureRoot, 'view.json')")
prefix=prefix.replace("path.join(root, '../artifacts/smoke/recommendations_latest.json')", "path.join(fixtureRoot, 'recommendations.json')")
prefix=prefix.replace("let packet = structuredClone(fixture), apiFailed = false;", "const outcomes = JSON.parse(await fs.readFile(path.join(fixtureRoot, 'outcomes.json'), 'utf8'));\nconst worker = JSON.parse(await fs.readFile(path.join(fixtureRoot, 'worker.json'), 'utf8'));\nlet packet = structuredClone(fixture), apiFailed = false, emptyOutcomes = false;")
prefix=prefix.replace("'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'", "'/Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell'")
prefix=prefix.replace("if (url.pathname.endsWith('/monitor'))", "if (url.pathname.endsWith('/monitor') || url.pathname.endsWith('/monitor-mobile-live'))")
prefix=prefix.replace("else body=JSON.stringify({items:[]", "else if (/evaluation-outcomes|recommendation_evaluation_outcomes/.test(url.pathname)) body=JSON.stringify(emptyOutcomes?{items:[],summary:{}}:outcomes);\n  else if (/worker-status|validation_worker_status/.test(url.pathname)) body=JSON.stringify(worker);\n  else body=JSON.stringify({items:[]")
prefix=prefix.replace("  await send('Fetch.fulfillRequest'", "  if (params.request.method !== 'GET') { code=403; body='Synthetic harness rejects mutations'; errors.push('Mutation attempted: '+params.request.method+' '+url.pathname); }\n  await send('Fetch.fulfillRequest'")
prefix=prefix.replace("const shot=await send('Page.captureScreenshot'", "const shot=await send('Page.captureScreenshot'")
tail=old[old.index('finally {\n  for(const p of pending.values())'):]
Path('paper-trader/scripts/browser_ui_priority.mjs').write_text(prefix + Path('artifacts/ui_browser_body.txt').read_text() + tail)
