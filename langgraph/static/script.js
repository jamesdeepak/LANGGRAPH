const analyzeBtn = document.getElementById('analyzeBtn');
const loader = document.getElementById('loader');
const welcomeMessage = document.getElementById('welcomeMessage');
const questInterface = document.getElementById('questInterface');
const unlockedSkills = document.getElementById('unlockedSkills');
const lockedSkills = document.getElementById('lockedSkills');
const questNodes = document.getElementById('questNodes');
const readiness = document.getElementById('readiness');
const readinessBar = document.getElementById('readinessBar');
const gapCount = document.getElementById('gapCount');
const body = document.body;
const themeToggle = document.getElementById('themeToggle');
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const dropZoneText = document.getElementById('dropZoneText');
const exportBtn = document.getElementById('exportBtn');
const pdfBtn = document.getElementById('pdfBtn');
const playerSubtitle = document.getElementById('playerSubtitle');

let matchChartInstance = null;
let priorityChartInstance = null;
let lastAnalysisData = null;

// Theme Logic
themeToggle.addEventListener('click', () => {
    const currentTheme = body.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    body.setAttribute('data-theme', newTheme);
    themeToggle.innerText = newTheme === 'dark' ? '🌓' : '☀️';
});

// File Upload Logic
dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('active'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('active'));
dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('active');
    if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        handleFileSelect();
    }
});
fileInput.addEventListener('change', handleFileSelect);

function handleFileSelect() {
    const file = fileInput.files[0];
    if (file) {
        dropZoneText.innerText = `READY: ${file.name.toUpperCase()}`;
        dropZoneText.style.color = 'var(--success)';
    }
}

analyzeBtn.addEventListener('click', async () => {
    const targetRole = document.getElementById('targetRole').value;
    const resumeText = document.getElementById('resumeText').value;
    const resumeFile = fileInput.files[0];

    if (!targetRole || (!resumeText && !resumeFile)) {
        alert('MISSION FAILED: PROVIDE ALL CLASS DATA.');
        return;
    }

    analyzeBtn.disabled = true;
    loader.style.display = 'inline-block';
    analyzeBtn.querySelector('span').innerText = 'COMPUTING...';

    try {
        const formData = new FormData();
        formData.append('target_role', targetRole);
        if (resumeFile) formData.append('resume_file', resumeFile);
        if (resumeText) formData.append('resume_text', resumeText);

        const response = await fetch('/analyze', { method: 'POST', body: formData });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'SYSTEM ERROR');
        }

        const data = await response.json();
        lastAnalysisData = data;
        renderGameResults(data);
        exportBtn.classList.remove('hidden');
        pdfBtn.classList.remove('hidden');
        playerSubtitle.innerText = `LEVELING TO ${targetRole.toUpperCase()}`;
    } catch (error) {
        alert('CRITICAL FAILURE: ' + error.message);
    } finally {
        analyzeBtn.disabled = false;
        loader.style.display = 'none';
        analyzeBtn.querySelector('span').innerText = 'START QUEST';
    }
});

function renderGameResults(data) {
    welcomeMessage.classList.add('hidden');
    questInterface.classList.remove('hidden');

    // Stats Calculation
    const totalSkills = data.matched_skills.length +
        data.missing_skills.high_priority.length +
        data.missing_skills.medium_priority.length +
        data.missing_skills.low_priority.length;

    const readinessScore = totalSkills > 0 ? Math.round((data.matched_skills.length / totalSkills) * 100) : 0;

    // UI Updates
    setTimeout(() => {
        readiness.innerText = readinessScore + '%';
        readinessBar.style.width = readinessScore + '%';
        updateCharts(data);
    }, 100);

    gapCount.innerText = data.missing_skills.high_priority.length;

    // Skills Layout
    unlockedSkills.innerHTML = '';
    data.matched_skills.forEach((skill, i) => {
        unlockedSkills.appendChild(createTag(skill, 'unlocked', i));
    });

    lockedSkills.innerHTML = '';
    const allMissing = [
        ...data.missing_skills.high_priority,
        ...data.missing_skills.medium_priority,
        ...data.missing_skills.low_priority
    ];
    allMissing.forEach((skill, i) => {
        lockedSkills.appendChild(createTag(skill, 'locked', data.matched_skills.length + i));
    });

    // Quest Map Logic
    questNodes.innerHTML = '';
    const icons = ['⚔️', '🛡️', '⚡', '🔥', '🔮', '💎', '🚀'];
    data.roadmap.weekly_plan.forEach((week, i) => {
        const node = document.createElement('div');
        node.className = 'quest-node animate-in';
        node.style.animationDelay = `${(i + 5) * 0.1}s`;
        const icon = icons[i % icons.length];
        node.innerHTML = `
            <div class="node-icon">${icon}</div>
            <div style="font-family:'Press Start 2P'; font-size:0.5rem; color:var(--primary);">LEVEL ${week.week}</div>
            <div style="font-size:0.85rem; margin-top:0.75rem; font-weight:700;">${week.focus}</div>
            <div style="font-size:0.7rem; color:var(--text-muted); margin-top:0.5rem;">${week.skills.slice(0, 2).join(', ')}...</div>
        `;
        questNodes.appendChild(node);
    });
}

