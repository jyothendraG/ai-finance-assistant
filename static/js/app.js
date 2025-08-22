// Global variables
let transactions = [];
let goals = [];
let debts = [];
let savings = [];
let budget = {};
let settings = { starting_balance: 0 };
let watchlist = [];
let spendingChart, budgetChart;

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    loadData();
    setupEventListeners();
    updateDashboard();
    loadNews();
    updateFavoriteStocks(); // Load favorite stocks on page load
    loadPopularIndianStocks(); // Load popular Indian stocks
});

// Setup event listeners
function setupEventListeners() {
    // Form submissions
    document.getElementById('budgetForm').addEventListener('submit', saveBudget);
    document.getElementById('investmentForm').addEventListener('submit', getInvestmentSuggestions);
    
    // File upload
    document.getElementById('receiptUpload').addEventListener('change', handleReceiptUpload);
    
    // Tab changes
    document.querySelectorAll('[data-bs-toggle="pill"]').forEach(tab => {
        tab.addEventListener('shown.bs.tab', function(e) {
            if (e.target.id === 'dashboard-tab') {
                updateDashboard();
            } else if (e.target.id === 'transactions-tab') {
                loadTransactions();
                renderDebts();
                renderSavings();
            } else if (e.target.id === 'budget-tab') {
                loadBudget();
            } else if (e.target.id === 'goals-tab') {
                loadGoals();
            }
        });
    });
}

// Load all data from API
async function loadData() {
    try {
        const [transactionsRes, goalsRes, debtsRes, savingsRes, budgetRes, settingsRes, watchlistRes] = await Promise.all([
            fetch('/api/transactions'),
            fetch('/api/goals'),
            fetch('/api/debts'),
            fetch('/api/savings'),
            fetch('/api/budget'),
            fetch('/api/settings'),
            fetch('/api/watchlist')
        ]);
        
        transactions = await transactionsRes.json();
        goals = await goalsRes.json();
        debts = await debtsRes.json();
        savings = await savingsRes.json();
        budget = await budgetRes.json();
        settings = await settingsRes.json();
        watchlist = await watchlistRes.json();
        
        updateDashboard();
        loadTransactions();
        loadGoals();
        loadBudget();
        renderDebts();
        renderSavings();
        displayFavoriteStocks();
    } catch (error) {
        console.error('Error loading data:', error);
    }
}

// Update dashboard with current data
function updateDashboard() {
    updateStats();
    updateSpendingChart();
    updateAIRecommendations();
    updateAIInsights();
}

// Update statistics
function updateStats() {
    const totalBalance = calculateTotalBalance();
    const monthlySpending = calculateMonthlySpending();
    const totalSavings = calculateTotalSavings();
    const totalDebt = calculateTotalDebt();
    
    document.getElementById('totalBalance').textContent = formatCurrency(totalBalance);
    document.getElementById('monthlySpending').textContent = formatCurrency(monthlySpending);
    document.getElementById('totalSavings').textContent = formatCurrency(totalSavings);
    document.getElementById('totalDebt').textContent = formatCurrency(totalDebt);
}

// Calculate total balance
function calculateTotalBalance() {
    const income = transactions.filter(t => t.type === 'income').reduce((sum, t) => sum + t.amount, 0);
    const expenses = transactions.filter(t => t.type === 'expense').reduce((sum, t) => sum + t.amount, 0);
    return (settings?.starting_balance || 0) + income - expenses;
}

// Calculate monthly spending
function calculateMonthlySpending() {
    const currentMonth = new Date().getMonth();
    const currentYear = new Date().getFullYear();
    
    return transactions
        .filter(t => t.type === 'expense' && new Date(t.date).getMonth() === currentMonth && new Date(t.date).getFullYear() === currentYear)
        .reduce((sum, t) => sum + t.amount, 0);
}

// Calculate total savings
function calculateTotalSavings() {
    return savings.reduce((sum, s) => sum + s.amount, 0);
}

// Calculate total debt
function calculateTotalDebt() {
    return debts.reduce((sum, d) => sum + d.amount, 0);
}

// Update spending chart
function updateSpendingChart() {
    const ctx = document.getElementById('spendingChart');
    if (!ctx) return;
    
    if (spendingChart) {
        spendingChart.destroy();
    }
    
    const categoryData = {};
    transactions
        .filter(t => t.type === 'expense')
        .forEach(t => {
            categoryData[t.category] = (categoryData[t.category] || 0) + t.amount;
        });
    
    spendingChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: Object.keys(categoryData),
            datasets: [{
                data: Object.values(categoryData),
                backgroundColor: [
                    '#6366f1', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444', '#3b82f6', '#ec4899'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            }
        }
    });
}

// Update AI recommendations
async function updateAIRecommendations() {
    try {
        const response = await fetch('/api/analysis');
        const data = await response.json();
        
        const recommendationsDiv = document.getElementById('aiRecommendations');
        if (data.spending_analysis && data.spending_analysis.recommendations && data.spending_analysis.recommendations.length > 0) {
            recommendationsDiv.innerHTML = data.spending_analysis.recommendations
                .map(rec => `<div class="alert alert-info"><i class="fas fa-lightbulb me-2"></i>${rec}</div>`)
                .join('');
        } else {
            recommendationsDiv.innerHTML = '<p class="text-muted">Add some transactions to get personalized recommendations!</p>';
        }
    } catch (error) {
        console.error('Error loading recommendations:', error);
    }
}

// Update AI insights
function updateAIInsights() {
    const insightsDiv = document.getElementById('aiInsights');
    const totalTransactions = transactions.length;
    const totalSpending = transactions.filter(t => t.type === 'expense').reduce((sum, t) => sum + t.amount, 0);
    
    if (totalTransactions === 0) {
        insightsDiv.innerHTML = '<p class="text-muted">Add more data to get personalized insights!</p>';
        return;
    }
    
    const avgTransaction = totalSpending / totalTransactions;
    const topCategory = getTopSpendingCategory();
    
    insightsDiv.innerHTML = `
        <div class="alert alert-success">
            <h6><i class="fas fa-chart-bar me-2"></i>Spending Insights</h6>
            <p class="mb-1">Total Transactions: ${totalTransactions}</p>
            <p class="mb-1">Average Transaction: ${formatCurrency(avgTransaction)}</p>
            <p class="mb-0">Top Category: ${topCategory}</p>
        </div>
    `;
}

