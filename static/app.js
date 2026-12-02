/* AEGIS Copilot — Frontend Application */

const API_BASE = '/api';

// State
let currentCaseId = null;
let currentInvestigation = null;

// DOM Elements
const elements = {
    // Status
    statusIndicator: document.getElementById('statusIndicator'),
    statusText: document.querySelector('.status-text'),
    providerBadge: document.getElementById('providerBadge'),

    // Stats
    statTotal: document.getElementById('statTotal'),
    statPending: document.getElementById('statPending'),
    statApproved: document.getElementById('statApproved'),
    statExecuted: document.getElementById('statExecuted'),

    // Panels
    newInvestigationPanel: document.getElementById('newInvestigationPanel'),
    resultsPanel: document.getElementById('resultsPanel'),
    historyPanel: document.getElementById('historyPanel'),

    // Tabs
    githubTabBtn: document.querySelector('[data-tab="github"]'),
    manualTabBtn: document.querySelector('[data-tab="manual"]'),
    githubTab: document.getElementById('githubTab'),
    manualTab: document.getElementById('manualTab'),

    // GitHub Form
    githubOwner: document.getElementById('githubOwner'),
    githubRepo: document.getElementById('githubRepo'),
    githubIssue: document.getElementById('githubIssue'),
    investigateGithubBtn: document.getElementById('investigateGithubBtn'),

    // Manual Form
    manualTitle: document.getElementById('manualTitle'),
    manualDescription: document.getElementById('manualDescription'),
    manualLabels: document.getElementById('manualLabels'),
    investigateManualBtn: document.getElementById('investigateManualBtn'),

    // Results
    caseIdDisplay: document.getElementById('caseIdDisplay'),
    newInvestigationBtn: document.getElementById('newInvestigationBtn'),

    // Agent Tabs
    agentTabs: document.querySelectorAll('.agent-tabs .tab'),
    tabBadges: {
        triage: document.getElementById('triageBadge'),
        investigation: document.getElementById('investigationBadge'),
        router: document.getElementById('routerBadge'),
        action: document.getElementById('actionBadge'),
    },

    // Approval
    approvalSection: document.getElementById('approvalSection'),
    proposedActionSummary: document.getElementById('proposedActionSummary'),
    approvalComment: document.getElementById('approvalComment'),
    approveBtn: document.getElementById('approveBtn'),
    rejectBtn: document.getElementById('rejectBtn'),

    // Execution
    executionSection: document.getElementById('executionSection'),
    executeBtn: document.getElementById('executeBtn'),

    // History
    historyList: document.getElementById('historyList'),
    refreshHistoryBtn: document.getElementById('refreshHistoryBtn'),

    // Loading
    loadingOverlay: document.getElementById('loadingOverlay'),
    loadingText: document.getElementById('loadingText'),
    loadingSteps: document.getElementById('loadingSteps'),
    loadingProgressBar: document.getElementById('loadingProgressBar'),

    // Toast
    toastContainer: document.getElementById('toastContainer'),
};

// Loading steps
const LOADING_STEPS = [
    { id: 'triage', label: 'Triage Agent: Classifying issue...' },
    { id: 'investigation', label: 'Investigation Agent: Analyzing evidence...' },
    { id: 'router', label: 'Router Agent: Determining department...' },
    { id: 'action', label: 'Action Agent: Recommending action...' },
    { id: 'finalizing', label: 'Finalizing report...' },
];

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    checkHealth();
    loadHistory();
    updateProviderBadge();
});

// Event Listeners
function setupEventListeners() {
    // Tab switching
    elements.githubTabBtn.addEventListener('click', () => switchTab('github'));
    elements.manualTabBtn.addEventListener('click', () => switchTab('manual'));

    // Form submissions
    elements.investigateGithubBtn.addEventListener('click', () => investigateGithub());
    elements.investigateManualBtn.addEventListener('click', () => investigateManual());

    // New investigation button
    elements.newInvestigationBtn.addEventListener('click', () => showNewInvestigation());

    // Agent tabs
    elements.agentTabs.forEach(tab => {
        tab.addEventListener('click', () => switchAgentTab(tab.dataset.agent));
    });

    // Approval
    elements.approveBtn.addEventListener('click', () => approveInvestigation());
    elements.rejectBtn.addEventListener('click', () => rejectInvestigation());

    // Execution
    elements.executeBtn.addEventListener('click', () => executeInvestigation());

    // History
    elements.refreshHistoryBtn.addEventListener('click', loadHistory);

    // Form validation
    elements.manualTitle.addEventListener('input', () => {
        elements.investigateManualBtn.disabled = !elements.manualTitle.value.trim();
    });
    elements.githubOwner.addEventListener('input', validateGithubForm);
    elements.githubRepo.addEventListener('input', validateGithubForm);
    elements.githubIssue.addEventListener('input', validateGithubForm);
}

