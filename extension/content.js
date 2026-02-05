// Video to Audio Helper Content Script
console.log("Video to Audio Helper loaded");

let autoSendEnabled = true;
let prevDupesEnabled = true;
let skipMashupsEnabled = false;
let skipLongEnabled = false;
let skipAdsEnabled = false;

let currentVideoId = null;
let hasTriggeredForCurrentVideo = false;

// Initialize settings
const keys = ['autoSend320', 'prevDupes320', 'skipMashups320', 'skipLong320', 'skipAds320'];
let downloadedCache = new Set(); // Cache checked video IDs

chrome.storage.local.get(keys, (result) => {
    if (result.autoSend320 !== undefined) autoSendEnabled = result.autoSend320;
    if (result.prevDupes320 !== undefined) prevDupesEnabled = result.prevDupes320;
    if (result.skipMashups320 !== undefined) skipMashupsEnabled = result.skipMashups320;
    if (result.skipLong320 !== undefined) skipLongEnabled = result.skipLong320;
    if (result.skipAds320 !== undefined) skipAdsEnabled = result.skipAds320;
});

// Listen for setting changes
chrome.storage.onChanged.addListener((changes, namespace) => {
    if (namespace === 'local') {
        if (changes.autoSend320) autoSendEnabled = changes.autoSend320.newValue;
        if (changes.prevDupes320) prevDupesEnabled = changes.prevDupes320.newValue;
        if (changes.skipMashups320) skipMashupsEnabled = changes.skipMashups320.newValue;
        if (changes.skipLong320) skipLongEnabled = changes.skipLong320.newValue;
        if (changes.skipAds320) skipAdsEnabled = changes.skipAds320.newValue;
    }
});

function getVideoId() {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get('v');
}

function sendDownloadRequest(url, isAuto = false) {
    console.log(`[V2A] Sending video: ${url} (Auto: ${isAuto})`);

    // Update button if it exists for visual feedback
    const btn = document.getElementById('v2a-download-btn');
    if (btn) btn.innerText = isAuto ? 'Auto-Sending...' : 'Sending...';

    const payload = {
        action: "download",
        url: url,
        isAuto: isAuto,
        checkDuplicates: prevDupesEnabled,
        skipMashups: skipMashupsEnabled,
        skipLong: skipLongEnabled
    };

    chrome.runtime.sendMessage(payload, (response) => {
        if (response && response.success) {
            // Check if it was skipped
            if (response.npdata && response.npdata.status && response.npdata.status.includes('Skipped')) {
                console.log(`[V2A] Download skipped: ${response.npdata.status}`);
                if (btn) {
                    // Show specific skipped reason
                    const reason = response.npdata.status.replace('Skipped', '').trim(); // e.g. "(Duplicate)"
                    btn.innerText = `Skipped ${reason}`;
                    btn.style.backgroundColor = '#FFA500'; // Orange for warning

                    // Revert after 4 seconds
                    setTimeout(() => {
                        btn.innerText = 'Download MP3';
                        btn.style.backgroundColor = '#FF0000';
                    }, 4000);
                }
            } else {
                console.log('[V2A] Download request sent successfully');
                if (btn) {
                    btn.innerText = isAuto ? 'Sent (Auto)!' : 'Sent!';
                    setTimeout(() => btn.innerText = 'Download MP3', 3000);
                }
            }
        } else {
            console.error('[V2A] Error sending request:', response ? response.error : 'Unknown error');
            if (btn) btn.innerText = 'Failed (Is app running?)';
        }
    });
}

function checkDownloadStatus(videoId) {
    if (!videoId) return;

    // Avoid re-checking if we already know it's downloaded
    if (downloadedCache.has(videoId)) {
        showGreenTick();
        return;
    }

    // Clean title more aggressively for better matching
    let title = document.title;
    title = title.replace(/^\(\d+\)\s+/, ""); // Remove notification count
    title = title.replace(/\s-\sYouTube$/, ""); // Remove " - YouTube" suffix
    title = title.replace(/\s+-\s+Topic$/, ""); // Remove " - Topic" suffix

    chrome.runtime.sendMessage({
        action: "check",
        videoId: videoId,
        title: title
    }, (response) => {
        if (response && response.success) {
            if (response.data.is_downloaded) {
                console.log(`[V2A] Video ${videoId} is already downloaded.`);
                downloadedCache.add(videoId);
                showGreenTick();
            } else {
                removeGreenTick();
            }
        } else {
            console.error('[V2A] Error checking status:', response ? response.error : 'Unknown error');
        }
    });
}

function showGreenTick() {
    const btn = document.getElementById('v2a-download-btn');
    if (btn && !document.getElementById('v2a-tick')) {
        const tick = document.createElement('span');
        tick.id = 'v2a-tick';
        tick.innerText = ' ✓';
        tick.style.color = '#00FF00'; // Bright green
        tick.style.fontWeight = 'bold';
        tick.style.fontSize = '16px';
        tick.style.marginLeft = '5px';
        tick.title = 'Already Downloaded';
        btn.parentNode.insertBefore(tick, btn.nextSibling);

        // Optional: Change button style to indicate downloaded state?
        // btn.style.backgroundColor = '#2E7D32'; 
    }
}