// Get top spending category
function getTopSpendingCategory() {
    const categoryData = {};
    transactions
        .filter(t => t.type === 'expense')
        .forEach(t => {
            categoryData[t.category] = (categoryData[t.category] || 0) + t.amount;
        });
    
    const sorted = Object.entries(categoryData).sort((a, b) => b[1] - a[1]);
    return sorted.length > 0 ? sorted[0][0] : 'None';
}

// Load transactions
function loadTransactions() {
    const transactionsList = document.getElementById('transactionsList');
    
    if (transactions.length === 0) {
        transactionsList.innerHTML = '<p class="text-muted">No transactions yet. Add your first transaction!</p>';
        return;
    }
    
    const recentTransactions = transactions
        .sort((a, b) => new Date(b.date) - new Date(a.date))
        .slice(0, 10);
    
    transactionsList.innerHTML = recentTransactions.map(t => `
        <div class="transaction-item">
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <h6 class="mb-1">${t.description || t.category}</h6>
                    <small class="text-muted">${t.date} • ${t.category}</small>
                </div>
                <div class="text-end">
                    <div class="d-flex align-items-center gap-2">
                        <h6 class="mb-0 ${t.type === 'expense' ? 'text-danger' : 'text-success'}">
                            ${t.type === 'expense' ? '-' : '+'}${formatCurrency(t.amount)}
                        </h6>
                        <button class="btn btn-sm btn-outline-secondary" title="Edit" onclick="openEditTransaction(${t.id})"><i class="fas fa-pen"></i></button>
                        <button class="btn btn-sm btn-outline-danger" title="Delete" onclick="deleteTransaction(${t.id})"><i class="fas fa-trash"></i></button>
                    </div>
                </div>
            </div>
        </div>
    `).join('');
}

// Add transaction
async function addTransaction() {
    const form = document.getElementById('transactionForm');
    const formData = new FormData(form);
    
    const transaction = {
        date: formData.get('date'),
        amount: parseFloat(formData.get('amount')),
        category: formData.get('category'),
        description: formData.get('description'),
        type: formData.get('type')
    };
    
    try {
        const response = await fetch('/api/transactions', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(transaction)
        });
        
        if (response.ok) {
            const result = await response.json();
            transactions.push(result.transaction);
            updateDashboard();
            loadTransactions();
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('addTransactionModal'));
            modal.hide();
            form.reset();
            
            showNotification('Transaction added successfully!', 'success');
        }
    } catch (error) {
        console.error('Error adding transaction:', error);
        showNotification('Error adding transaction', 'error');
    }
}

// Open edit transaction
function openEditTransaction(id) {
    const tx = transactions.find(t => t.id === id);
    if (!tx) return;
    const form = document.getElementById('editTransactionForm');
    form.elements['id'].value = tx.id;
    form.elements['date'].value = tx.date;
    form.elements['amount'].value = tx.amount;
    form.elements['category'].value = tx.category;
    form.elements['description'].value = tx.description || '';
    form.elements['type'].value = tx.type;
    new bootstrap.Modal(document.getElementById('editTransactionModal')).show();
}