// Tab switching
function switchTab(tab) {
    // Update buttons
    document.querySelectorAll('[data-tab]').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
        btn.setAttribute('aria-selected', btn.dataset.tab === tab);
    });

    // Update content
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.toggle('active', content.id === `${tab}Tab`);
    });
}

function switchAgentTab(agent) {
    elements.agentTabs.forEach(tab => {
        tab.classList.toggle('active', tab.dataset.agent === agent);
        tab.setAttribute('aria-selected', tab.dataset.agent === agent);
    });

    document.querySelectorAll('.agent-tabs ~ .tab-content').forEach(content => {
        content.classList.toggle('active', content.id === `${agent}Content`);
    });
}

function validateGithubForm() {
    const owner = elements.githubOwner.value.trim();
    const repo = elements.githubRepo.value.trim();
    const issueNumber = elements.githubIssue.value.trim();
    elements.investigateGithubBtn.disabled = !owner || !repo || !issueNumber;
}

// API Helpers
async function apiRequest(endpoint, options = {}) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers,
        },
        ...options,
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
}

// Health Check
async function checkHealth() {
    try {
        const data = await apiRequest('/health');
        elements.statusIndicator.classList.remove('disconnected');
        elements.statusText.textContent = 'Connected';
    } catch (e) {
        elements.statusIndicator.classList.add('disconnected');
        elements.statusText.textContent = 'Disconnected';
    }
}

function updateProviderBadge() {
    const provider = 'Gemini'; // Could be read from meta tag or config
    if (elements.providerBadge) {
        elements.providerBadge.querySelector('.provider-text').textContent = provider;
    }
}

// GitHub Investigation
async function investigateGithub() {
    const owner = elements.githubOwner.value.trim();
    const repo = elements.githubRepo.value.trim();
    const issueNumber = parseInt(elements.githubIssue.value.trim(), 10);

    if (!owner || !repo || !issueNumber) {
        showToast('Please fill in all GitHub fields', 'error');
        return;
    }

    setLoading(true, 'investigating');
    setButtonLoading(elements.investigateGithubBtn, true);

    try {
        const investigation = await apiRequest('/investigations', {
            method: 'POST',
            body: JSON.stringify({ owner, repo, issue_number: issueNumber }),
        });
        showResults(investigation);
        showToast('Investigation complete', 'success');
    } catch (e) {
        showToast(`Failed to investigate: ${e.message}`, 'error');
    } finally {
        setLoading(false);
        setButtonLoading(elements.investigateGithubBtn, false);
    }
}

// Manual Investigation
async function investigateManual() {
    const title = elements.manualTitle.value.trim();
    const description = elements.manualDescription.value.trim();
    const labels = elements.manualLabels.value.split(',').map(l => l.trim()).filter(Boolean);

    if (!title) {
        showToast('Please enter a title', 'error');
        return;
    }

    setLoading(true, 'investigating');
    setButtonLoading(elements.investigateManualBtn, true);

    try {
        const investigation = await apiRequest('/investigations/manual', {
            method: 'POST',
            body: JSON.stringify({ title, description, labels, author: 'manual' }),
        });
        showResults(investigation);
        showToast('Investigation complete', 'success');
    } catch (e) {
        showToast(`Failed to investigate: ${e.message}`, 'error');
    } finally {
        setLoading(false);
        setButtonLoading(elements.investigateManualBtn, false);
    }
}

// Show Results
function showResults(investigation) {
    currentCaseId = investigation.case_id;
    currentInvestigation = investigation;

    // Update UI
    elements.caseIdDisplay.textContent = investigation.case_id;

    // Render agent results
    renderTriage(investigation.triage_output);
    renderInvestigation(investigation.investigation_output);
    renderRouter(investigation.router_output);
    renderAction(investigation.action_output);
    renderFinalReport(investigation.final_report);

    // Update tab badges
    updateTabBadges(investigation);

    // Show approval section if pending
    if (investigation.approval_status === 'PENDING') {
        elements.approvalSection.classList.remove('hidden');
        elements.executionSection.classList.add('hidden');
        renderProposedAction(investigation.proposed_action);
    } else if (investigation.approval_status === 'APPROVED') {
        elements.approvalSection.classList.add('hidden');
        if (investigation.execution_status !== 'EXECUTED') {
            elements.executionSection.classList.remove('hidden');
        }
    } else {
        elements.approvalSection.classList.add('hidden');
        elements.executionSection.classList.add('hidden');
    }

    // Switch panels
    elements.newInvestigationPanel.classList.add('hidden');
    elements.resultsPanel.classList.remove('hidden');

    // Reset to triage tab
    switchAgentTab('triage');

    // Refresh history
    loadHistory();
}

