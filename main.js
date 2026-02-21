// Global variables
let selectedScheme = '';
let refreshInterval;
let schemeChart = null;
let availableSchemes = new Set(); // Store unique schemes from registry

// Initialize dashboard
document.addEventListener('DOMContentLoaded', function() {
    loadAvailableSchemes(); // Load schemes first
    refreshDashboard();
    refreshLedger();
    loadAnalytics();
    
    // Auto-refresh every 10 seconds
    refreshInterval = setInterval(function() {
        refreshDashboard();
        refreshLedger();
    }, 10000);

    // Mobile menu toggle
    document.querySelector('.menu-toggle').addEventListener('click', function() {
        document.querySelector('.sidebar').classList.toggle('active');
    });

    // Citizen ID input validation
    document.getElementById('citizenId').addEventListener('input', function(e) {
        this.value = this.value.replace(/[^0-9]/g, '').slice(0, 12);
    });

    document.getElementById('modalCitizenId').addEventListener('input', function(e) {
        this.value = this.value.replace(/[^0-9]/g, '').slice(0, 12);
    });
});

// Load available schemes from registry
function loadAvailableSchemes() {
    fetch('/api/schemes')
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                availableSchemes = new Set(data.schemes);
                renderSchemeButtons();
            }
        })
        .catch(error => console.error('Error loading schemes:', error));
}

// Render scheme buttons dynamically
function renderSchemeButtons() {
    const schemeGrid = document.getElementById('schemeGrid');
    const schemes = Array.from(availableSchemes).sort();
    
    if (schemes.length === 0) {
        schemeGrid.innerHTML = '<div class="no-schemes">No schemes available</div>';
        return;
    }

    // Map scheme names to icons
    const schemeIcons = {
        'PM-KISAN': 'fa-seedling',
        'NSAP': 'fa-hand-holding-heart',
        'RSBY': 'fa-hospital',
        'PMAY': 'fa-home',
        'MGNREGA': 'fa-tractor',
        'default': 'fa-tag'
    };

    let buttonsHtml = '';
    schemes.forEach(scheme => {
        const icon = schemeIcons[scheme] || schemeIcons.default;
        buttonsHtml += `
            <button class="scheme-option" onclick="selectScheme('${scheme}')">
                <i class="fas ${icon}"></i>
                ${scheme}
            </button>
        `;
    });
    
    schemeGrid.innerHTML = buttonsHtml;
}

// Show loading overlay
function showLoading() {
    document.getElementById('loadingOverlay').style.display = 'flex';
}

// Hide loading overlay
function hideLoading() {
    document.getElementById('loadingOverlay').style.display = 'none';
}

// Show alert
function showAlert(message, type) {
    const alertDiv = document.getElementById('transactionAlert');
    alertDiv.textContent = message;
    alertDiv.className = 'alert alert-' + type;
    alertDiv.style.display = 'block';

    setTimeout(() => {
        alertDiv.style.display = 'none';
    }, 5000);
}

// Refresh dashboard
function refreshDashboard() {
    fetch('/api/dashboard')
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateDashboardUI(data.data);
            }
        })
        .catch(error => console.error('Error:', error));

    fetch('/api/stats')
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateStatsUI(data.data);
            }
        })
        .catch(error => console.error('Error:', error));
}

// Update dashboard UI
function updateDashboardUI(dashboard) {
    // Update status
    const statusIndicator = document.getElementById('statusIndicator');
    const statusText = document.getElementById('statusText');
    const statusBadge = document.getElementById('statusBadge');
    
    if (dashboard.system_status === 'Active') {
        statusIndicator.style.background = '#48bb78';
        statusText.textContent = 'System Active';
        statusBadge.style.background = 'rgba(72, 187, 120, 0.1)';
    } else if (dashboard.system_status === 'Paused') {
        statusIndicator.style.background = '#ed8936';
        statusText.textContent = 'System Paused';
        statusBadge.style.background = 'rgba(237, 137, 54, 0.1)';
    } else {
        statusIndicator.style.background = '#f56565';
        statusText.textContent = 'System Frozen';
        statusBadge.style.background = 'rgba(245, 101, 101, 0.1)';
    }

    // Update stats
    document.getElementById('budgetRemaining').textContent = 
        '₹' + dashboard.remaining_budget.toLocaleString('en-IN');
    document.getElementById('transactionCount').textContent = 
        dashboard.transaction_count;

    // Update ledger integrity
    const ledgerIntegrity = document.getElementById('ledgerIntegrity');
    if (dashboard.ledger_integrity) {
        ledgerIntegrity.innerHTML = '<i class="fas fa-check-circle" style="color: #48bb78"></i> Verified';
    } else {
        ledgerIntegrity.innerHTML = '<i class="fas fa-exclamation-circle" style="color: #f56565"></i> Tampered';
    }

    // Update budget status
    const budgetStatus = document.getElementById('budgetStatus');
    if (dashboard.remaining_budget > 0) {
        budgetStatus.innerHTML = '<i class="fas fa-check-circle" style="color: #48bb78"></i> Sufficient';
    } else {
        budgetStatus.innerHTML = '<i class="fas fa-exclamation-circle" style="color: #f56565"></i> Exhausted';
    }

    // Enable/disable process button
    document.getElementById('processBtn').disabled = dashboard.system_status !== 'Active';
}