// Update transaction
async function updateTransaction() {
    const form = document.getElementById('editTransactionForm');
    const id = parseInt(form.elements['id'].value, 10);
    const payload = {
        date: form.elements['date'].value,
        amount: parseFloat(form.elements['amount'].value),
        category: form.elements['category'].value,
        description: form.elements['description'].value,
        type: form.elements['type'].value
    };
    try {
        const res = await fetch(`/api/transactions/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const result = await res.json();
            const idx = transactions.findIndex(t => t.id === id);
            if (idx !== -1) transactions[idx] = result.transaction;
            updateDashboard();
            loadTransactions();
            bootstrap.Modal.getInstance(document.getElementById('editTransactionModal')).hide();
            showNotification('Transaction updated!', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error updating transaction', 'error');
    }
}

// Delete transaction
async function deleteTransaction(id) {
    if (!confirm('Delete this transaction?')) return;
    try {
        const res = await fetch(`/api/transactions/${id}`, { method: 'DELETE' });
        if (res.ok) {
            transactions = transactions.filter(t => t.id !== id);
            updateDashboard();
            loadTransactions();
            showNotification('Transaction deleted', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error deleting transaction', 'error');
    }
}

// Handle receipt upload
async function handleReceiptUpload(event) {
    const file = event.target.files[0];
    if (!file) return;
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        const response = await fetch('/api/upload-receipt', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            const result = await response.json();
            if (result.success) {
                if (result.transaction) {
                    transactions.push(result.transaction);
                    updateDashboard();
                    loadTransactions();
                    showNotification('Transaction created from receipt!', 'success');
                } else {
                    // Fill the add transaction modal with extracted data if available
                    const data = result.extracted_data || {};
                    const form = document.getElementById('transactionForm');
                    if (data.date) form.elements['date'].value = formatDateInput(data.date);
                    if (data.amount) form.elements['amount'].value = data.amount;
                    form.elements['category'].value = data.category || 'Other';
                    form.elements['description'].value = data.merchant || '';
                    new bootstrap.Modal(document.getElementById('addTransactionModal')).show();
                    showNotification('Receipt processed. Please review and save.', 'info');
                }
            }
        }
    } catch (error) {
        console.error('Error uploading receipt:', error);
        showNotification('Error processing receipt', 'error');
    }
}

// Save budget
async function saveBudget(event) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const budgetData = {};
    
    for (let [key, value] of formData.entries()) {
        if (value) {
            budgetData[key] = parseFloat(value);
        }
    }
    
    try {
        const response = await fetch('/api/budget', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(budgetData)
        });
        
        if (response.ok) {
            budget = budgetData;
            updateBudgetChart();
            showNotification('Budget saved successfully!', 'success');
        }
    } catch (error) {
        console.error('Error saving budget:', error);
        showNotification('Error saving budget', 'error');
    }
}

// Load budget
function loadBudget() {
    updateBudgetChart();
    
    // Pre-fill form with existing budget
    Object.keys(budget).forEach(key => {
        const input = document.querySelector(`input[name="${key}"]`);
        if (input) {
            input.value = budget[key] || '';
        }
    });
}

// Update budget chart
function updateBudgetChart() {
    const ctx = document.getElementById('budgetChart');
    if (!ctx) return;
    
    if (budgetChart) {
        budgetChart.destroy();
    }
    
    const categories = Object.keys(budget);
    const amounts = Object.values(budget);
    
    if (categories.length === 0) {
        ctx.parentElement.innerHTML = '<p class="text-muted">Set your budget to see the chart</p>';
        return;
    }
    
    budgetChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: categories,
            datasets: [{
                label: 'Budget',
                data: amounts,
                backgroundColor: '#6366f1'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true
                }
            }
        }
    });
}

// Get investment suggestions
async function getInvestmentSuggestions(event) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const riskProfile = formData.get('riskProfile');
    const amount = parseFloat(formData.get('amount'));
    
    try {
        const response = await fetch(`/api/investments/suggest?risk=${riskProfile}&amount=${amount}`);
        const data = await response.json();
        
        const suggestionsDiv = document.getElementById('investmentSuggestions');
        suggestionsDiv.innerHTML = `
            <div class="alert alert-info">
                <h6>Indian Stock Market Suggestions for ${riskProfile} risk profile</h6>
                <p>Total Expected Return: ${data.total_expected_return}</p>
                <small class="text-muted">Data source: ${data.data_source || 'NSE Market data'}</small>
            </div>
            ${data.suggestions.map(s => `
                <div class="card mb-2">
                    <div class="card-body">
                        <div class="d-flex justify-content-between align-items-start">
                            <div>
                                <h6 class="mb-1">${s.symbol.replace('.NS', '')} - ${s.company_name || s.name}</h6>
                                <p class="mb-1 text-muted small">${s.type} • ${s.sector || 'Unknown Sector'}</p>
                                <p class="mb-1">Allocation: ${(s.allocation * 100).toFixed(0)}% • Expected Return: ${s.expected_return}</p>
                                ${s.current_price ? `<p class="mb-0 small">Current Price: ${formatCurrencyINR(s.current_price)} • Market Cap: ${s.market_cap || 'N/A'}</p>` : ''}
                            </div>
                            <div class="text-end">
                                <span class="badge bg-${s.risk === 'High' ? 'danger' : s.risk === 'Moderate' ? 'warning' : 'success'}">${s.risk}</span>
                            </div>
                        </div>
                    </div>
                </div>
            `).join('')}
        `;

        // Update recommended stocks section
        const recommendedDiv = document.getElementById('recommendedStocks');
        const symbols = data.stock_suggestions || [];
        if (symbols.length > 0) {
            recommendedDiv.innerHTML = `
                <div class="d-flex flex-column gap-2">
                    ${symbols.map(sym => `
                        <div class="card">
                            <div class="card-body">
                                <div class="d-flex justify-content-between align-items-center">
                                    <div>
                                        <h6 class="mb-1">${sym.replace('.NS', '')}</h6>
                                        <div class="small text-muted">Loading...</div>
                                    </div>
                                    <div class="d-flex align-items-center gap-2">
                                        <button class="btn btn-sm btn-outline-secondary" data-sym="${sym.replace('.NS', '')}" onclick="toggleFavorite('${sym.replace('.NS', '')}')">
                                            <i class="fas fa-star${watchlist.some(w=>w.symbol===sym.replace('.NS', ''))?' text-warning':''}"></i>
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            `;
            
            // Fetch live info for each recommended symbol
            symbols.forEach(async (sym) => {
                try {
                    const res = await fetch(`/api/stocks/${sym}/enhanced`);
                    const info = await res.json();
                    const card = recommendedDiv.querySelector(`[data-sym="${sym.replace('.NS', '')}"]`).closest('.card');
                    const small = card.querySelector('.small');
                    if (info && !info.error) {
                        const changeClass = Number(info.change_percent || 0) >= 0 ? 'text-success' : 'text-danger';
                        small.innerHTML = `
                            <div class="fw-bold">${info.company_name}</div>
                            <div>${formatCurrencyINR(info.current_price)} <span class="${changeClass}">${Number(info.change_percent || 0).toFixed(2)}%</span></div>
                            <div class="text-muted">${info.sector} • ${info.market_cap_formatted}</div>
                        `;
                    } else {
                        small.textContent = 'Data unavailable';
                    }
                } catch { /* ignore */ }
            });
        } else {
            recommendedDiv.innerHTML = '<p class="text-muted">No Indian stock suggestions available</p>';
        }
        
        // Update favorite stocks display
        updateFavoriteStocks();
        
    } catch (error) {
        console.error('Error getting investment suggestions:', error);
    }
}

// Toggle favorite stock
async function toggleFavorite(symbol) {
    const isFav = watchlist.some(w => w.symbol === symbol);
    try {
        if (isFav) {
            const res = await fetch(`/api/watchlist/${symbol}`, { method: 'DELETE' });
            if (res.ok) watchlist = watchlist.filter(w => w.symbol !== symbol);
        } else {
            const res = await fetch('/api/watchlist', { 
                method: 'POST', 
                headers: { 'Content-Type': 'application/json' }, 
                body: JSON.stringify({ symbol }) 
            });
            if (res.ok) {
                const data = await res.json();
                if (data.watch) watchlist.push(data.watch);
            }
        }
        
        // Update all star icons for this symbol
        document.querySelectorAll(`[data-sym="${symbol}"] i`).forEach(icon => {
            if (watchlist.some(w => w.symbol === symbol)) {
                icon.classList.add('text-warning');
            } else {
                icon.classList.remove('text-warning');
            }
        });
        
        // Update favorite stocks display
        updateFavoriteStocks();
        
    } catch (error) {
        console.error('Error toggling favorite:', error);
    }
}

// Update favorite stocks display
async function updateFavoriteStocks() {
    const favoriteDiv = document.getElementById('favoriteStocks');
    
    if (watchlist.length === 0) {
        favoriteDiv.innerHTML = '<p class="text-muted">No favorite stocks yet. Add stocks to your watchlist!</p>';
        return;
    }
    
    favoriteDiv.innerHTML = `
        <div class="d-flex flex-column gap-2">
            ${watchlist.map(watch => `
                <div class="card">
                    <div class="card-body">
                        <div class="d-flex justify-content-between align-items-center">
                            <div>
                                <h6 class="mb-1">${watch.symbol}</h6>
                                <div class="small text-muted" id="fav-${watch.symbol}">Loading...</div>
                            </div>
                            <div class="d-flex align-items-center gap-2">
                                <button class="btn btn-sm btn-outline-danger" onclick="removeFavorite('${watch.symbol}')">
                                    <i class="fas fa-trash"></i>
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            `).join('')}
        </div>
    `;
    
    // Fetch live data for each favorite stock
    watchlist.forEach(async (watch) => {
        try {
            const res = await fetch(`/api/stocks/${watch.symbol}/enhanced`);
            const info = await res.json();
            const priceDiv = document.getElementById(`fav-${watch.symbol}`);
            if (priceDiv && info && !info.error) {
                const changeClass = Number(info.change_percent || 0) >= 0 ? 'text-success' : 'text-danger';
                priceDiv.innerHTML = `
                    <div class="fw-bold">${info.company_name}</div>
                    <div>${formatCurrencyINR(info.current_price)} <span class="${changeClass}">${Number(info.change_percent || 0).toFixed(2)}%</span></div>
                    <div class="text-muted">${info.sector} • ${info.market_cap_formatted}</div>
                `;
            } else if (priceDiv) {
                priceDiv.textContent = 'Data unavailable';
            }
        } catch { /* ignore */ }
    });
}

// Remove favorite stock
async function removeFavorite(symbol) {
    try {
        const res = await fetch(`/api/watchlist/${symbol}`, { method: 'DELETE' });
        if (res.ok) {
            watchlist = watchlist.filter(w => w.symbol !== symbol);
            updateFavoriteStocks();
            
            // Update star icons
            document.querySelectorAll(`[data-sym="${symbol}"] i`).forEach(icon => {
                icon.classList.remove('text-warning');
            });
        }
    } catch (error) {
        console.error('Error removing favorite:', error);
    }
}

// Load goals
function loadGoals() {
    const goalsList = document.getElementById('goalsList');
    const goalProgress = document.getElementById('goalProgress');
    
    if (goals.length === 0) {
        goalsList.innerHTML = '<p class="text-muted">No goals set yet. Create your first financial goal!</p>';
        goalProgress.innerHTML = '<p class="text-muted">No goals to track</p>';
        return;
    }
    
    goalsList.innerHTML = goals.map(goal => {
        const progress = (goal.current_amount / goal.target_amount) * 100;
        return `
            <div class="goal-card">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <h6 class="mb-1">${goal.name}</h6>
                        <p class="mb-1">${formatCurrency(goal.current_amount)} / ${formatCurrency(goal.target_amount)}</p>
                        <div class="progress mb-2" style="height: 8px;">
                            <div class="progress-bar" style="width: ${Math.min(progress, 100)}%"></div>
                        </div>
                        <small>Deadline: ${goal.deadline}</small>
                    </div>
                    <div class="text-end">
                        <div class="d-flex align-items-center gap-2 mb-2">
                            <button class="btn btn-sm btn-outline-secondary" onclick="openEditGoal(${goal.id})"><i class="fas fa-pen"></i></button>
                            <button class="btn btn-sm btn-outline-danger" onclick="deleteGoal(${goal.id})"><i class="fas fa-trash"></i></button>
                        </div>
                        <h4 class="mb-0">${progress.toFixed(1)}%</h4>
                    </div>
                </div>
            </div>
        `;
    }).join('');
    
    // Update goal progress summary
    const totalProgress = goals.reduce((sum, goal) => sum + (goal.current_amount / goal.target_amount), 0) / goals.length * 100;
    goalProgress.innerHTML = `
        <div class="text-center">
            <h4>${totalProgress.toFixed(1)}%</h4>
            <p class="text-muted">Overall Goal Progress</p>
        </div>
    `;
}

// Add goal
async function addGoal() {
    const form = document.getElementById('goalForm');
    const formData = new FormData(form);
    
    const goal = {
        name: formData.get('name'),
        target_amount: parseFloat(formData.get('target_amount')),
        current_amount: parseFloat(formData.get('current_amount')),
        deadline: formData.get('deadline'),
        category: formData.get('category')
    };
    
    try {
        const response = await fetch('/api/goals', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(goal)
        });
        
        if (response.ok) {
            const result = await response.json();
            goals.push(result.goal);
            loadGoals();
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('addGoalModal'));
            modal.hide();
            form.reset();
            
            showNotification('Goal added successfully!', 'success');
        }
    } catch (error) {
        console.error('Error adding goal:', error);
        showNotification('Error adding goal', 'error');
    }
}