// Show New Investigation Form
function showNewInvestigation() {
    currentCaseId = null;
    currentInvestigation = null;

    // Reset forms
    elements.githubOwner.value = '';
    elements.githubRepo.value = '';
    elements.githubIssue.value = '';
    elements.manualTitle.value = '';
    elements.manualDescription.value = '';
    elements.manualLabels.value = '';

    // Reset button states
    elements.investigateGithubBtn.disabled = true;
    elements.investigateManualBtn.disabled = true;

    // Switch panels
    elements.resultsPanel.classList.add('hidden');
    elements.newInvestigationPanel.classList.remove('hidden');
    switchTab('github');
}

// Update Tab Badges
function updateTabBadges(investigation) {
    const badges = elements.tabBadges;
    const agents = [
        { key: 'triage', data: investigation.triage_output },
        { key: 'investigation', data: investigation.investigation_output },
        { key: 'router', data: investigation.router_output },
        { key: 'action', data: investigation.action_output },
    ];

    agents.forEach(({ key, data }) => {
        const badge = badges[key];
        if (badge && data && data.confidence !== undefined) {
            badge.textContent = `${(data.confidence * 100).toFixed(0)}%`;
            badge.style.display = 'inline-flex';
        } else if (badge) {
            badge.style.display = 'none';
        }
    });
}

// Render Agent Results
function renderTriage(data) {
    const container = document.getElementById('triageResult');
    if (!data) {
        container.innerHTML = '<p class="loading-state">No data</p>';
        return;
    }

    container.innerHTML = `
        <div class="result-field">
            <h4>Category</h4>
            <p>${escapeHtml(data.category || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Severity</h4>
            <p>${escapeHtml(data.severity || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Priority</h4>
            <p>${escapeHtml(data.priority || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Summary</h4>
            <p>${escapeHtml(data.summary || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Symptoms</h4>
            <ul>${(data.symptoms || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Potential Impact</h4>
            <p>${escapeHtml(data.potential_impact || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Supporting Evidence</h4>
            <ul>${(data.supporting_evidence || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Confidence</h4>
            <div class="confidence">
                <span>${(data.confidence || 0).toFixed(2)}</span>
                <div class="confidence-bar">
                    <div class="confidence-fill ${getConfidenceClass(data.confidence)}" style="width: ${(data.confidence || 0) * 100}%"></div>
                </div>
            </div>
        </div>
    `;
}

function renderInvestigation(data) {
    const container = document.getElementById('investigationResult');
    if (!data) {
        container.innerHTML = '<p class="loading-state">No data</p>';
        return;
    }

    container.innerHTML = `
        <div class="result-field">
            <h4>Investigation Summary</h4>
            <p>${escapeHtml(data.investigation_summary || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Observed Facts</h4>
            <ul>${(data.observed_facts || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Potential Root Causes</h4>
            <ul>${(data.potential_root_causes || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Supporting Evidence</h4>
            <ul>${(data.supporting_evidence || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Missing Information</h4>
            <ul>${(data.missing_information || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Recommended Next Steps</h4>
            <ul>${(data.recommended_investigation_steps || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Confidence</h4>
            <div class="confidence">
                <span>${(data.confidence || 0).toFixed(2)}</span>
                <div class="confidence-bar">
                    <div class="confidence-fill ${getConfidenceClass(data.confidence)}" style="width: ${(data.confidence || 0) * 100}%"></div>
                </div>
            </div>
        </div>
    `;
}

function renderRouter(data) {
    const container = document.getElementById('routerResult');
    if (!data) {
        container.innerHTML = '<p class="loading-state">No data</p>';
        return;
    }

    container.innerHTML = `
        <div class="result-field">
            <h4>Recommended Department</h4>
            <p style="font-weight: 600; color: var(--accent-primary);">${escapeHtml(data.recommended_department || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Routing Reason</h4>
            <p>${escapeHtml(data.routing_reason || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Priority</h4>
            <p>${escapeHtml(data.priority || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Supporting Evidence</h4>
            <ul>${(data.supporting_evidence || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Confidence</h4>
            <div class="confidence">
                <span>${(data.confidence || 0).toFixed(2)}</span>
                <div class="confidence-bar">
                    <div class="confidence-fill ${getConfidenceClass(data.confidence)}" style="width: ${(data.confidence || 0) * 100}%"></div>
                </div>
            </div>
        </div>
    `;
}

