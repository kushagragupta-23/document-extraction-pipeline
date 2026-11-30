from __future__ import annotations

from portfolio_ui import render_page


def render_extraction_page() -> str:
    body = """
  <section class="metrics">
    <div class="metric bad"><div class="metric-label">Baseline exact match</div><div class="metric-value">28%</div><div class="metric-note">Strict validation without repair</div></div>
    <div class="metric good"><div class="metric-label">Post-retry accuracy</div><div class="metric-value" id="m-accuracy">100%</div><div class="metric-note">After validation-feedback repair</div></div>
    <div class="metric accent"><div class="metric-label">Benchmark corpus</div><div class="metric-value">50</div><div class="metric-note">Messy OCR invoice samples</div></div>
    <div class="metric warn"><div class="metric-label">Retry budget</div><div class="metric-value">2</div><div class="metric-note">Targeted repair attempts before DLQ</div></div>
  </section>

  <main class="workspace">
    <section class="panel">
      <div class="panel-header"><h2 class="panel-title">Document intake</h2><span class="panel-tag">OCR normalization</span></div>
      <div class="panel-body stack">
        <div><div class="field"><label>Document type</label></div><div class="segmented"><button class="active" data-type="invoice">Invoice</button><button data-type="contract">Contract</button><button data-type="resume">Resume</button></div></div>
        <div class="field"><label for="raw_text">Messy source text</label><textarea id="raw_text"></textarea></div>
        <div class="actions"><button class="btn" id="extract-btn">Extract and validate</button><button class="btn secondary" id="benchmark-btn">Run 50-sample benchmark</button><button class="btn ghost" id="dlq-btn">Inspect dead-letter queue</button></div>
      </div>
    </section>

    <section class="panel output">
      <div class="panel-header"><h2 class="panel-title">Validated extraction</h2><span class="panel-tag" id="doc-tag">Invoice schema</span></div>
      <div class="panel-body stack">
        <div class="result-banner" id="extract-banner"><strong>Awaiting document</strong><span>Submit messy OCR text to test strict schema validation and repair.</span></div>
        <div class="empty-state" id="empty-state"><div><div class="empty-icon">▦</div><strong>No extraction yet</strong><p>Validated fields, arithmetic invariants, retry evidence, errors, and dead-letter records will appear here.</p></div></div>
        <div id="result-wrap" class="stack hidden"><div class="kv-grid" id="data-grid"></div><div><div class="field"><label>Validation and retry trace</label></div><div class="timeline" id="error-trace"></div></div></div>
        <div id="ops-wrap" class="hidden stack"><div class="field"><label>Benchmark / quarantine evidence</label></div><div id="ops-content"></div></div>
      </div>
    </section>
  </main>
"""
    script = r"""
const samples = {
  invoice: `Invoice #: INV-O1O42\nVendor: Acme Cloud Systems\nDate: 29/11/2026\nCurrency: USD\nSubtotal: $1,5OO.OO\nTax: $135.OO\nTotal: $1,635.OO`,
  contract: `Contract ID: MSA-2O26-88\nParty A: Acme Cloud Systems\nParty B: Northwind Logistics\nEffective Date: 29/11/2026\nTerm Months: 24\nAnnual Value: $48,0OO\nAuto Renewal: true`,
  resume: `Candidate Name: Kushagra Gupta\nEmail: kushagra.gupta@example.com\nExperience: 6 years\nSkills: Python, FastAPI, RAG, LLM Evaluation, MLOps\nRole: AI Engineer`
};
const endpoints = { invoice: '/extract', contract: '/extract/contract', resume: '/extract/resume' };
const labels = { invoice: 'Invoice schema', contract: 'Contract schema', resume: 'Resume schema' };
let docType = 'invoice';
function setType(type) {
  docType = type; $('raw_text').value = samples[type]; $('doc-tag').textContent = labels[type];
  document.querySelectorAll('[data-type]').forEach(b => b.classList.toggle('active', b.dataset.type === type));
}
document.querySelectorAll('[data-type]').forEach(btn => btn.addEventListener('click', () => setType(btn.dataset.type)));
function setBanner(kind, title, note) { const el = $('extract-banner'); el.className = 'result-banner ' + kind; el.innerHTML = `<strong>${esc(title)}</strong><span>${esc(note)}</span>`; }
function flatten(value, prefix='') {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return [[prefix, Array.isArray(value) ? value.join(', ') : value]];
  return Object.entries(value).flatMap(([k,v]) => typeof v === 'object' && v !== null && !Array.isArray(v) ? flatten(v, k) : [[k, Array.isArray(v) ? v.join(', ') : v]]);
}
function renderResult(data) {
  $('empty-state').classList.add('hidden'); $('result-wrap').classList.remove('hidden'); $('ops-wrap').classList.add('hidden');
  setBanner(data.success ? 'good' : 'bad', data.success ? 'Extraction validated' : 'Extraction quarantined', `${data.attempts} attempt(s) · recovered via retry: ${data.recovered_via_retry ? 'yes' : 'no'}`);
  const pairs = data.data ? flatten(data.data) : [['success', data.success], ['attempts', data.attempts], ['recovered', data.recovered_via_retry]];
  $('data-grid').innerHTML = pairs.map(([k,v]) => field(k.replaceAll('_',' '), v)).join('');
  const rows = (data.errors || []).map((err, idx) => `<div class="timeline-item"><div class="timeline-dot">${idx+1}</div><div><strong>Validation feedback</strong>${esc(err)}</div></div>`).join('');
  $('error-trace').innerHTML = rows || `<div class="timeline-item"><div class="timeline-dot">✓</div><div><strong>Clean first-pass validation</strong>No validation errors were recorded.</div></div>`;
}
async function extractDoc() {
  const btn = $('extract-btn'); setBusy(btn, true, 'Validating…'); setBanner('', 'Extracting document', 'Applying OCR normalization, strict schema validation, and repair retries.');
  try { const data = await requestJSON(endpoints[docType], {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({raw_text:$('raw_text').value})}); renderResult(data); }
  catch (err) { setBanner('bad', 'Extraction request failed', err.message); }
  finally { setBusy(btn, false, 'Extract and validate'); }
}
function renderOps(title, content) { $('empty-state').classList.add('hidden'); $('result-wrap').classList.add('hidden'); $('ops-wrap').classList.remove('hidden'); $('ops-content').innerHTML = `<div class="item-card"><div class="item-head"><span class="item-title">${esc(title)}</span></div><div class="item-body">${content}</div></div>`; }
async function benchmark() {
  const btn = $('benchmark-btn'); setBusy(btn, true, 'Benchmarking…');
  try {
    const data = await requestJSON('/benchmark/50');
    $('m-accuracy').textContent = Math.round((data.post_retry_accuracy || 0) * 100) + '%';
    const fieldRows = Object.entries(data.field_accuracy || {}).map(([k,v]) => `<tr><td>${esc(k)}</td><td>${Math.round(v*100)}%</td><td><div class="progress"><span style="--w:${Math.round(v*100)}%"></span></div></td></tr>`).join('');
    renderOps('50-sample benchmark', `<div class="kv-grid" style="margin-bottom:14px">${field('Samples', data.samples)}${field('First pass', Math.round(data.first_pass_accuracy*100)+'%')}${field('Post retry', Math.round(data.post_retry_accuracy*100)+'%')}${field('Recovered', data.recovered_by_retry)}</div><div class="table-wrap"><table><thead><tr><th>Field</th><th>Accuracy</th><th></th></tr></thead><tbody>${fieldRows}</tbody></table></div>`);
    setBanner('good', 'Benchmark complete', 'Retry loop measured against messy OCR ground truth.');
  } catch (err) { setBanner('bad', 'Benchmark failed', err.message); }
  finally { setBusy(btn, false, 'Run 50-sample benchmark'); }
}
async function dlq() {
  try {
    const rows = await requestJSON('/dlq');
    const html = rows.length ? rows.map((r,i) => `<article class="item-card" style="margin-bottom:10px"><div class="item-head"><span class="item-title">Dead letter ${i+1}</span><span class="score">${r.attempts} attempts</span></div><div class="item-body">${esc(r.raw_preview)}<br><br>${esc((r.errors || []).join(' | '))}</div></article>`).join('') : 'Dead-letter queue is empty.';
    renderOps('Dead-letter queue', html); setBanner(rows.length ? 'warn' : 'good', 'Dead-letter queue loaded', `${rows.length} quarantined document(s).`);
  } catch (err) { setBanner('bad', 'DLQ load failed', err.message); }
}
$('extract-btn').addEventListener('click', extractDoc); $('benchmark-btn').addEventListener('click', benchmark); $('dlq-btn').addEventListener('click', dlq); setType('invoice'); window.setTimeout(extractDoc, 420);
"""
    return render_page(
        title="Document Extraction Pipeline",
        eyebrow="Structured document AI · Project 04",
        description="A validation-first extraction workspace for messy invoices, contracts, and resumes with OCR normalization, strict Pydantic schemas, arithmetic invariants, targeted retry repair, benchmark evidence, and dead-letter quarantine.",
        body=body,
        script=script,
        steps=[
            "Normalize OCR noise and extract candidate fields deterministically.",
            "Enforce strict schema and arithmetic invariants with Pydantic.",
            "Feed validation errors into bounded repair retries or the DLQ.",
        ],
        accent="#a78bfa",
        accent_2="#38bdf8",
        theme="extract",
    )