function openEditGoal(id) {
    const g = goals.find(x => x.id === id);
    if (!g) return;
    const form = document.getElementById('editGoalForm');
    form.elements['id'].value = g.id;
    form.elements['name'].value = g.name;
    form.elements['target_amount'].value = g.target_amount;
    form.elements['current_amount'].value = g.current_amount;
    form.elements['deadline'].value = g.deadline;
    form.elements['category'].value = g.category;
    new bootstrap.Modal(document.getElementById('editGoalModal')).show();
}

async function updateGoal() {
    const form = document.getElementById('editGoalForm');
    const id = parseInt(form.elements['id'].value, 10);
    const payload = {
        name: form.elements['name'].value,
        target_amount: parseFloat(form.elements['target_amount'].value),
        current_amount: parseFloat(form.elements['current_amount'].value),
        deadline: form.elements['deadline'].value,
        category: form.elements['category'].value
    };
    try {
        const res = await fetch(`/api/goals/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const result = await res.json();
            const idx = goals.findIndex(g => g.id === id);
            if (idx !== -1) goals[idx] = result.goal;
            loadGoals();
            bootstrap.Modal.getInstance(document.getElementById('editGoalModal')).hide();
            showNotification('Goal updated!', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error updating goal', 'error');
    }
}

async function deleteGoal(id) {
    if (!confirm('Delete this goal?')) return;
    try {
        const res = await fetch(`/api/goals/${id}`, { method: 'DELETE' });
        if (res.ok) {
            goals = goals.filter(g => g.id !== id);
            loadGoals();
            showNotification('Goal deleted', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error deleting goal', 'error');
    }
}

// Add debt
async function addDebt() {
    const form = document.getElementById('debtForm');
    const formData = new FormData(form);
    
    const debt = {
        name: formData.get('name'),
        amount: parseFloat(formData.get('amount')),
        interest_rate: parseFloat(formData.get('interest_rate')),
        minimum_payment: parseFloat(formData.get('minimum_payment')),
        due_date: formData.get('due_date')
    };
    
    try {
        const response = await fetch('/api/debts', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(debt)
        });
        
        if (response.ok) {
            const result = await response.json();
            debts.push(result.debt);
            updateDashboard();
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('addDebtModal'));
            modal.hide();
            form.reset();
            
            showNotification('Debt added successfully!', 'success');
        }
    } catch (error) {
        console.error('Error adding debt:', error);
        showNotification('Error adding debt', 'error');
    }
}

function renderDebts() {
    const container = document.getElementById('debtsList');
    if (!container) return;
    if (debts.length === 0) {
        container.innerHTML = '<p class="text-muted">No debts added.</p>';
        return;
    }
    container.innerHTML = debts.map(d => `
        <div class="debt-card">
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <h6 class="mb-1">${d.name}</h6>
                    <p class="mb-1">Amount: ${formatCurrency(d.amount)}</p>
                    <small>APR: ${d.interest_rate}% • Min: ${formatCurrency(d.minimum_payment)} • Due: ${d.due_date || '-'}</small>
                </div>
                <div>
                    <button class="btn btn-sm btn-outline-secondary" onclick="openEditDebt(${d.id})"><i class="fas fa-pen"></i></button>
                    <button class="btn btn-sm btn-outline-danger" onclick="deleteDebt(${d.id})"><i class="fas fa-trash"></i></button>
                </div>
            </div>
        </div>
    `).join('');
}

function openEditDebt(id) {
    const d = debts.find(x => x.id === id);
    if (!d) return;
    const form = document.getElementById('editDebtForm');
    form.elements['id'].value = d.id;
    form.elements['name'].value = d.name;
    form.elements['amount'].value = d.amount;
    form.elements['interest_rate'].value = d.interest_rate;
    form.elements['minimum_payment'].value = d.minimum_payment;
    form.elements['due_date'].value = d.due_date || '';
    new bootstrap.Modal(document.getElementById('editDebtModal')).show();
}

async function updateDebt() {
    const form = document.getElementById('editDebtForm');
    const id = parseInt(form.elements['id'].value, 10);
    const payload = {
        name: form.elements['name'].value,
        amount: parseFloat(form.elements['amount'].value),
        interest_rate: parseFloat(form.elements['interest_rate'].value),
        minimum_payment: parseFloat(form.elements['minimum_payment'].value),
        due_date: form.elements['due_date'].value
    };
    try {
        const res = await fetch(`/api/debts/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const result = await res.json();
            const idx = debts.findIndex(d => d.id === id);
            if (idx !== -1) debts[idx] = result.debt;
            renderDebts();
            updateDashboard();
            bootstrap.Modal.getInstance(document.getElementById('editDebtModal')).hide();
            showNotification('Debt updated!', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error updating debt', 'error');
    }
}

async function deleteDebt(id) {
    if (!confirm('Delete this debt?')) return;
    try {
        const res = await fetch(`/api/debts/${id}`, { method: 'DELETE' });
        if (res.ok) {
            debts = debts.filter(d => d.id !== id);
            renderDebts();
            updateDashboard();
            showNotification('Debt deleted', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error deleting debt', 'error');
    }
}

// Add savings
async function addSavings() {
    const form = document.getElementById('savingsForm');
    const formData = new FormData(form);
    
    const saving = {
        name: formData.get('name'),
        amount: parseFloat(formData.get('amount')),
        interest_rate: parseFloat(formData.get('interest_rate')),
        type: formData.get('type')
    };
    
    try {
        const response = await fetch('/api/savings', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(saving)
        });
        
        if (response.ok) {
            const result = await response.json();
            savings.push(result.saving);
            updateDashboard();
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('addSavingsModal'));
            modal.hide();
            form.reset();
            
            showNotification('Savings added successfully!', 'success');
        }
    } catch (error) {
        console.error('Error adding savings:', error);
        showNotification('Error adding savings', 'error');
    }
}

function renderSavings() {
    const container = document.getElementById('savingsList');
    if (!container) return;
    if (savings.length === 0) {
        container.innerHTML = '<p class="text-muted">No savings added.</p>';
        return;
    }
    container.innerHTML = savings.map(s => `
        <div class="savings-card">
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <h6 class="mb-1">${s.name}</h6>
                    <p class="mb-1">Amount: ${formatCurrency(s.amount)}</p>
                    <small>Type: ${s.type} • APY: ${s.interest_rate}%</small>
                </div>
                <div>
                    <button class="btn btn-sm btn-outline-secondary" onclick="openEditSavings(${s.id})"><i class="fas fa-pen"></i></button>
                    <button class="btn btn-sm btn-outline-danger" onclick="deleteSavings(${s.id})"><i class="fas fa-trash"></i></button>
                </div>
            </div>
        </div>
    `).join('');
}

function openEditSavings(id) {
    const s = savings.find(x => x.id === id);
    if (!s) return;
    const form = document.getElementById('editSavingsForm');
    form.elements['id'].value = s.id;
    form.elements['name'].value = s.name;
    form.elements['amount'].value = s.amount;
    form.elements['interest_rate'].value = s.interest_rate;
    form.elements['type'].value = s.type;
    new bootstrap.Modal(document.getElementById('editSavingsModal')).show();
}

async function updateSavings() {
    const form = document.getElementById('editSavingsForm');
    const id = parseInt(form.elements['id'].value, 10);
    const payload = {
        name: form.elements['name'].value,
        amount: parseFloat(form.elements['amount'].value),
        interest_rate: parseFloat(form.elements['interest_rate'].value),
        type: form.elements['type'].value
    };
    try {
        const res = await fetch(`/api/savings/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const result = await res.json();
            const idx = savings.findIndex(s => s.id === id);
            if (idx !== -1) savings[idx] = result.saving;
            renderSavings();
            updateDashboard();
            bootstrap.Modal.getInstance(document.getElementById('editSavingsModal')).hide();
            showNotification('Savings updated!', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error updating savings', 'error');
    }
}

async function deleteSavings(id) {
    if (!confirm('Delete this savings account?')) return;
    try {
        const res = await fetch(`/api/savings/${id}`, { method: 'DELETE' });
        if (res.ok) {
            savings = savings.filter(s => s.id !== id);
            renderSavings();
            updateDashboard();
            showNotification('Savings deleted', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error deleting savings', 'error');
    }
}

// Save starting balance
async function saveStartingBalance() {
    const form = document.getElementById('startingBalanceForm');
    const starting_balance = parseFloat(form.elements['starting_balance'].value || '0');
    try {
        const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ starting_balance })
        });
        if (res.ok) {
            settings = await res.json();
            if (settings.settings) settings = settings.settings; // normalize when POST returns wrapper
            updateDashboard();
            bootstrap.Modal.getInstance(document.getElementById('editStartingBalanceModal')).hide();
            showNotification('Starting balance updated!', 'success');
        }
    } catch (e) {
        console.error(e);
        showNotification('Error saving starting balance', 'error');
    }
}

// Helper to normalize date string into input[type=date] value
function formatDateInput(d) {
    // Accept formats like MM/DD/YYYY or YYYY-MM-DD
    if (/^\d{4}-\d{2}-\d{2}$/.test(d)) return d;
    const m = d.match(/(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2,4})/);
    if (!m) return new Date().toISOString().split('T')[0];
    let [_, mm, dd, yyyy] = m;
    if (yyyy.length === 2) yyyy = '20' + yyyy;
    if (mm.length === 1) mm = '0' + mm;
    if (dd.length === 1) dd = '0' + dd;
    return `${yyyy}-${mm}-${dd}`;
}

// Load news
async function loadNews() {
    try {
        const response = await fetch('/api/news');
        const news = await response.json();
        
        const newsList = document.getElementById('newsList');
        newsList.innerHTML = news.map(item => `
            <a href="/news" class="text-decoration-none text-reset">
                <div class="news-item">
                    <h6 class="mb-1">${item.title}</h6>
                    <p class="mb-0 text-muted small">${item.summary}</p>
                </div>
            </a>
        `).join('');
    } catch (error) {
        console.error('Error loading news:', error);
        document.getElementById('newsList').innerHTML = '<p class="text-muted">Unable to load news</p>';
    }
}

// Load popular Indian stocks
async function loadPopularIndianStocks() {
    try {
        const response = await fetch('/api/stocks/popular/indian');
        const stocks = await response.json();
        
        const container = document.getElementById('popularIndianStocks');
        if (container) {
            container.innerHTML = stocks.map(stock => `
                <button class="btn btn-sm btn-outline-primary" onclick="searchIndianStock('${stock.symbol}')">
                    ${stock.symbol}
                </button>
            `).join('');
        }
    } catch (error) {
        console.error('Error loading popular Indian stocks:', error);
    }
}

// Search Indian stock
function searchIndianStock(symbol) {
    document.getElementById('stockSymbol').value = symbol;
    lookupStock();
}

// Utility functions
function formatCurrency(amount) {
    // Backward compatibility if needed in UI pieces still using USD
    return formatCurrencyINR(amount);
}

function formatCurrencyINR(amount) {
    if (amount == null || isNaN(amount)) return '₹0.00';
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(amount);
}

function showNotification(message, type = 'info') {
    // Create a simple notification
    const notification = document.createElement('div');
    notification.className = `alert alert-${type === 'success' ? 'success' : type === 'error' ? 'danger' : 'info'} position-fixed`;
    notification.style.cssText = 'top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
    notification.innerHTML = message;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// Set default date to today for forms
document.addEventListener('DOMContentLoaded', function() {
    const today = new Date().toISOString().split('T')[0];
    document.querySelectorAll('input[type="date"]').forEach(input => {
        if (!input.value) {
            input.value = today;
        }
    });
    // Prefill starting balance if available
    fetch('/api/settings').then(r => r.json()).then(s => {
        const form = document.getElementById('startingBalanceForm');
        if (form && s && typeof s.starting_balance !== 'undefined') {
            form.elements['starting_balance'].value = s.starting_balance;
        }
    }).catch(() => {});
});

// After initial load, render debts/savings cards
document.addEventListener('DOMContentLoaded', () => {
    // Delay to ensure loadData fetch completes
    setTimeout(() => { renderDebts(); renderSavings(); }, 300);
});

// Enhanced Features JavaScript Functions

// Portfolio Management
let portfolio = [];

// Load portfolio data
async function loadPortfolio() {
    try {
        const response = await fetch('/api/portfolio');
        portfolio = await response.json();
        renderPortfolio();
        updatePortfolioSummary();
    } catch (error) {
        console.error('Error loading portfolio:', error);
    }
}

// Render portfolio list
function renderPortfolio() {
    const portfolioList = document.getElementById('portfolioList');
    
    if (portfolio.length === 0) {
        portfolioList.innerHTML = '<p class="text-muted">No stocks in portfolio yet. Add your first stock!</p>';
        return;
    }
    
    portfolioList.innerHTML = portfolio.map(item => `
        <div class="card mb-3">
            <div class="card-body">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <h6 class="mb-1">${item.symbol} - ${item.company_name || 'Loading...'}</h6>
                        <p class="mb-1 text-muted small">
                            ${item.shares} shares @ ${formatCurrencyINR(item.avg_price)}
                        </p>
                        ${item.current_price ? `
                            <p class="mb-1">
                                Current: ${formatCurrencyINR(item.current_price)} 
                                <span class="${item.pnl_percentage >= 0 ? 'text-success' : 'text-danger'}">
                                    (${item.pnl_percentage >= 0 ? '+' : ''}${item.pnl_percentage.toFixed(2)}%)
                                </span>
                            </p>
                            <p class="mb-0 small">
                                Market Value: ${formatCurrencyINR(item.market_value || 0)} | 
                                P&L: ${formatCurrencyINR(item.unrealized_pnl || 0)}
                            </p>
                        ` : '<p class="mb-0 text-muted small">Loading live data...</p>'}
                    </div>
                    <div class="text-end">
                        <div class="d-flex align-items-center gap-2 mb-2">
                            <button class="btn btn-sm btn-outline-secondary" onclick="openEditPortfolio(${item.id})">
                                <i class="fas fa-pen"></i>
                            </button>
                            <button class="btn btn-sm btn-outline-danger" onclick="deletePortfolioItem(${item.id})">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                        ${item.notes ? `<small class="text-muted">${item.notes}</small>` : ''}
                    </div>
                </div>
            </div>
        </div>
    `).join('');
}

// Update portfolio summary
async function updatePortfolioSummary() {
    try {
        const response = await fetch('/api/portfolio-summary');
        const data = await response.json();
        
        const summaryDiv = document.getElementById('portfolioSummary');
        if (data.message) {
            summaryDiv.innerHTML = `<p class="text-muted">${data.message}</p>`;
            return;
        }
        
        const summary = data.summary;
        summaryDiv.innerHTML = `
            <div class="text-center">
                <div class="row">
                    <div class="col-6">
                        <h6 class="text-muted">Total Invested</h6>
                        <h5 class="text-primary">${formatCurrencyINR(summary.total_invested)}</h5>
                    </div>
                    <div class="col-6">
                        <h6 class="text-muted">Market Value</h6>
                        <h5 class="text-success">${formatCurrencyINR(summary.total_market_value)}</h5>
                    </div>
                </div>
                <hr>
                <div class="row">
                    <div class="col-6">
                        <h6 class="text-muted">Total P&L</h6>
                        <h5 class="${summary.total_unrealized_pnl >= 0 ? 'text-success' : 'text-danger'}">
                            ${formatCurrencyINR(summary.total_unrealized_pnl)}
                        </h5>
                    </div>
                    <div class="col-6">
                        <h6 class="text-muted">Return %</h6>
                        <h5 class="${summary.overall_return_percentage >= 0 ? 'text-success' : 'text-danger'}">
                            ${summary.overall_return_percentage.toFixed(2)}%
                        </h5>
                    </div>
                </div>
            </div>
        `;
    } catch (error) {
        console.error('Error updating portfolio summary:', error);
    }
}

// Add portfolio item
async function addPortfolioItem() {
    const form = document.getElementById('portfolioForm');
    const formData = new FormData(form);
    
    const portfolioItem = {
        symbol: formData.get('symbol'),
        shares: parseFloat(formData.get('shares')),
        avg_price: parseFloat(formData.get('avg_price')),
        purchase_date: formData.get('purchase_date'),
        notes: formData.get('notes')
    };
    
    try {
        const response = await fetch('/api/portfolio', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(portfolioItem)
        });
        
        if (response.ok) {
            const result = await response.json();
            portfolio.push(result.portfolio);
            renderPortfolio();
            updatePortfolioSummary();
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('addPortfolioModal'));
            modal.hide();
            form.reset();
            
            showNotification('Stock added to portfolio!', 'success');
        }
    } catch (error) {
        console.error('Error adding portfolio item:', error);
        showNotification('Error adding stock to portfolio', 'error');
    }
}

// Open edit portfolio modal
function openEditPortfolio(id) {
    const item = portfolio.find(p => p.id === id);
    if (!item) return;
    
    const form = document.getElementById('editPortfolioForm');
    form.elements['id'].value = item.id;
    form.elements['symbol'].value = item.symbol;
    form.elements['shares'].value = item.shares;
    form.elements['avg_price'].value = item.avg_price;
    form.elements['purchase_date'].value = item.purchase_date || '';
    form.elements['notes'].value = item.notes || '';
    
    new bootstrap.Modal(document.getElementById('editPortfolioModal')).show();
}

// Update portfolio item
async function updatePortfolioItem() {
    const form = document.getElementById('editPortfolioForm');
    const id = parseInt(form.elements['id'].value, 10);
    
    const payload = {
        symbol: form.elements['symbol'].value,
        shares: parseFloat(form.elements['shares'].value),
        avg_price: parseFloat(form.elements['avg_price'].value),
        purchase_date: form.elements['purchase_date'].value,
        notes: form.elements['notes'].value
    };
    
    try {
        const response = await fetch(`/api/portfolio/${id}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });
        
        if (response.ok) {
            const result = await response.json();
            const idx = portfolio.findIndex(p => p.id === id);
            if (idx !== -1) portfolio[idx] = result.portfolio;
            
            renderPortfolio();
            updatePortfolioSummary();
            
            bootstrap.Modal.getInstance(document.getElementById('editPortfolioModal')).hide();
            showNotification('Portfolio item updated!', 'success');
        }
    } catch (error) {
        console.error('Error updating portfolio item:', error);
        showNotification('Error updating portfolio item', 'error');
    }
}

// Delete portfolio item
async function deletePortfolioItem(id) {
    if (!confirm('Delete this stock from portfolio?')) return;
    
    try {
        const response = await fetch(`/api/portfolio/${id}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            portfolio = portfolio.filter(p => p.id !== id);
            renderPortfolio();
            updatePortfolioSummary();
            showNotification('Stock removed from portfolio', 'success');
        }
    } catch (error) {
        console.error('Error deleting portfolio item:', error);
        showNotification('Error deleting portfolio item', 'error');
    }
}

// Tax Suggestions
async function loadTaxSuggestions() {
    try {
        const response = await fetch('/api/tax-suggestions');
        const suggestions = await response.json();
        
        const suggestionsDiv = document.getElementById('taxSuggestions');
        suggestionsDiv.innerHTML = suggestions.map(suggestion => `
            <div class="card mb-3 border-${suggestion.priority === 'high' ? 'danger' : suggestion.priority === 'medium' ? 'warning' : 'success'}">
                <div class="card-body">
                    <div class="d-flex justify-content-between align-items-start">
                        <div>
                            <h6 class="mb-1">${suggestion.category}</h6>
                            <p class="mb-2">${suggestion.suggestion}</p>
                            ${suggestion.benefit ? `<small class="text-muted">${suggestion.benefit}</small>` : ''}
                        </div>
                        <div class="text-end">
                            <span class="badge bg-${suggestion.priority === 'high' ? 'danger' : suggestion.priority === 'medium' ? 'warning' : 'success'}">
                                ${suggestion.priority.toUpperCase()}
                            </span>
                            ${suggestion.amount > 0 ? `<div class="mt-1"><strong>${formatCurrencyINR(suggestion.amount)}</strong></div>` : ''}
                        </div>
                    </div>
                </div>
            </div>
        `).join('');
    } catch (error) {
        console.error('Error loading tax suggestions:', error);
        document.getElementById('taxSuggestions').innerHTML = '<p class="text-muted">Unable to load tax suggestions</p>';
    }
}

// Budget Planning
async function loadBudgetPlan() {
    try {
        const response = await fetch('/api/budget-plan');
        const budgetPlan = await response.json();
        
        // Update budget allocation
        const allocationDiv = document.getElementById('budgetAllocation');
        allocationDiv.innerHTML = `
            <div class="row">
                <div class="col-6">
                    <div class="text-center mb-3">
                        <h6 class="text-muted">Monthly Income</h6>
                        <h4 class="text-primary">${formatCurrencyINR(budgetPlan.monthly_income)}</h4>
                    </div>
                </div>
                <div class="col-6">
                    <div class="text-center mb-3">
                        <h6 class="text-muted">Take Home</h6>
                        <h4 class="text-success">${formatCurrencyINR(budgetPlan.take_home_salary)}</h4>
                    </div>
                </div>
            </div>
            <hr>
            <div class="row">
                <div class="col-6">
                    <div class="d-flex justify-content-between mb-2">
                        <span>Essential Expenses</span>
                        <span class="fw-bold">${formatCurrencyINR(budgetPlan.budget_allocation.essential_expenses)}</span>
                    </div>
                    <div class="d-flex justify-content-between mb-2">
                        <span>Debt Repayment</span>
                        <span class="fw-bold text-warning">${formatCurrencyINR(budgetPlan.budget_allocation.debt_repayment)}</span>
                    </div>
                </div>
                <div class="col-6">
                    <div class="d-flex justify-content-between mb-2">
                        <span>Savings & Investment</span>
                        <span class="fw-bold text-success">${formatCurrencyINR(budgetPlan.budget_allocation.savings_investments)}</span>
                    </div>
                    <div class="d-flex justify-content-between mb-2">
                        <span>Discretionary</span>
                        <span class="fw-bold text-info">${formatCurrencyINR(budgetPlan.budget_allocation.discretionary_spending)}</span>
                    </div>
                </div>
            </div>
        `;
        
        // Update debt strategy
        const debtDiv = document.getElementById('debtStrategy');
        if (budgetPlan.debt_strategy.message) {
            debtDiv.innerHTML = `<p class="text-muted">${budgetPlan.debt_strategy.message}</p>`;
        } else {
            debtDiv.innerHTML = `
                <div class="mb-3">
                    <h6 class="text-warning">Debt-Free Timeline: ${budgetPlan.debt_free_timeline}</h6>
                </div>
                <div class="d-flex flex-column gap-2">
                    ${budgetPlan.debt_strategy.priority_order.map(debtName => `
                        <div class="d-flex justify-content-between align-items-center">
                            <span>${debtName}</span>
                            <span class="fw-bold">${formatCurrencyINR(budgetPlan.debt_strategy.monthly_payments[debtName])}</span>
                        </div>
                    `).join('')}
                </div>
            `;
        }
        
        // Update goal strategy
        const goalDiv = document.getElementById('goalStrategy');
        if (budgetPlan.goal_strategy.message) {
            goalDiv.innerHTML = `<p class="text-muted">${budgetPlan.goal_strategy.message}</p>`;
        } else {
            goalDiv.innerHTML = `
                <div class="mb-3">
                    <h6 class="text-success">Monthly Savings Target: ${formatCurrencyINR(budgetPlan.monthly_savings_target)}</h6>
                </div>
                <div class="d-flex flex-column gap-2">
                    ${Object.entries(budgetPlan.goal_strategy.goal_allocations).map(([goalName, allocation]) => `
                        <div class="card">
                            <div class="card-body">
                                <div class="d-flex justify-content-between align-items-center">
                                    <div>
                                        <h6 class="mb-1">${goalName}</h6>
                                        <small class="text-muted">
                                            ${allocation.months_remaining} months remaining
                                        </small>
                                    </div>
                                    <div class="text-end">
                                        <div class="fw-bold">${formatCurrencyINR(allocation.monthly_contribution)}/month</div>
                                        <small class="text-muted">
                                            ${formatCurrencyINR(allocation.current_amount)} / ${formatCurrencyINR(allocation.target_amount)}
                                        </small>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            `;
        }
    } catch (error) {
        console.error('Error loading budget plan:', error);
        document.getElementById('budgetAllocation').innerHTML = '<p class="text-muted">Unable to load budget plan</p>';
    }
}

// AI Chat
let chatHistory = [];

// Load chat history
async function loadChatHistory() {
    try {
        const response = await fetch('/api/chat-history');
        chatHistory = await response.json();
        renderChatHistory();
    } catch (error) {
        console.error('Error loading chat history:', error);
    }
}

// Render chat history
function renderChatHistory() {
    const chatMessages = document.getElementById('chatMessages');
    
    if (chatHistory.length === 0) {
        chatMessages.innerHTML = `
            <div class="text-center text-muted">
                <i class="fas fa-robot fa-2x mb-2"></i>
                <p>Ask me anything about personal finance, investments, or tax planning!</p>
            </div>
        `;
        return;
    }
    
    chatMessages.innerHTML = chatHistory.reverse().map(msg => `
        <div class="mb-3">
            <div class="d-flex justify-content-end mb-2">
                <div class="bg-primary text-white p-2 rounded" style="max-width: 70%;">
                    <small>${msg.message}</small>
                </div>
            </div>
            <div class="d-flex justify-content-start">
                <div class="bg-light p-2 rounded" style="max-width: 70%;">
                    <small>${msg.response}</small>
                </div>
            </div>
        </div>
    `).join('');
    
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Send chat message
async function sendChatMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    
    if (!message) return;
    
    // Add user message to chat
    addChatMessage(message, 'user');
    input.value = '';
    
    try {
        const response = await fetch('/api/ai-chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message })
        });
        
        if (response.ok) {
            const result = await response.json();
            addChatMessage(result.response, 'ai');
            
            // Reload chat history
            loadChatHistory();
        } else {
            addChatMessage('Sorry, I encountered an error. Please try again.', 'ai');
        }
    } catch (error) {
        console.error('Error sending chat message:', error);
        addChatMessage('Sorry, I encountered an error. Please try again.', 'ai');
    }
}

// Add chat message to UI
function addChatMessage(message, sender) {
    const chatMessages = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    messageDiv.className = 'mb-3';
    
    if (sender === 'user') {
        messageDiv.innerHTML = `
            <div class="d-flex justify-content-end mb-2">
                <div class="bg-primary text-white p-2 rounded" style="max-width: 70%;">
                    <small>${message}</small>
                </div>
            </div>
        `;
    } else {
        messageDiv.innerHTML = `
            <div class="d-flex justify-content-start">
                <div class="bg-light p-2 rounded" style="max-width: 70%;">
                    <small>${message}</small>
                </div>
            </div>
        `;
    }
    
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Ask suggested question
function askQuestion(question) {
    document.getElementById('chatInput').value = question;
    sendChatMessage();
}

// Save profile
async function saveProfile() {
    const form = document.getElementById('profileForm');
    const formData = new FormData(form);
    
    const profile = {
        nickname: formData.get('nickname'),
        salary: parseFloat(formData.get('salary')),
        starting_balance: parseFloat(formData.get('starting_balance'))
    };
    
    try {
        const response = await fetch('/api/settings', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(profile)
        });
        
        if (response.ok) {
            const result = await response.json();
            settings = result.settings;
            updateDashboard();
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('editStartingBalanceModal'));
            modal.hide();
            
            showNotification('Profile updated successfully!', 'success');
            
            // Reload page to update navbar
            setTimeout(() => location.reload(), 1000);
        }
    } catch (error) {
        console.error('Error updating profile:', error);
        showNotification('Error updating profile', 'error');
    }
}

// Enhanced tab event listeners
document.addEventListener('DOMContentLoaded', function() {
    // Add event listeners for new tabs
    document.querySelectorAll('[data-bs-toggle="pill"]').forEach(tab => {
        tab.addEventListener('shown.bs.tab', function(e) {
            if (e.target.id === 'portfolio-tab') {
                loadPortfolio();
            } else if (e.target.id === 'tax-suggestions-tab') {
                loadTaxSuggestions();
            } else if (e.target.id === 'budget-planning-tab') {
                loadBudgetPlan();
            } else if (e.target.id === 'ai-chat-tab') {
                loadChatHistory();
            }
        });
    });
    
    // Enter key for chat input
    document.getElementById('chatInput')?.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            sendChatMessage();
        }
    });
});