// Update stats UI
function updateStatsUI(stats) {
    document.getElementById('activeCitizens').textContent = stats.active_accounts;
    document.getElementById('aadhaarLinked').textContent = 
        ((stats.aadhaar_linked / stats.total_citizens) * 100).toFixed(1) + '%';
    
    // Update budget details
    const spent = 1000000 - parseFloat(document.getElementById('budgetRemaining').textContent.replace('₹', '').replace(/,/g, ''));
    document.getElementById('spentAmount').textContent = '₹' + spent.toLocaleString('en-IN');
    document.getElementById('remainingAmount').textContent = document.getElementById('budgetRemaining').textContent;
    
    const utilization = stats.budget_utilization;
    document.getElementById('utilizationRate').textContent = utilization.toFixed(1) + '%';
    document.getElementById('budgetPercent').textContent = utilization.toFixed(1) + '%';
    document.getElementById('budgetProgress').style.width = utilization + '%';

    // Update scheme chart
    updateSchemeChart(stats.schemes_distribution);
}

// Update scheme chart
function updateSchemeChart(distribution) {
    const ctx = document.getElementById('schemeChart').getContext('2d');
    
    if (schemeChart) {
        schemeChart.destroy();
    }

    schemeChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: Object.keys(distribution),
            datasets: [{
                data: Object.values(distribution),
                backgroundColor: [
                    '#667eea',
                    '#48bb78',
                    '#ed8936',
                    '#f56565',
                    '#9f7aea'
                ],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '70%',
            plugins: {
                legend: {
                    display: false
                }
            }
        }
    });
}

// Refresh ledger
function refreshLedger() {
    fetch('/api/ledger?lines=15')
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateLedgerUI(data.data);
            }
        })
        .catch(error => console.error('Error:', error));
}

// Update ledger UI
function updateLedgerUI(entries) {
    const tbody = document.getElementById('ledgerBody');
    tbody.innerHTML = '';

    if (entries.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="loading">No transactions found</td></tr>';
        return;
    }

    entries.forEach(entry => {
        const row = tbody.insertRow();
        const date = new Date(entry.timestamp);
        const formattedDate = date.toLocaleDateString('en-IN', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
        
        row.innerHTML = `
            <td>${formattedDate}</td>
            <td class="hash-value" title="${entry.citizen_hash}">${entry.citizen_hash}</td>
            <td>${entry.scheme}</td>
            <td>₹${entry.amount.toLocaleString('en-IN')}</td>
            <td class="hash-value" title="${entry.prev_hash}">${entry.prev_hash}</td>
            <td class="hash-value" title="${entry.curr_hash}">${entry.curr_hash}</td>
        `;
    });
}

// Select scheme
function selectScheme(scheme) {
    selectedScheme = scheme;
    
    document.querySelectorAll('.scheme-option').forEach(btn => {
        btn.classList.remove('selected');
        if (btn.textContent.trim() === scheme) {
            btn.classList.add('selected');
        }
    });
}

// Process transaction
function processTransaction() {
    const citizenId = document.getElementById('citizenId').value.trim();

    if (!citizenId || citizenId.length !== 12) {
        showAlert('Please enter a valid 12-digit Citizen ID', 'error');
        return;
    }

    if (!selectedScheme) {
        showAlert('Please select a scheme', 'error');
        return;
    }

    showLoading();

    fetch('/api/process_transaction', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            citizen_id: citizenId,
            scheme: selectedScheme
        })
    })
    .then(response => response.json())
    .then(data => {
        hideLoading();

        if (data.success) {
            const result = data.data;
            if (result.status === 'APPROVED') {
                showAlert(`✅ Transaction Approved! Amount: ₹${result.amount}`, 'success');
                refreshDashboard();
                refreshLedger();
                
                document.getElementById('citizenId').value = '';
                selectedScheme = '';
                document.querySelectorAll('.scheme-option').forEach(btn => {
                    btn.classList.remove('selected');
                });
            } else {
                showAlert(`❌ Transaction Rejected: ${result.message}`, 'error');
            }
        } else {
            showAlert('Error: ' + data.error, 'error');
        }
    })
    .catch(error => {
        hideLoading();
        showAlert('Network error: ' + error, 'error');
    });
}

