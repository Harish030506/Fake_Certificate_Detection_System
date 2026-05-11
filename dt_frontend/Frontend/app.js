
// ═══════════════ STATE ═══════════════
let currentUser = null;
let selectedFile = null;
let isDark = true;

const PAGES = {
  dashboard:{ title:'Dashboard', sub:'Overview of certificate activity' },
  upload:{ title:'Upload Certificate', sub:'AI-powered analysis in seconds' },
  result:{ title:'Analysis Result', sub:'Certificate verification outcome' },
  history:{ title:'History', sub:'Your certificate submissions' },
  review:{ title:'Manual Review', sub:'Flagged certificates pending human review' },
  users:{ title:'User Management', sub:'All registered accounts' },
  profile:{ title:'My Profile', sub:'Account details and preferences' },
};

// ═══════════════ AUTH ═══════════════
const AUTH_API_URL = 'http://localhost:8000/auth';
let pendingEmail = null;

async function doLogin() {
  const email = document.getElementById('login-email').value.trim();
  const pass = document.getElementById('login-pass').value;
  let valid = true;
  if (!email || !/\S+@\S+\.\S+/.test(email)) { showErr('login-email-err','login-email'); valid=false; }
  if (!pass || pass.length < 8) { showErr('login-pass-err','login-pass'); valid=false; }
  if (!valid) return;
  
  try {
    const res = await fetch(`${AUTH_API_URL}/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password: pass })
    });
    if (!res.ok) {
      const err = await res.json().catch(()=>({}));
      throw new Error(err.detail || 'Login failed');
    }
    const data = await res.json();
    
    // Login bypassed OTP successfully
    localStorage.setItem('cg_token', data.token);
    localStorage.setItem('cg_user', JSON.stringify(data.user));
    currentUser = data.user;
    currentUser.displayRole = currentUser.role.charAt(0).toUpperCase() + currentUser.role.slice(1);
    
    initApp();
    showToast('Welcome back, ' + currentUser.name + '!', 'success');
  } catch (e) {
    showToast(e.message, 'error');
  }
}

async function doSignup() {
  const name = document.getElementById('su-name').value.trim();
  const email = document.getElementById('su-email').value.trim();
  const pass = document.getElementById('su-pass').value;
  const role = document.getElementById('su-role').value;
  let valid = true;
  if (!name) { showErr('su-name-err','su-name'); valid=false; }
  if (!email || !/\S+@\S+\.\S+/.test(email)) { showErr('su-email-err','su-email'); valid=false; }
  if (!pass || pass.length < 8) { showErr('su-pass-err','su-pass'); valid=false; }
  if (!valid) return;
  
  try {
    const res = await fetch(`${AUTH_API_URL}/signup`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password: pass, role })
    });
    if (!res.ok) {
      const err = await res.json().catch(()=>({}));
      throw new Error(err.detail || 'Signup failed');
    }
    
    // Trigger OTP modal
    pendingEmail = email;
    document.getElementById('otp-subtext').textContent = `Enter the 6-digit code sent to ${email}.`;
    showPage('otp');
    showToast('OTP sent to your email!', 'info');
  } catch (e) {
    showToast(e.message, 'error');
  }
}

async function doVerifyOTP() {
  const otp = document.getElementById('otp-code').value.trim();
  if (!otp || otp.length !== 6) {
    showErr('otp-code-err','otp-code'); return;
  }
  
  try {
    const res = await fetch(`${AUTH_API_URL}/verify-otp`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: pendingEmail, otp })
    });
    if (!res.ok) {
      const err = await res.json().catch(()=>({}));
      throw new Error(err.detail || 'Invalid OTP');
    }
    const data = await res.json();
    
    localStorage.setItem('cg_token', data.token);
    localStorage.setItem('cg_user', JSON.stringify(data.user));
    currentUser = data.user;
    currentUser.displayRole = currentUser.role.charAt(0).toUpperCase() + currentUser.role.slice(1);
    
    initApp();
    showToast('Account verified! Welcome, ' + currentUser.name, 'success');
  } catch (e) {
    showToast(e.message, 'error');
  }
}

function doLogout() {
  localStorage.removeItem('cg_token');
  localStorage.removeItem('cg_user');
  currentUser = null;
  document.getElementById('app').style.display='none';
  document.getElementById('page-login').style.display='flex';
  showToast('Signed out successfully','info');
}

function showErr(errId, inputId) {
  document.getElementById(errId).classList.add('show');
  document.getElementById(inputId).classList.add('error');
  setTimeout(()=>{
    document.getElementById(errId).classList.remove('show');
    document.getElementById(inputId).classList.remove('error');
  },3000);
}

// ═══════════════ INIT ═══════════════
function initApp() {
  document.getElementById('page-login').style.display='none';
  document.getElementById('page-signup').style.display='none';
  const otpPage = document.getElementById('page-otp');
  if (otpPage) otpPage.style.display='none';
  document.getElementById('app').style.display='block';
  const u = currentUser;
  document.getElementById('sb-avatar').textContent = u.name[0].toUpperCase();
  document.getElementById('sb-name').textContent = u.name;
  document.getElementById('sb-role').textContent = u.displayRole;
  document.getElementById('profile-avatar').textContent = u.name[0].toUpperCase();
  document.getElementById('profile-name').textContent = u.name;
  document.getElementById('profile-email').textContent = u.email;
  document.getElementById('pd-name').textContent = u.name;
  document.getElementById('pd-email').textContent = u.email;
  document.getElementById('pd-role').textContent = u.displayRole;
  const rt = document.getElementById('profile-role-tag');
  rt.textContent = u.role.charAt(0).toUpperCase()+u.role.slice(1);
  rt.className = 'role-tag '+u.role;
  if (u.role === 'student') document.getElementById('admin-nav').style.display='none';
  
  // Fetch real data
  fetchDashboardData();
  
  navTo('dashboard', null);
}

function autoLogin() {
  const tok = localStorage.getItem('cg_token');
  const usr = localStorage.getItem('cg_user');
  if (tok && usr) {
    try { 
      currentUser = JSON.parse(usr); 
      currentUser.displayRole = currentUser.role.charAt(0).toUpperCase() + currentUser.role.slice(1);
      initApp(); 
      return true; 
    }
    catch(e) { 
      localStorage.removeItem('cg_token'); 
      localStorage.removeItem('cg_user'); 
    }
  }
  return false;
}

// ═══════════════ NAVIGATION ═══════════════
function navTo(page, el) {
  if (!currentUser) return;
  if ((page==='review'||page==='users') && currentUser.role==='student') {
    showToast('Access restricted for students','error'); return;
  }
  document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n=>n.classList.remove('active'));
  const pg = document.getElementById('page-'+page);
  if (pg) pg.classList.add('active');
  if (el) el.classList.add('active');
  const meta = PAGES[page]||{title:page,sub:''};
  document.getElementById('topbar-title').textContent = meta.title;
  document.getElementById('topbar-sub').textContent = meta.sub;
  document.getElementById('sidebar').classList.remove('open');
  
  if (page === 'users') {
    fetchUsers();
  }
}

async function fetchUsers() {
  try {
    const token = localStorage.getItem('cg_token');
    const res = await fetch(`${AUTH_API_URL}/users`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    if (!res.ok) throw new Error('Failed to fetch users');
    const data = await res.json();
    const users = data.users || [];
    
    const tbody = document.getElementById('users-tbody');
    if (!users.length) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:32px">No users found.</td></tr>';
      return;
    }
    
    // Some colors for avatars
    const colors = ['linear-gradient(135deg,var(--accent),#8b6fff)', 'linear-gradient(135deg,var(--green),#059669)', 'linear-gradient(135deg,#f26060,#dc2626)', 'linear-gradient(135deg,var(--yellow),#d97706)'];
    
    tbody.innerHTML = users.map((u, i) => {
      const color = colors[i % colors.length];
      const initial = u.name.charAt(0).toUpperCase();
      const roleClass = u.role === 'admin' ? 'admin' : (u.role === 'student' ? 'student' : 'recruiter');
      const roleDisplay = u.role.charAt(0).toUpperCase() + u.role.slice(1);
      
      return `
        <tr>
          <td><div style="display:flex;align-items:center;gap:10px"><div class="avatar" style="width:28px;height:28px;font-size:11px;background:${color}">${initial}</div>${u.name}</div></td>
          <td>${u.email}</td>
          <td><span class="role-tag ${roleClass}">${roleDisplay}</span></td>
          <td>—</td>
          <td>Recent</td>
          <td><button class="btn btn-ghost" style="font-size:11px;padding:4px 10px" onclick="alert('User editing coming soon!')">Edit</button></td>
        </tr>
      `;
    }).join('');
    
  } catch (e) {
    console.error("Error fetching users:", e);
    document.getElementById('users-tbody').innerHTML = '<tr><td colspan="6" style="text-align:center;padding:32px;color:var(--red)">Failed to load users</td></tr>';
  }
}

function showPage(p) {
  document.getElementById('page-login').style.display='none';
  document.getElementById('page-signup').style.display='none';
  const otpPage = document.getElementById('page-otp');
  if (otpPage) otpPage.style.display='none';
  document.getElementById('page-'+p).style.display='flex';
}

function toggleSidebar() {
  document.getElementById('sidebar').classList.toggle('open');
}

// ═══════════════ FILE UPLOAD ═══════════════
function handleFileSelect(input) {
  const file = input.files[0];
  if (!file) return;
  selectedFile = file;
  document.getElementById('file-name-display').textContent = file.name;
  document.getElementById('file-size-display').textContent = (file.size/1024/1024).toFixed(2)+' MB';
  document.getElementById('file-info').style.display='flex';
  document.getElementById('upload-actions').style.display='flex';
  document.getElementById('upload-btn').disabled = false;
  document.getElementById('preview-section').style.display='block';
  if (file.type.startsWith('image/')) {
    const reader = new FileReader();
    reader.onload = e => {
      document.getElementById('preview-img').src = e.target.result;
      document.getElementById('preview-img').style.display='block';
      const pdfPreview = document.getElementById('preview-pdf');
      if (pdfPreview) pdfPreview.style.display='none';
      document.getElementById('preview-pdf-placeholder').style.display='none';
    };
    reader.readAsDataURL(file);
  } else if (file.type === 'application/pdf') {
    const fileUrl = URL.createObjectURL(file);
    const pdfPreview = document.getElementById('preview-pdf');
    if (pdfPreview) {
      pdfPreview.src = fileUrl + '#toolbar=0';
      pdfPreview.style.display = 'block';
    }
    document.getElementById('preview-img').style.display='none';
    document.getElementById('preview-pdf-placeholder').style.display='none';
  } else {
    document.getElementById('preview-img').style.display='none';
    const pdfPreview = document.getElementById('preview-pdf');
    if (pdfPreview) pdfPreview.style.display='none';
    document.getElementById('preview-pdf-placeholder').style.display='block';
  }
  showToast('File selected: '+file.name,'info');
}

function clearFile() {
  selectedFile = null;
  document.getElementById('file-input').value='';
  document.getElementById('file-info').style.display='none';
  document.getElementById('preview-section').style.display='none';
  const pdfPreview = document.getElementById('preview-pdf');
  if(pdfPreview) {
      pdfPreview.src = '';
      pdfPreview.style.display = 'none';
  }
  document.getElementById('upload-btn').disabled = true;
}

// Drag & Drop
window.addEventListener('DOMContentLoaded', () => {
  const zone = document.getElementById('upload-zone');
  if (zone) {
    zone.addEventListener('dragover', e=>{ e.preventDefault(); zone.classList.add('drag'); });
    zone.addEventListener('dragleave', ()=>zone.classList.remove('drag'));
    zone.addEventListener('drop', e=>{
      e.preventDefault(); zone.classList.remove('drag');
      const file = e.dataTransfer.files[0];
      if (file) {
        const fi = document.getElementById('file-input');
        const dt = new DataTransfer();
        dt.items.add(file);
        fi.files = dt.files;
        handleFileSelect(fi);
      }
    });
  }
  if (!autoLogin()) document.getElementById('page-login').style.display='flex';
});

// ─── OCR Backend URL ────────────────────────────────────────────────────────
const OCR_API_URL = 'http://localhost:8000/upload';

async function doUpload() {
  if (!selectedFile) return;
  document.getElementById('upload-zone').classList.add('uploading');
  document.getElementById('upload-btn').disabled = true;
  showLoading('Uploading certificate...');

  const formData = new FormData();
  formData.append('file', selectedFile);

  try {
    setLoadingText('Running OCR analysis...');
    const token = localStorage.getItem('cg_token');
    const headers = {};
    if (token) headers['Authorization'] = 'Bearer ' + token;
    
    const response = await fetch(OCR_API_URL, {
      method: 'POST',
      headers: headers,
      body: formData,
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `Server error: ${response.status}`);
    }

    setLoadingText('Extracting certificate fields...');
    const apiData = await response.json();

    hideLoading();
    document.getElementById('upload-zone').classList.remove('uploading');
    buildResultPage(selectedFile, apiData);
    navTo('result', document.getElementById('nav-result'));
    showToast('Analysis complete!', 'success');

  } catch (err) {
    console.error('OCR pipeline error:', err);
    hideLoading();
    document.getElementById('upload-zone').classList.remove('uploading');
    document.getElementById('upload-btn').disabled = false;
    showToast('Analysis failed: ' + err.message, 'error');
  }
}

// ═══════════════ RESULT ═══════════════
const SAMPLE_RESULTS = [
  { verdict:'genuine', conf:96.4, name:'Alexandra Chen', institution:'Massachusetts Institute of Technology', degree:'B.Sc. Computer Science', date:'June 12, 2023', id:'MIT-CS-2023-00421', mismatches:[] },
  { verdict:'fake', conf:94.1, name:'Robert Johnson', institution:'Stanford University', degree:'MBA', date:'May 30, 2023', id:'SU-MBA-2023-00873', mismatches:['institution','id'] },
  { verdict:'review', conf:61.2, name:'Priya Sharma', institution:'IIT Bombay', degree:'M.Tech AI', date:'April 1, 2023', id:'IITB-AI-2023-00189', mismatches:['date'] },
];

function buildResultPage(file, apiData) {
  // If no real API data (e.g. from History "View" button), fall back to samples
  const usingSample = !apiData;
  const res = usingSample
    ? SAMPLE_RESULTS[Math.floor(Math.random() * SAMPLE_RESULTS.length)]
    : (() => {
        const ocr = apiData.ocr_data || {};
        const dec = apiData.final_decision || {};
        const verdict = dec.final_status || 'review';
        const conf = (dec.confidence || 0) * 100;
        const mismatches = [];
        if (!ocr.name)           mismatches.push('name');
        if (!ocr.university)     mismatches.push('institution');
        if (!ocr.degree)         mismatches.push('degree');
        if (!ocr.certificate_id) mismatches.push('id');
        if (!ocr.marks)          mismatches.push('date');
        return {
          verdict,
          conf,
          name:        ocr.name           || '—',
          institution: ocr.university      || '—',
          degree:      ocr.degree          || '—',
          date:        ocr.marks           || '—',
          id:          ocr.certificate_id  || '—',
          mismatches,
          ocr_engine:  ocr.ocr_engine      || 'unknown',
          raw_text:    ocr.raw_text        || '',
          // New modules
          cv: apiData.cv_result || { fraud_score: 0 },
          nlp: apiData.nlp_result || { anomaly_score: 0 },
          template: apiData.template_result || { similarity_score: 0 },
          blockchain: apiData.blockchain_result || { verified: false },
          reasons: dec.reasons || []
        };
      })();

  // ── Verdict banner ──────────────────────────────────────────────────────
  const vi = document.getElementById('result-verdict-icon');
  const rt = document.getElementById('result-title');
  const rb = document.getElementById('result-badge');
  const cb = document.getElementById('conf-bar');
  const cs = document.getElementById('conf-score');
  vi.className = 'result-verdict ' + res.verdict;

  if (res.verdict === 'genuine') {
    vi.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>';
    rt.textContent = 'Genuine Certificate';
    rb.innerHTML   = '<span class="badge badge-green">Verified Authentic</span>';
    cb.className   = 'progress-fill green';
    cs.style.color = 'var(--green)';
  } else if (res.verdict === 'fake') {
    vi.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>';
    rt.textContent = 'Fake Detected';
    rb.innerHTML   = '<span class="badge badge-red">Fraudulent Document</span>';
    cb.className   = 'progress-fill red';
    cs.style.color = 'var(--red)';
  } else {
    vi.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>';
    rt.textContent = 'Manual Review Required';
    rb.innerHTML   = '<span class="badge badge-yellow">Needs Verification</span>';
    cb.className   = 'progress-fill';
    cb.style.background = 'linear-gradient(90deg,var(--yellow),#f7d66e)';
    cs.style.color = 'var(--yellow)';
  }

  document.getElementById('result-conf').textContent = 'Confidence: ' + res.conf.toFixed(1) + '%';
  cs.textContent  = res.conf.toFixed(1) + '%';
  cb.style.width  = res.conf + '%';

  // ── File info ───────────────────────────────────────────────────────────
  document.getElementById('result-filename').textContent  = file ? file.name : 'sample_certificate.pdf';
  document.getElementById('result-filesize').textContent  = file ? (file.size / 1024 / 1024).toFixed(2) + ' MB' : '—';
  document.getElementById('result-file-type').textContent = file && file.type.startsWith('image/') ? 'IMAGE' : 'PDF';

  // ── Certificate Preview Render ──────────────────────────────────────────
  const resImg = document.getElementById('result-preview-img');
  const resPdf = document.getElementById('result-preview-pdf');
  const resPlc = document.getElementById('result-preview-placeholder');
  
  if (resImg) resImg.style.display = 'none';
  if (resPdf) resPdf.style.display = 'none';
  if (resPlc) resPlc.style.display = 'none';

  if (file) {
    const fileUrl = URL.createObjectURL(file);
    if (file.type.startsWith('image/')) {
      if (resImg) { resImg.src = fileUrl; resImg.style.display = 'block'; }
    } else if (file.type === 'application/pdf') {
      if (resPdf) { resPdf.src = fileUrl + '#toolbar=0'; resPdf.style.display = 'block'; }
    } else {
      if (resPlc) resPlc.style.display = 'block';
    }
  } else {
    if (resPlc) resPlc.style.display = 'block';
  }

  // ── OCR engine badge (shown only for real results) ──────────────────────
  const engineBadge = !usingSample && res.ocr_engine
    ? ` &nbsp;<span class="badge badge-green" style="font-size:10px;vertical-align:middle">${res.ocr_engine.toUpperCase()}</span>`
    : '';
  document.getElementById('result-conf').innerHTML =
    'Confidence: ' + res.conf.toFixed(1) + '%' + engineBadge;

  // ── Extracted fields ────────────────────────────────────────────────────
  const fields = [
    { label: 'Full Name',       val: res.name,        key: 'name'        },
    { label: 'Institution',     val: res.institution,  key: 'institution' },
    { label: 'Degree',          val: res.degree,       key: 'degree'      },
    { label: 'Marks / Grade',   val: res.date,         key: 'date'        },
    { label: 'Certificate ID',  val: res.id,           key: 'id'          },
  ];
  document.getElementById('fields-grid').innerHTML = fields.map(f => {
    const mm = res.mismatches.includes(f.key);
    return `<div class="field-item${mm ? ' mismatch' : ''}">
      <div class="field-label">${f.label}</div>
      <div class="field-val">${f.val}</div>
      ${mm ? '<div class="field-warn"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/></svg> Not detected</div>' : ''}
    </div>`;
  }).join('');

  // ── Verification checks (driven by real data) ───────────────────────────
  let checks = [];
  if (usingSample) {
    const hasName  = res.name  !== '—';
    const hasInst  = res.institution !== '—';
    const hasDeg   = res.degree !== '—';
    const hasId    = res.id    !== '—';
    const isGenuine = res.verdict === 'genuine';
    const notFake   = res.verdict !== 'fake';

    checks = [
      { label: 'Name extracted',         ok: hasName },
      { label: 'Institution identified', ok: hasInst },
      { label: 'Degree recognised',      ok: hasDeg  },
      { label: 'Certificate ID found',   ok: hasId   },
      { label: 'Field completeness',     ok: isGenuine },
      { label: 'AI confidence score',    ok: notFake  },
    ];
  } else {
    // Read from our new intelligent backend payload
    checks = [
      { label: 'Computer Vision Integrity', ok: res.cv.fraud_score < 0.5 },
      { label: 'NLP Format Validation', ok: res.nlp.anomaly_score < 0.5 },
      { label: 'Template Match Verification', ok: res.template.similarity_score > 0.3 },
      { label: 'OCR Extraction Quality', ok: apiData.ocr_data && apiData.ocr_data.confidence_score > 0.45 }
    ];
    // Add blockchain conditionally if verified or simply to show it
    if (res.blockchain.verified) {
      checks.push({ label: 'Blockchain Validation', ok: true });
    } else {
      checks.push({ label: 'Blockchain Validation', ok: false });
    }
  }

  let html = checks.map(c => `
    <div style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--border);font-size:13px">
      <span style="color:${c.ok ? 'var(--green)' : 'var(--red)'};font-size:16px">${c.ok ? '✓' : '✗'}</span>
      <span style="flex:1;color:var(--text2)">${c.label}</span>
      <span class="badge ${c.ok ? 'badge-green' : 'badge-red'}" style="font-size:11px;padding:2px 8px">${c.ok ? 'Pass' : 'Fail'}</span>
    </div>
  `).join('');

  // Add AI Reasoning
  if (!usingSample && res.reasons && res.reasons.length > 0) {
    html += `
      <div style="margin-top: 16px; padding: 12px; background: var(--bg); border-radius: 8px; border: 1px solid var(--border);">
        <div style="font-size:12px; font-weight:600; color:var(--text2); margin-bottom:8px; text-transform:uppercase;">AI Reasoning</div>
        <ul style="margin:0; padding-left:16px; font-size:13px; color:var(--text); list-style-type:disc;">
          ${res.reasons.map(r => `<li style="margin-bottom:4px;">${r}</li>`).join('')}
        </ul>
      </div>
    `;
  }

  document.getElementById('checks-list').innerHTML = html;
}

// ═══════════════ DATA (LIVE) ═══════════════

async function fetchDashboardData() {
  try {
    const token = localStorage.getItem('cg_token');
    const headers = {};
    if (token) headers['Authorization'] = 'Bearer ' + token;

    const sRes = await fetch('http://localhost:8000/dashboard/stats', { headers });
    if (sRes.ok) {
      const stats = await sRes.json();
      
      // Update top stat cards
      const statVals = document.querySelectorAll('.stat-val');
      if (statVals.length >= 4) {
        statVals[0].textContent = stats.total;
        statVals[1].textContent = stats.genuine;
        statVals[2].textContent = stats.fake;
        statVals[3].textContent = stats.review;
      }
      
      // Update percentage badges on cards
      const statSubs = document.querySelectorAll('.stat-delta');
      if (statSubs.length >= 4) {
        statSubs[0].innerHTML = stats.total > 0 ? `↑ Updated just now` : `Waiting for uploads`;
        statSubs[1].innerHTML = `↑ ${stats.genuine_percent}% rate`;
        statSubs[2].innerHTML = `Fake rate: ${stats.fake_percent}%`;
        statSubs[3].innerHTML = `${stats.review} Needs attention`;
      }
      
      // Update breakdown bars
      const breakdownPercents = document.querySelectorAll('.card > div > div > span:last-child');
      const breakdownBars = document.querySelectorAll('.card .progress-fill');
      
      if (breakdownPercents.length >= 3 && breakdownBars.length >= 3) {
        breakdownPercents[0].textContent = stats.genuine_percent + '%';
        breakdownBars[0].style.width = stats.genuine_percent + '%';
        
        breakdownPercents[1].textContent = stats.fake_percent + '%';
        breakdownBars[1].style.width = stats.fake_percent + '%';
        
        breakdownPercents[2].textContent = stats.review_percent + '%';
        breakdownBars[2].style.width = stats.review_percent + '%';
      }
      
      // Update section badges
      const historyBadge = document.getElementById('history-badge');
      if (historyBadge) historyBadge.textContent = `${stats.total} Records`;
      
      const reviewBadge = document.getElementById('review-badge');
      if (reviewBadge) reviewBadge.textContent = `${stats.review} Pending`;
    }
    
    const hRes = await fetch('http://localhost:8000/dashboard/history', { headers });
    if (hRes.ok) {
      const data = await hRes.json();
      const history = data.history || [];
      populateActivity(history);
      populateHistory(history);
      populateReview(history);
      
      // Update sidebar badges
      const pendingReviews = history.filter(h => h.status === 'review').length;
      const historyLen = history.length;
      document.querySelectorAll('.nav-badge').forEach((badge, idx) => {
        if (idx === 0) badge.textContent = historyLen;
        if (idx === 1) badge.textContent = pendingReviews;
      });
    }
  } catch (e) {
    console.error("Dashboard fetch error:", e);
  }
}

function formatTimeAgo(isoString) {
  if (!isoString) return 'Just now';
  const seconds = Math.floor((new Date() - new Date(isoString)) / 1000);
  let interval = seconds / 31536000;
  if (interval > 1) return Math.floor(interval) + " years ago";
  interval = seconds / 2592000;
  if (interval > 1) return Math.floor(interval) + " months ago";
  interval = seconds / 86400;
  if (interval > 1) return Math.floor(interval) + " days ago";
  interval = seconds / 3600;
  if (interval > 1) return Math.floor(interval) + " hours ago";
  interval = seconds / 60;
  if (interval > 1) return Math.floor(interval) + " mins ago";
  return "Just now";
}

function populateActivity(data) {
  const list = document.getElementById('activity-list');
  if (!data || data.length === 0) {
    list.innerHTML = '<div style="padding: 20px; text-align: center; color: var(--text2)">No recent activity</div>';
    return;
  }
  
  const colors = {genuine: '#2dd4a0', fake: '#f26060', review: '#f5c842'};
  const badges = {
    genuine: '<span class="badge badge-green" style="font-size:11px">Genuine</span>',
    fake: '<span class="badge badge-red" style="font-size:11px">Fake</span>',
    review: '<span class="badge badge-yellow" style="font-size:11px">Review</span>'
  };
  
  list.innerHTML = data.slice(0, 5).map(a => {
    const init = a.uploader_name ? a.uploader_name[0].toUpperCase() : '?';
    const c = colors[a.status] || colors.review;
    const actionMap = {genuine:'Certificate verified', fake:'Certificate flagged', review:'Manual review requested'};
    return `
      <div class="activity-item">
        <div class="activity-avatar" style="background:${c}22;color:${c}">${init}</div>
        <div class="activity-content">
          <div class="activity-title">${a.filename} — ${actionMap[a.status]}</div>
          <div class="activity-meta">${formatTimeAgo(a.timestamp)}</div>
        </div>
        ${badges[a.status]||''}
      </div>
    `;
  }).join('');
}

function populateHistory(data) {
  const tbody = document.getElementById('history-tbody');
  if (!data || data.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text2)">No history records found</td></tr>';
    return;
  }
  
  const bc = {genuine:'badge-green',fake:'badge-red',review:'badge-yellow'};
  const lb = {genuine:'Genuine',fake:'Fake',review:'Review'};
  
  tbody.innerHTML = data.map(h => `
    <tr>
      <td style="color:var(--text);font-weight:500">${h.degree}</td>
      <td>${h.institution}</td>
      <td>${formatTimeAgo(h.timestamp)}</td>
      <td><span class="badge ${bc[h.status]}">${lb[h.status]}</span></td>
      <td style="font-family:var(--font-mono);font-size:12px">${h.confidence}%</td>
      <td><button class="btn btn-ghost" style="font-size:11px;padding:4px 10px" onclick="showToast('Loading full report is not implemented in demo','info')">View</button></td>
    </tr>
  `).join('');
}

function populateReview(data) {
  const grid = document.getElementById('review-grid');
  const reviewData = data.filter(h => h.status === 'review');
  
  if (!reviewData || reviewData.length === 0) {
    grid.innerHTML = '<div style="padding: 20px; color: var(--text2)">No documents pending review.</div>';
    return;
  }
  
  grid.innerHTML = reviewData.map((r, i) => {
    const reasonStr = r.reasons && r.reasons.length > 0 ? r.reasons[0] : 'Needs manual verification';
    return `
      <div class="review-card" id="rc-${i}">
        <div class="review-thumb">
          <div class="review-thumb-inner">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
            <div style="font-size:11px;margin-top:8px">${r.degree || 'Doc'}</div>
          </div>
          <div style="position:absolute;top:10px;right:10px"><span class="badge badge-yellow" style="font-size:11px">${r.confidence}% Conf.</span></div>
        </div>
        <div class="review-meta">
          <div class="review-name">${r.extracted_name}</div>
          <div class="review-inst">${r.institution} · ${formatTimeAgo(r.timestamp)}</div>
          <div style="font-size:11px;color:var(--red);display:flex;align-items:center;gap:4px;margin-top:4px">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/></svg>
            ${reasonStr}
          </div>
        </div>
        <textarea class="remarks-input" placeholder="Add remarks (optional)..." rows="2" id="rm-${i}"></textarea>
        <div class="review-actions">
          <button class="btn btn-success" onclick="reviewAction(${i},'approve')">✓ Approve</button>
          <button class="btn btn-danger" onclick="reviewAction(${i},'reject')">✗ Reject</button>
        </div>
      </div>
    `;
  }).join('');
}

function reviewAction(idx, action) {
  const card = document.getElementById('rc-'+idx);
  card.style.opacity='0.5'; card.style.pointerEvents='none';
  showToast(action==='approve'?'Certificate approved':'Certificate rejected', action==='approve'?'success':'error');
  setTimeout(()=>card.remove(),1000);
}

// ═══════════════ UTILS ═══════════════
function showLoading(txt) { document.getElementById('loading').classList.remove('hidden'); document.getElementById('loading-text').textContent=txt||'Loading...'; }
function setLoadingText(txt) { document.getElementById('loading-text').textContent=txt; }
function hideLoading() { document.getElementById('loading').classList.add('hidden'); }

function showToast(msg, type='info') {
  const icons = {
    success:'<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    error:'<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
    info:'<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    warning:'<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-widt="2"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
  };
  const t = document.createElement('div');
  t.className = 'toast '+type;
  t.innerHTML = (icons[type]||icons.info) + '<span style="flex:1">'+msg+'</span><span class="toast-close" onclick="this.parentElement.remove()">✕</span>';
  document.getElementById('toast-container').appendChild(t);
  setTimeout(()=>t.remove(), 4000);
}

function toggleDark() {
  isDark = !isDark;
  document.body.classList.toggle('light', !isDark);
}