function renderAction(data) {
    const container = document.getElementById('actionResult');
    if (!data) {
        container.innerHTML = '<p class="loading-state">No data</p>';
        return;
    }

    container.innerHTML = `
        <div class="result-field">
            <h4>Recommended Action</h4>
            <p>${escapeHtml(data.recommended_action || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Reason</h4>
            <p>${escapeHtml(data.reason || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Responsible Department</h4>
            <p>${escapeHtml(data.responsible_department || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Expected Outcome</h4>
            <p>${escapeHtml(data.expected_outcome || 'N/A')}</p>
        </div>
        <div class="result-field">
            <h4>Risks</h4>
            <ul>${(data.risks || []).map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
        <div class="result-field">
            <h4>Approval Required</h4>
            <p>${data.approval_required ? 'Yes' : 'No'}</p>
        </div>
        <div class="result-field">
            <h4>Confidence</h4>
            <div class="confidence">
                <span>${(data.confidence || 0).toFixed(2)}</span>
                <div class="confidence-bar">
                    <div class="confidence-fill ${getConfidenceClass(data.confidence)}" style="width: ${(data.confidence || 0) * 100}%"></div>
                </div>
            </div>
        </div>
    `;
}

function renderProposedAction(data) {
    if (!data) return;

    elements.proposedActionSummary.innerHTML = `
        <div class="action-row">
            <span class="action-label">Action:</span>
            <span class="action-value">${escapeHtml(data.recommended_action || 'N/A')}</span>
        </div>
        <div class="action-row">
            <span class="action-label">Department:</span>
            <span class="action-value">${escapeHtml(data.responsible_department || 'N/A')}</span>
        </div>
        <div class="action-row">
            <span class="action-label">Expected Outcome:</span>
            <span class="action-value">${escapeHtml(data.expected_outcome || 'N/A')}</span>
        </div>
        <div class="action-row">
            <span class="action-label">Risks:</span>
            <span class="action-value">${(data.risks || []).join(', ') || 'None'}</span>
        </div>
    `;
}

function renderFinalReport(report) {
    const container = document.getElementById('finalReport');
    if (!report) {
        container.textContent = 'Report not available';
        return;
    }
    container.textContent = report;
}

// Approval Actions
async function approveInvestigation() {
    if (!currentCaseId) return;

    const comment = elements.approvalComment.value.trim();

    try {
        const investigation = await apiRequest(`/investigations/${currentCaseId}/approve`, {
            method: 'POST',
            body: JSON.stringify({ comment }),
        });
        currentInvestigation = investigation;
        showResults(investigation);
        loadHistory();
        showToast('Investigation approved', 'success');
    } catch (e) {
        showToast(`Failed to approve: ${e.message}`, 'error');
    }
}

async function rejectInvestigation() {
    if (!currentCaseId) return;

    const comment = elements.approvalComment.value.trim();

    if (!comment) {
        showToast('Please provide a reason for rejection', 'error');
        return;
    }

    try {
        const investigation = await apiRequest(`/investigations/${currentCaseId}/reject`, {
            method: 'POST',
            body: JSON.stringify({ comment }),
        });
        currentInvestigation = investigation;
        showResults(investigation);
        loadHistory();
        showToast('Investigation rejected', 'warning');
    } catch (e) {
        showToast(`Failed to reject: ${e.message}`, 'error');
    }
}

// Execution
async function executeInvestigation() {
    if (!currentCaseId) return;

    try {
        const investigation = await apiRequest(`/investigations/${currentCaseId}/execute`, {
            method: 'POST',
        });
        currentInvestigation = investigation;
        showResults(investigation);
        loadHistory();
        showToast('Action marked as executed', 'success');
    } catch (e) {
        showToast(`Failed to execute: ${e.message}`, 'error');
    }
}

// History
async function loadHistory() {
    try {
        const cases = await apiRequest('/investigations?limit=20');
        renderHistory(cases);
        updateStats(cases);
    } catch (e) {
        elements.historyList.innerHTML = `<div class="loading-state">Failed to load history: ${e.message}</div>`;
    }
}

function updateStats(cases) {
    if (!elements.statTotal) return;

    const total = cases.length;
    const pending = cases.filter(c => c.approval_status === 'PENDING').length;
    const approved = cases.filter(c => c.approval_status === 'APPROVED').length;
    const executed = cases.filter(c => c.execution_status === 'EXECUTED').length;

    elements.statTotal.textContent = total;
    elements.statPending.textContent = pending;
    elements.statApproved.textContent = approved;
    elements.statExecuted.textContent = executed;
}

