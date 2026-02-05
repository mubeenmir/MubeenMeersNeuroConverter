document.addEventListener('DOMContentLoaded', () => {
    // 1. Check Connection Logic
    const statusSpan = document.getElementById('status');
    const checkBtn = document.getElementById('checkBtn');

    if (checkBtn) {
        checkBtn.onclick = () => {
            statusSpan.innerText = "Checking...";
            fetch('http://localhost:5000/download', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({})
            })
                .then(r => {
                    if (r.status === 400 || r.ok) statusSpan.innerText = "Connected!";
                    else statusSpan.innerText = "Running but Error";
                })
                .catch(e => statusSpan.innerText = "Not Connected (Start App)");
        };
    }

    // 2. Settings Logic
    const settings = [
        { id: 'autoSend', key: 'autoSend320', default: true },
        { id: 'prevDupes', key: 'prevDupes320', default: true },
        { id: 'skipMashups', key: 'skipMashups320', default: false },
        { id: 'skipLong', key: 'skipLong320', default: false },
        { id: 'skipAds', key: 'skipAds320', default: false }
    ];

    // Load settings
    const keys = settings.map(s => s.key);
    chrome.storage.local.get(keys, (result) => {
        settings.forEach(setting => {
            const el = document.getElementById(setting.id);
            if (result[setting.key] === undefined) {
                el.checked = setting.default;
                chrome.storage.local.set({ [setting.key]: setting.default });
            } else {
                el.checked = result[setting.key];
            }
        });
    });

    // Save settings listeners
    settings.forEach(setting => {
        const el = document.getElementById(setting.id);
        el.addEventListener('change', (e) => {
            chrome.storage.local.set({ [setting.key]: e.target.checked });
        });
    });
});