// Emergency pause
function emergencyPause() {
    if (confirm('⚠️ Are you sure you want to emergency pause the system? This will stop all transactions immediately.')) {
        showLoading();
        
        fetch('/api/emergency_pause', {
            method: 'POST'
        })
        .then(response => response.json())
        .then(data => {
            hideLoading();
            if (data.success) {
                showAlert('System paused successfully', 'warning');
                refreshDashboard();
            }
        })
        .catch(error => {
            hideLoading();
            showAlert('Error: ' + error, 'error');
        });
    }
}

// Resume system
function resumeSystem() {
    showLoading();
    
    fetch('/api/resume_system', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        hideLoading();
        if (data.success) {
            showAlert('System resumed successfully', 'success');
            refreshDashboard();
        }
    })
    .catch(error => {
        hideLoading();
        showAlert('Error: ' + error, 'error');
    });
}

// Open citizen modal
function openCitizenModal() {
    document.getElementById('citizenModal').style.display = 'flex';
    document.getElementById('modalCitizenId').value = '';
    document.getElementById('citizenStatusResult').innerHTML = '';
}

// Close modal
function closeModal() {
    document.getElementById('citizenModal').style.display = 'none';
}

// Check citizen status
function checkCitizenStatus() {
    const citizenId = document.getElementById('modalCitizenId').value.trim();
    
    if (!citizenId || citizenId.length !== 12) {
        alert('Please enter a valid 12-digit Citizen ID');
        return;
    }

    showLoading();

    fetch('/api/citizen_status', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ citizen_id: citizenId })
    })
    .then(response => response.json())
    .then(data => {
        hideLoading();
        
        const resultDiv = document.getElementById('citizenStatusResult');
        
        if (data.success) {
            const citizen = data.data;
            resultDiv.innerHTML = `
                <div class="info-item">
                    <span>Account Status:</span>
                    <span class="badge ${citizen.account_status === 'Active' ? 'badge-success' : 'badge-danger'}">
                        ${citizen.account_status}
                    </span>
                </div>
                <div class="info-item">
                    <span>Aadhaar Linked:</span>
                    <span class="badge ${citizen.aadhaar_linked ? 'badge-success' : 'badge-danger'}">
                        ${citizen.aadhaar_linked ? 'Yes' : 'No'}
                    </span>
                </div>
                <div class="info-item">
                    <span>Claim Count:</span>
                    <span>${citizen.claim_count}/3</span>
                </div>
                <div class="info-item">
                    <span>Last Claim:</span>
                    <span>${citizen.last_claim || 'Never'}</span>
                </div>
                <div class="info-item">
                    <span>Income Tier:</span>
                    <span>${citizen.income_tier}</span>
                </div>
                <div class="info-item">
                    <span>Region:</span>
                    <span>${citizen.region}</span>
                </div>
                <div class="info-item">
                    <span>Eligible Schemes:</span>
                    <span>${citizen.scheme_eligibility}</span>
                </div>
            `;
        } else {
            resultDiv.innerHTML = `
                <div class="alert alert-error">
                    ${data.error || 'Citizen not found'}
                </div>
            `;
        }
    })
    .catch(error => {
        hideLoading();
        showAlert('Error: ' + error, 'error');
    });
}

// Export ledger
function exportLedger() {
    window.location.href = '/api/export_ledger';
}

// Load analytics
function loadAnalytics() {
    refreshDashboard();
}

// Clean up on page unload
window.addEventListener('beforeunload', function() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
});