function removeGreenTick() {
    const tick = document.getElementById('v2a-tick');
    if (tick) tick.remove();
}


function handleTimeUpdate(e) {
    // Check if auto-send is enabled
    if (!autoSendEnabled) return;

    const video = e.target;
    if (!video.duration) return;

    // Check if we changed video ID (SPA navigation)
    const newVideoId = getVideoId();
    if (newVideoId && newVideoId !== currentVideoId) {
        currentVideoId = newVideoId;
        hasTriggeredForCurrentVideo = false;
        console.log(`[V2A] New video detected: ${currentVideoId}`);
        checkDownloadStatus(currentVideoId);
    }

    // Check if triggered
    if (hasTriggeredForCurrentVideo) return;

    // Check percentage
    const percent = video.currentTime / video.duration;

    if (percent >= 0.90 && currentVideoId) {
        // Double check not to auto-send if we already know it's downloaded
        if (downloadedCache.has(currentVideoId)) {
            if (!hasTriggeredForCurrentVideo) {
                console.log('[V2A] 90% reached, but already in download cache. Skipping auto-send.');
                hasTriggeredForCurrentVideo = true; // Mark as handled so we don't log repeatedly
            }
            return;
        }

        console.log('[V2A] 90% reached, triggering auto-download');
        hasTriggeredForCurrentVideo = true;
        sendDownloadRequest(window.location.href, true);
    }
}

function monitorVideo() {
    const video = document.querySelector('video');
    if (video && !video.hasAttribute('data-v2a-monitored')) {
        console.log('[V2A] Video element found, attaching monitor');
        video.setAttribute('data-v2a-monitored', 'true');
        video.addEventListener('timeupdate', handleTimeUpdate);
    }
}

function createDownloadButton() {
    // Check if button already exists
    if (document.getElementById('v2a-download-btn')) return;

    const targetArea = document.querySelector('#owner') || document.querySelector('#top-row');

    if (targetArea) {
        const btn = document.createElement('button');
        btn.id = 'v2a-download-btn';
        btn.innerText = 'Download MP3';
        btn.style.backgroundColor = '#FF0000';
        btn.style.color = 'white';
        btn.style.border = 'none';
        btn.style.padding = '8px 16px';
        btn.style.marginLeft = '12px';
        btn.style.borderRadius = '18px';
        btn.style.cursor = 'pointer';
        btn.style.fontSize = '14px';
        btn.style.fontWeight = '500';
        btn.style.zIndex = '9999';
        btn.style.height = '36px'; // Match YouTube button height roughly
        btn.style.marginTop = '10px'; // Slight adjustment

        btn.onclick = function () {
            // Manual trigger. We pass false for isAuto.
            const videoUrl = window.location.href;
            hasTriggeredForCurrentVideo = true;
            sendDownloadRequest(videoUrl, false);
        };

        targetArea.appendChild(btn);

        // Check status immediately when button is created (initial load or refresh)
        const vidId = getVideoId();
        if (vidId) checkDownloadStatus(vidId);
    }
}


// Enhanced Skip Ad Logic with MutationObserver for speed and stability
function clickSkipButton() {
    if (!skipAdsEnabled) return;

    const skipSelectors = [
        '.ytp-ad-skip-button',
        '.ytp-ad-skip-button-modern',
        '.videoAdUiSkipButton',
        '.ytp-ad-overlay-close-button',
        '.ytp-skip-ad-button',         // New style
        'button[id^="skip-button"]',    // ID checks
        '[aria-label="Skip ad"]'        // Aria label check
    ];

    for (const selector of skipSelectors) {
        const btn = document.querySelector(selector);
        if (btn) {
            console.log(`[V2A] Skip button found (${selector}), clicking...`);
            btn.click();
            return true;
        }
    }
    return false;
}

// Observer to catch ads immediately as they appear
const adObserver = new MutationObserver((mutations) => {
    if (!skipAdsEnabled) return;

    // Quick check on mutations to see if we should scan
    for (const mutation of mutations) {
        if (mutation.addedNodes.length) {
            if (clickSkipButton()) break;
        }
    }
});

// Start observing the player container if possible, or body
function startAdObserver() {
    const target = document.getElementById('movie_player') || document.body;
    if (target) {
        adObserver.observe(target, { childList: true, subtree: true });
        console.log('[V2A] Ad Observer started');
    }
}

// Run periodically to handle navigation (SPA) and DOM changes
// Also keep the interval as a fallback for the observer
setInterval(() => {
    createDownloadButton();
    monitorVideo();
    clickSkipButton(); // Fallback check

    // Ensure observer is attached
    if (!document.getElementById('movie_player') && !document.body.hasAttribute('v2a-observed')) {
        startAdObserver();
        document.body.setAttribute('v2a-observed', 'true');
    }
}, 1000);

// Initial start
startAdObserver();
