// ================= LEADSPHERE CRM FRONTEND CONTROLLER =================

// --- Global App State ---
const state = {
    token: localStorage.getItem('crm_token') || '',
    username: '',
    activeTab: 'dashboard',
    leads: [],
    activeLeadId: null,
    deleteTargetLeadId: null,
    sortCol: 'created_at',
    sortOrder: 'desc',
    charts: {
        trend: null,
        sources: null
    }
};

// --- API Helpers ---
const api = {
    getHeaders() {
        return {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${state.token}`
        };
    },
    
    async request(url, method = 'GET', body = null) {
        const config = {
            method,
            headers: this.getHeaders()
        };
        if (body) {
            config.body = JSON.stringify(body);
        }
        
        try {
            const response = await fetch(url, config);
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'API Request Failed');
            }
            return data;
        } catch (err) {
            console.error(`API Error (${method} ${url}):`, err);
            throw err;
        }
    }
};

// ================= INITIALIZATION & AUTHENTICATION =================
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

async function initApp() {
    setupEventListeners();
    setupIframeLogger();
    
    if (state.token) {
        // Validate existing token
        try {
            const response = await fetch('/api/auth/session', {
                headers: { 'Authorization': `Bearer ${state.token}` }
            });
            const data = await response.json();
            
            if (data.logged_in) {
                state.username = data.username;
                showMainCRM();
                return;
            }
        } catch (err) {
            console.error('Session validation error:', err);
        }
    }
    
    // Default: Show login screen
    showLogin();
}

function showLogin() {
    localStorage.removeItem('crm_token');
    state.token = '';
    state.username = '';
    document.getElementById('login-screen').classList.remove('hidden');
}

function showMainCRM() {
    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('admin-display-name').textContent = state.username;
    
    // Select active tab and load data
    switchTab(state.activeTab);
}

// ================= NAVIGATION TAB ROUTING =================
function switchTab(tabId) {
    state.activeTab = tabId;
    
    // Toggle nav active classes
    document.querySelectorAll('.nav-menu .nav-item').forEach(item => {
        if (item.getAttribute('data-tab') === tabId) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });
    
    // Toggle view elements active states
    document.querySelectorAll('main.main-content > div').forEach(view => {
        if (view.id === `tab-${tabId}`) {
            view.classList.add('active');
        } else {
            view.classList.remove('active');
        }
    });
    
    // Load appropriate tab data
    if (tabId === 'dashboard') {
        loadDashboardMetrics();
    } else if (tabId === 'leads') {
        loadLeadsList();
    } else if (tabId === 'simulator') {
        refreshSimulatorFrame();
    }
}

// ================= LOGIN & LOGOUT HANDLERS =================
document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const usernameInput = document.getElementById('username').value.trim();
    const passwordInput = document.getElementById('password').value;
    const errorAlert = document.getElementById('login-error-alert');
    const submitBtn = document.getElementById('btn-login-submit');
    
    errorAlert.style.display = 'none';
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Authenticating...';
    
    try {
        const response = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: usernameInput, password: passwordInput })
        });
        const data = await response.json();
        
        if (response.ok && data.success) {
            state.token = data.token;
            state.username = data.username;
            localStorage.setItem('crm_token', data.token);
            
            // Clear inputs
            document.getElementById('username').value = '';
            document.getElementById('password').value = '';
            
            showMainCRM();
        } else {
            errorAlert.textContent = data.error || 'Invalid credentials';
            errorAlert.style.display = 'block';
        }
    } catch (err) {
        errorAlert.textContent = 'Server connection failure. Please try again.';
        errorAlert.style.display = 'block';
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<span>Sign In</span> <i class="fa-solid fa-arrow-right-to-bracket"></i>';
    }
});

async function logoutAdmin() {
    try {
        await fetch('/api/auth/logout', {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
    } catch (err) {
        console.error('Logout error:', err);
    }
    showLogin();
}

// ================= DASHBOARD CONTROLLERS =================
async function loadDashboardMetrics() {
    try {
        const data = await api.request('/api/admin/metrics');
        
        // 1. Update KPI Values
        document.getElementById('kpi-total').textContent = data.total_leads;
        document.getElementById('kpi-new').textContent = data.new_leads;
        document.getElementById('kpi-contacted').textContent = data.contacted_leads;
        document.getElementById('kpi-converted').textContent = data.converted_leads;
        document.getElementById('kpi-rate').textContent = `${data.conversion_rate}%`;
        
        // 2. Render Charts
        renderTrendChart(data.chart_trend_labels, data.chart_trend_data);
        renderSourcesChart(data.sources_data);
        
    } catch (err) {
        console.error('Failed to load dashboard metrics:', err);
    }
}

function renderTrendChart(labels, dataValues) {
    const ctx = document.getElementById('trendChart').getContext('2d');
    if (state.charts.trend) {
        state.charts.trend.destroy();
    }
    
    state.charts.trend = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Inbound Leads',
                data: dataValues,
                borderColor: '#6366f1',
                backgroundColor: 'rgba(99, 102, 241, 0.08)',
                borderWidth: 3,
                fill: true,
                tension: 0.35,
                pointBackgroundColor: '#6366f1',
                pointBorderColor: '#fff',
                pointBorderWidth: 2,
                pointRadius: 5,
                pointHoverRadius: 7
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255, 255, 255, 0.04)' },
                    ticks: { color: '#94a3b8', stepSize: 1, precision: 0 }
                },
                x: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8' }
                }
            }
        }
    });
}

function renderSourcesChart(sources) {
    const ctx = document.getElementById('sourcesChart').getContext('2d');
    if (state.charts.sources) {
        state.charts.sources.destroy();
    }
    
    const labels = sources.map(s => s.source);
    const dataValues = sources.map(s => s.count);
    
    // Curated sleek theme colors
    const colors = [
        '#6366f1', // Indigo
        '#0ea5e9', // Sky Blue
        '#10b981', // Emerald
        '#f59e0b', // Amber
        '#8b5cf6', // Violet
        '#ec4899', // Pink
        '#64748b'  // Slate
    ];
    
    state.charts.sources = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: dataValues,
                backgroundColor: colors.slice(0, labels.length),
                borderWidth: 2,
                borderColor: '#0f172a'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { color: '#94a3b8', padding: 16, font: { size: 12 } }
                }
            },
            cutout: '68%'
        }
    });
}

// ================= LEADS MANAGER CONTROLLERS =================
async function loadLeadsList() {
    const searchVal = document.getElementById('search-input').value.trim();
    const statusVal = document.getElementById('filter-status').value;
    const sourceVal = document.getElementById('filter-source').value;
    
    let url = `/api/admin/leads?sort_by=${state.sortCol}&sort_order=${state.sortOrder}`;
    if (searchVal) url += `&search=${encodeURIComponent(searchVal)}`;
    if (statusVal) url += `&status=${encodeURIComponent(statusVal)}`;
    if (sourceVal) url += `&source=${encodeURIComponent(sourceVal)}`;
    
    try {
        const leads = await api.request(url);
        state.leads = leads;
        renderLeadsTable(leads);
    } catch (err) {
        console.error('Failed to load leads:', err);
    }
}

function renderLeadsTable(leads) {
    const tbody = document.getElementById('leads-table-body');
    const emptyState = document.getElementById('leads-empty-state');
    const tableElement = document.getElementById('leads-table');
    
    tbody.innerHTML = '';
    
    if (leads.length === 0) {
        tableElement.style.display = 'none';
        emptyState.style.display = 'block';
        return;
    }
    
    tableElement.style.display = 'table';
    emptyState.style.display = 'none';
    
    leads.forEach(lead => {
        const tr = document.createElement('tr');
        
        // Inline Status Dropdown Select
        const statusSelectHtml = `
            <select class="status-dropdown" data-id="${lead.id}">
                <option value="new" ${lead.status === 'new' ? 'selected' : ''}>New</option>
                <option value="contacted" ${lead.status === 'contacted' ? 'selected' : ''}>Contacted</option>
                <option value="converted" ${lead.status === 'converted' ? 'selected' : ''}>Converted</option>
            </select>
        `;
        
        // Format Date
        const dateObj = new Date(lead.created_at.replace(/-/g, '/')); // Handle date spacing
        const formattedDate = dateObj.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
        
        tr.innerHTML = `
            <td>
                <div class="lead-name-cell">
                    <strong>${escapeHTML(lead.name)}</strong>
                    <span class="lead-company">${lead.company ? escapeHTML(lead.company) : 'Personal / Individual'}</span>
                </div>
            </td>
            <td>
                <div>${escapeHTML(lead.email)}</div>
                <div class="lead-company">${lead.phone ? escapeHTML(lead.phone) : ''}</div>
            </td>
            <td>
                <span class="status-badge" style="background-color:rgba(255,255,255,0.03); color:var(--text-secondary); border: 1px solid var(--border)">
                    ${escapeHTML(lead.source)}
                </span>
            </td>
            <td>${statusSelectHtml}</td>
            <td>${formattedDate}</td>
            <td>
                <div class="actions-cell">
                    <button class="action-btn btn-notes" data-id="${lead.id}" title="Timeline & Notes">
                        <i class="fa-regular fa-comments"></i>
                    </button>
                    <button class="action-btn btn-edit-lead" data-id="${lead.id}" title="Edit Info">
                        <i class="fa-regular fa-pen-to-square"></i>
                    </button>
                    <button class="action-btn btn-delete-lead" data-id="${lead.id}" title="Delete Lead">
                        <i class="fa-regular fa-trash-can"></i>
                    </button>
                </div>
            </td>
        `;
        
        tbody.appendChild(tr);
    });
    
    // Add Event listeners to dynamically rendered status selectors
    tbody.querySelectorAll('.status-dropdown').forEach(select => {
        select.addEventListener('change', async (e) => {
            const leadId = e.target.getAttribute('data-id');
            const newStatus = e.target.value;
            
            // Highlight element temporarily
            e.target.style.borderColor = 'var(--primary)';
            
            try {
                await api.request(`/api/admin/leads/${leadId}/status`, 'PATCH', { status: newStatus });
                // Reload metrics silently to update header widgets
                loadDashboardMetrics();
            } catch (err) {
                alert('Failed to update lead status: ' + err.message);
                loadLeadsList(); // Revert selection
            } finally {
                e.target.style.borderColor = 'var(--border)';
            }
        });
    });
    
    // Add Event listeners to action buttons
    tbody.querySelectorAll('.btn-notes').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const id = e.currentTarget.getAttribute('data-id');
            openDetailsDrawer(id);
        });
    });
    
    tbody.querySelectorAll('.btn-edit-lead').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const id = e.currentTarget.getAttribute('data-id');
            openLeadModal(id);
        });
    });
    
    tbody.querySelectorAll('.btn-delete-lead').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const id = e.currentTarget.getAttribute('data-id');
            openDeleteConfirmModal(id);
        });
    });
}

// ================= DETAILS DRAWER (TIMELINE & NOTES) =================
async function openDetailsDrawer(leadId) {
    state.activeLeadId = leadId;
    
    try {
        const lead = await api.request(`/api/admin/leads/${leadId}`);
        const notes = await api.request(`/api/admin/leads/${leadId}/notes`);
        
        // Populate profile info
        document.getElementById('drawer-lead-name').textContent = lead.name;
        document.getElementById('drawer-lead-company').textContent = lead.company || 'None';
        document.getElementById('drawer-lead-email').textContent = lead.email;
        document.getElementById('drawer-lead-phone').textContent = lead.phone || 'None';
        document.getElementById('drawer-lead-source').textContent = lead.source;
        document.getElementById('drawer-lead-status').textContent = lead.status.toUpperCase();
        document.getElementById('drawer-lead-message').textContent = lead.message || 'No project details provided.';
        
        // Render timeline notes
        renderNotesTimeline(notes);
        
        // Clear new note text
        document.getElementById('drawer-new-note').value = '';
        
        // Open Drawer UI
        document.getElementById('drawer-overlay').classList.add('active');
        document.getElementById('details-drawer').classList.add('active');
        
    } catch (err) {
        alert('Failed to load lead details: ' + err.message);
    }
}

function closeDetailsDrawer() {
    state.activeLeadId = null;
    document.getElementById('drawer-overlay').classList.remove('active');
    document.getElementById('details-drawer').classList.remove('active');
}

function renderNotesTimeline(notes) {
    const timeline = document.getElementById('drawer-timeline');
    timeline.innerHTML = '';
    
    if (notes.length === 0) {
        timeline.innerHTML = '<div style="color:var(--text-muted); font-size:0.88rem; padding: 10px 0;">No follow-up notes written yet.</div>';
        return;
    }
    
    notes.forEach((note, index) => {
        const item = document.createElement('div');
        item.className = 'timeline-item';
        if (index === notes.length - 1) {
            item.classList.add('latest');
        }
        
        const dateObj = new Date(note.created_at.replace(/-/g, '/'));
        const timeStr = dateObj.toLocaleString(undefined, { 
            month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' 
        });
        
        item.innerHTML = `
            <div class="timeline-marker"></div>
            <div class="timeline-content">
                <div class="timeline-time">${timeStr}</div>
                <div class="timeline-text">${escapeHTML(note.content)}</div>
            </div>
        `;
        
        timeline.appendChild(item);
    });
    
    // Auto-scroll timeline to bottom
    setTimeout(() => {
        const container = document.querySelector('.drawer-content');
        container.scrollTop = container.scrollHeight;
    }, 50);
}

document.getElementById('drawer-note-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const noteTextarea = document.getElementById('drawer-new-note');
    const content = noteTextarea.value.trim();
    if (!content || !state.activeLeadId) return;
    
    try {
        await api.request(`/api/admin/leads/${state.activeLeadId}/notes`, 'POST', { content });
        noteTextarea.value = '';
        
        // Reload notes list
        const updatedNotes = await api.request(`/api/admin/leads/${state.activeLeadId}/notes`);
        renderNotesTimeline(updatedNotes);
    } catch (err) {
        alert('Failed to save follow-up note: ' + err.message);
    }
});

// ================= CREATE & EDIT LEAD MODAL =================
function openLeadModal(leadId = null) {
    const modal = document.getElementById('lead-modal-overlay');
    const form = document.getElementById('lead-modal-form');
    const title = document.getElementById('modal-title');
    
    form.reset();
    
    if (leadId) {
        // Mode: Edit Lead
        title.textContent = 'Edit Lead Details';
        document.getElementById('lead-form-id').value = leadId;
        
        const lead = state.leads.find(l => l.id == leadId);
        if (lead) {
            document.getElementById('lead-form-name').value = lead.name;
            document.getElementById('lead-form-email').value = lead.email;
            document.getElementById('lead-form-phone').value = lead.phone || '';
            document.getElementById('lead-form-company').value = lead.company || '';
            document.getElementById('lead-form-source').value = lead.source;
            document.getElementById('lead-form-status').value = lead.status;
            document.getElementById('lead-form-message').value = lead.message || '';
        }
    } else {
        // Mode: Create Lead
        title.textContent = 'Create New Lead';
        document.getElementById('lead-form-id').value = '';
        document.getElementById('lead-form-source').value = 'Manual';
        document.getElementById('lead-form-status').value = 'new';
    }
    
    modal.classList.add('active');
}

function closeLeadModal() {
    document.getElementById('lead-modal-overlay').classList.remove('active');
}

document.getElementById('btn-save-lead-modal').addEventListener('click', async () => {
    const leadId = document.getElementById('lead-form-id').value;
    
    const payload = {
        name: document.getElementById('lead-form-name').value.trim(),
        email: document.getElementById('lead-form-email').value.trim(),
        phone: document.getElementById('lead-form-phone').value.trim(),
        company: document.getElementById('lead-form-company').value.trim(),
        source: document.getElementById('lead-form-source').value,
        status: document.getElementById('lead-form-status').value,
        message: document.getElementById('lead-form-message').value.trim()
    };
    
    if (!payload.name || !payload.email) {
        alert('Please fill out Name and Email fields.');
        return;
    }
    
    try {
        if (leadId) {
            // Edit existing lead details
            await api.request(`/api/admin/leads/${leadId}`, 'PUT', payload);
        } else {
            // Create new manual lead
            await api.request('/api/admin/leads', 'POST', payload);
        }
        
        closeLeadModal();
        loadLeadsList();
        loadDashboardMetrics();
    } catch (err) {
        alert('Operation failed: ' + err.message);
    }
});

// ================= DELETE CONFIRMATION MODAL =================
function openDeleteConfirmModal(leadId) {
    state.deleteTargetLeadId = leadId;
    document.getElementById('confirm-modal-overlay').classList.add('active');
}

function closeDeleteConfirmModal() {
    state.deleteTargetLeadId = null;
    document.getElementById('confirm-modal-overlay').classList.remove('active');
}

document.getElementById('btn-action-confirm-modal').addEventListener('click', async () => {
    if (!state.deleteTargetLeadId) return;
    
    try {
        await api.request(`/api/admin/leads/${state.deleteTargetLeadId}`, 'DELETE');
        closeDeleteConfirmModal();
        loadLeadsList();
        loadDashboardMetrics();
    } catch (err) {
        alert('Deletion failed: ' + err.message);
    }
});

// ================= DYNAMIC FORM SIMULATOR IFRAME LOGS INTERCEPTOR =================
function refreshSimulatorFrame() {
    document.getElementById('simulator-iframe').src = 'website.html';
}

function setupIframeLogger() {
    const iframe = document.getElementById('simulator-iframe');
    const consoleLogs = document.getElementById('console-logs');
    
    // Clear logs button
    document.getElementById('btn-clear-console').addEventListener('click', () => {
        consoleLogs.innerHTML = `
            <div style="color:var(--text-muted); font-size:0.75rem;">Logger cleared. Waiting for actions...</div>
        `;
    });
    
    iframe.addEventListener('load', () => {
        const iframeWindow = iframe.contentWindow;
        if (!iframeWindow) return;
        
        // Intercept fetch API inside iframe
        const originalFetch = iframeWindow.fetch;
        iframeWindow.fetch = async function(...args) {
            const url = args[0];
            const options = args[1] || {};
            
            // Check if post corresponds to submitting the contact form
            if (url === '/api/leads' && options.method === 'POST') {
                const payload = JSON.parse(options.body);
                appendLogEntry('POST', '/api/leads', payload, null, 'PENDING');
                
                try {
                    const response = await originalFetch.apply(this, args);
                    const responseClone = response.clone();
                    const data = await responseClone.json();
                    
                    appendLogEntry('POST', '/api/leads', payload, data, response.status);
                    
                    // Reload dashboard metrics and leads table in background since a lead was created
                    loadDashboardMetrics();
                    loadLeadsList();
                    
                    return response;
                } catch (err) {
                    appendLogEntry('POST', '/api/leads', payload, { error: err.message }, 'FAILED');
                    throw err;
                }
            }
            
            return originalFetch.apply(this, args);
        };
    });
}

function appendLogEntry(method, url, requestBody, responseBody, status) {
    const consoleLogs = document.getElementById('console-logs');
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    
    let statusClass = 'status-200';
    if (status === 'PENDING') {
        entry.classList.add('post');
        statusClass = 'status-200';
    } else if (status === 'FAILED' || (typeof status === 'number' && status >= 400)) {
        entry.classList.add('error');
        statusClass = 'status-500';
    } else {
        entry.classList.add('success');
        statusClass = 'status-201';
    }
    
    const timeStr = new Date().toLocaleTimeString();
    
    entry.innerHTML = `
        <div class="log-meta">
            <span class="log-method post">${escapeHTML(method)}</span>
            <span class="log-url">${escapeHTML(url)}</span>
            <span class="log-status ${statusClass}">${status}</span>
            <span class="log-time">${timeStr}</span>
        </div>
        <div class="log-body">REQUEST PAYLOAD:\n${JSON.stringify(requestBody, null, 2)}${responseBody ? `\n\nRESPONSE DATA:\n${JSON.stringify(responseBody, null, 2)}` : ''}</div>
    `;
    
    // Remove default placeholder on first real log
    if (consoleLogs.innerHTML.includes('Logger cleared.')) {
        consoleLogs.innerHTML = '';
    }
    
    consoleLogs.appendChild(entry);
    consoleLogs.scrollTop = consoleLogs.scrollHeight;
}

// ================= SYSTEM SETTINGS: CHANGE PASSWORD =================
document.getElementById('settings-password-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const newPass = document.getElementById('new-password').value;
    const confirmPass = document.getElementById('confirm-password').value;
    const msgAlert = document.getElementById('settings-message-alert');
    const errAlert = document.getElementById('settings-error-alert');
    
    msgAlert.style.display = 'none';
    errAlert.style.display = 'none';
    
    if (newPass.length < 6) {
        errAlert.textContent = 'Password must be at least 6 characters.';
        errAlert.style.display = 'block';
        return;
    }
    
    if (newPass !== confirmPass) {
        errAlert.textContent = 'Confirm password does not match new password.';
        errAlert.style.display = 'block';
        return;
    }
    
    try {
        const data = await api.request('/api/admin/change-password', 'POST', { new_password: newPass });
        msgAlert.textContent = data.message || 'Password changed successfully!';
        msgAlert.style.display = 'block';
        
        // Reset form
        document.getElementById('settings-password-form').reset();
    } catch (err) {
        errAlert.textContent = err.message || 'Failed to update password.';
        errAlert.style.display = 'block';
    }
});

// ================= GENERAL ROUTINES & EVENT LISTENERS =================
function setupEventListeners() {
    // 1. Sidebar tab navigation
    document.querySelectorAll('.nav-menu .nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const tabId = item.getAttribute('data-tab');
            switchTab(tabId);
        });
    });
    
    // 2. Sidebar Logout
    document.getElementById('btn-logout-sidebar').addEventListener('click', () => {
        logoutAdmin();
    });
    
    // 3. Toolbar filters change
    document.getElementById('search-input').addEventListener('input', debounce(() => {
        loadLeadsList();
    }, 300));
    
    document.getElementById('filter-status').addEventListener('change', () => {
        loadLeadsList();
    });
    
    document.getElementById('filter-source').addEventListener('change', () => {
        loadLeadsList();
    });
    
    // 4. Modal manual closures
    document.getElementById('btn-close-drawer').addEventListener('click', () => closeDetailsDrawer());
    document.getElementById('drawer-overlay').addEventListener('click', () => closeDetailsDrawer());
    
    document.getElementById('btn-add-manual-lead').addEventListener('click', () => openLeadModal());
    document.getElementById('btn-close-lead-modal').addEventListener('click', () => closeLeadModal());
    document.getElementById('btn-cancel-lead-modal').addEventListener('click', () => closeLeadModal());
    document.getElementById('lead-modal-overlay').addEventListener('click', (e) => {
        if (e.target.id === 'lead-modal-overlay') closeLeadModal();
    });
    
    document.getElementById('btn-close-confirm-modal').addEventListener('click', () => closeDeleteConfirmModal());
    document.getElementById('btn-cancel-confirm-modal').addEventListener('click', () => closeDeleteConfirmModal());
    document.getElementById('confirm-modal-overlay').addEventListener('click', (e) => {
        if (e.target.id === 'confirm-modal-overlay') closeDeleteConfirmModal();
    });
    
    // 5. Simulator reload
    document.getElementById('btn-refresh-simulator').addEventListener('click', () => refreshSimulatorFrame());
    
    // 6. Sorting column headers
    document.querySelectorAll('table.leads-table th.sortable').forEach(th => {
        th.addEventListener('click', () => {
            const col = th.getAttribute('data-sort');
            if (state.sortCol === col) {
                // Toggle order
                state.sortOrder = state.sortOrder === 'asc' ? 'desc' : 'asc';
            } else {
                state.sortCol = col;
                state.sortOrder = 'desc'; // Default new sorting to desc
            }
            
            // Update sort icon visual indicators
            document.querySelectorAll('table.leads-table th.sortable i').forEach(icon => {
                icon.className = 'fa-solid fa-sort'; // Reset all
            });
            const subIcon = th.querySelector('i');
            subIcon.className = state.sortOrder === 'asc' ? 'fa-solid fa-sort-up' : 'fa-solid fa-sort-down';
            
            loadLeadsList();
        });
    });
}

// Helpers
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function escapeHTML(str) {
    if (!str) return '';
    return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}