function renderHistory(cases) {
    if (!cases.length) {
        elements.historyList.innerHTML = '<div class="loading-state">No investigations yet</div>';
        return;
    }

    elements.historyList.innerHTML = cases.map(c => `
        <div class="history-item" onclick="viewCase('${c.case_id}')">
            <div class="history-item-info">
                <span class="history-item-title">${escapeHtml(c.issue_title || 'Untitled')}</span>
                <div class="history-item-meta">
                    <span class="history-item-status status-${c.approval_status.toLowerCase()}">${c.approval_status}</span>
                    <span class="history-item-date">${formatDate(c.created_at)}</span>
                    ${c.source_ref ? `<span class="history-item-source">${escapeHtml(c.source_ref)}</span>` : ''}
                </div>
            </div>
        </div>
    `).join('');
}

// View Case from History
async function viewCase(caseId) {
    try {
        const investigation = await apiRequest(`/investigations/${caseId}`);
        showResults(investigation);
    } catch (e) {
        showToast(`Failed to load case: ${e.message}`, 'error');
    }
}

// Loading Overlay
function setLoading(show, phase = null) {
    if (show) {
        elements.loadingOverlay.classList.remove('hidden');

        // Build loading steps
        if (phase === 'investigating') {
            elements.loadingSteps.innerHTML = LOADING_STEPS.map((step, i) => `
                <div class="loading-step" id="step-${step.id}">
                    <span>${step.label}</span>
                </div>
            `).join('');

            // Animate progress bar
            let progress = 0;
            const interval = setInterval(() => {
                progress += Math.random() * 15 + 5;
                if (progress > 90) progress = 90;
                if (elements.loadingProgressBar) {
                    elements.loadingProgressBar.style.width = `${progress}%`;
                }
                if (progress >= 90) clearInterval(interval);
            }, 800);
        }
    } else {
        if (elements.loadingProgressBar) {
            elements.loadingProgressBar.style.width = '100%';
        }
        setTimeout(() => {
            elements.loadingOverlay.classList.add('hidden');
            if (elements.loadingProgressBar) {
                elements.loadingProgressBar.style.width = '0%';
            }
        }, 500);
    }
}

// Update loading step
function updateLoadingStep(stepId) {
    document.querySelectorAll('.loading-step').forEach(step => {
        step.classList.remove('active', 'done');
    });

    const target = document.getElementById(`step-${stepId}`);
    if (target) {
        let found = false;
        document.querySelectorAll('.loading-step').forEach(step => {
            if (step === target) found = true;
            if (!found) step.classList.add('done');
            if (step === target) step.classList.add('active');
        });
    }
}

// Button Loading State
function setButtonLoading(button, loading) {
    if (loading) {
        button.classList.add('loading');
        button.disabled = true;
    } else {
        button.classList.remove('loading');
        button.disabled = false;
    }
}

// Toast Notifications
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.style.cssText = `
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 14px 18px;
        background: var(--bg-card);
        border: 1px solid var(--border-default);
        border-radius: var(--radius-md);
        box-shadow: var(--shadow-lg);
        color: var(--text-primary);
        font-size: 0.85rem;
        animation: slideIn 0.3s ease-out;
        max-width: 360px;
    `;

    const icons = {
        success: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--success)" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
        error: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--danger)" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
        warning: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--warning)" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
        info: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--info)" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    };

    toast.innerHTML = `${icons[type] || icons.info}<span>${escapeHtml(message)}</span>`;
    elements.toastContainer.appendChild(toast);

    // Auto remove
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease-in forwards';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Add toast animations to document
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from { opacity: 0; transform: translateX(100%); }
        to { opacity: 1; transform: translateX(0); }
    }
    @keyframes slideOut {
        from { opacity: 1; transform: translateX(0); }
        to { opacity: 0; transform: translateX(100%); }
    }
`;
document.head.appendChild(style);

// API Helpers
async function apiRequest(endpoint, options = {}) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers,
        },
        ...options,
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
}

// Utility Functions
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function getConfidenceClass(confidence) {
    if (confidence >= 0.7) return 'confidence-high';
    if (confidence >= 0.4) return 'confidence-medium';
    return 'confidence-low';
}

function formatDate(timestamp) {
    if (!timestamp) return 'N/A';
    const date = new Date(timestamp * 1000);
    return date.toLocaleString(undefined, {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
    });
}

// Make viewCase globally available
window.viewCase = viewCase;