function createTag(text, status, index) {
    const div = document.createElement('div');
    div.className = `skill-tag ${status} animate-in`;
    div.style.animationDelay = `${index * 0.05}s`;
    div.innerText = text;
    return div;
}

function updateCharts(data) {
    const ctx1 = document.getElementById('matchChart').getContext('2d');
    const ctx2 = document.getElementById('priorityChart').getContext('2d');

    if (matchChartInstance) matchChartInstance.destroy();
    if (priorityChartInstance) priorityChartInstance.destroy();

    const isDark = body.getAttribute('data-theme') === 'dark';
    const textColor = isDark ? '#94a3b8' : '#64748b';
    const titleColor = isDark ? '#f8fafc' : '#1e293b';

    const matched = data.matched_skills.length;
    const missing = data.missing_skills.high_priority.length + data.missing_skills.medium_priority.length + data.missing_skills.low_priority.length;

    matchChartInstance = new Chart(ctx1, {
        type: 'doughnut',
        data: {
            labels: ['UNLOCKED', 'LOCKED'],
            datasets: [{
                data: [matched, missing],
                backgroundColor: ['#00ff95', 'rgba(255, 77, 77, 0.2)'],
                borderWidth: 0
            }]
        },
        options: {
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom', labels: { color: textColor, font: { family: 'Space Grotesk' } } },
                title: { display: true, text: 'POWER LEVEL OVERVIEW', color: titleColor, font: { family: 'Press Start 2P', size: 10 } }
            }
        }
    });

    priorityChartInstance = new Chart(ctx2, {
        type: 'bar',
        data: {
            labels: ['HIGH', 'MED', 'LOW'],
            datasets: [{
                label: 'QUESTS',
                data: [data.missing_skills.high_priority.length, data.missing_skills.medium_priority.length, data.missing_skills.low_priority.length],
                backgroundColor: ['#ff4d4d', '#ffb700', '#00f2ff'],
                borderRadius: 5
            }]
        },
        options: {
            maintainAspectRatio: false,
            scales: {
                y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: textColor } },
                x: { grid: { display: false }, ticks: { color: textColor } }
            },
            plugins: {
                legend: { display: false },
                title: { display: true, text: 'GAP DISTRIBUTION', color: titleColor, font: { family: 'Press Start 2P', size: 10 } }
            }
        }
    });
}

exportBtn.addEventListener('click', () => {
    if (!lastAnalysisData) return;
    const blob = new Blob([JSON.stringify(lastAnalysisData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `QUEST_DATA_${lastAnalysisData.target_role.toUpperCase()}.json`;
    a.click();
    URL.revokeObjectURL(url);
});

pdfBtn.addEventListener('click', () => {
    const element = document.getElementById('questInterface');
    const opt = {
        margin: 0.3,
        filename: `QUEST_REPORT_${lastAnalysisData.target_role.toUpperCase()}.pdf`,
        image: { type: 'jpeg', quality: 0.98 },
        html2canvas: { scale: 2, backgroundColor: '#050505', useCORS: true },
        jsPDF: { unit: 'in', format: 'letter', orientation: 'portrait' }
    };

    // Temporarily disable complex visuals for capture if needed
    html2pdf().set(opt).from(element).save();
});
