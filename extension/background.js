// background.js - Handles requests to bypass Mixed Content restrictions
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "download") {
        fetch('http://localhost:5000/download', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                url: request.url,
                isAuto: request.isAuto,
                checkDuplicates: request.checkDuplicates,
                skipMashups: request.skipMashups,
                skipLong: request.skipLong
            }),
        })
            .then(response => response.json())
            .then(data => sendResponse({ success: true, npdata: data }))
            .catch(error => sendResponse({ success: false, error: error.toString() }));

        return true; // Keep the message channel open for async response
    } else if (request.action === "check") {
        fetch('http://localhost:5000/check', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                videoId: request.videoId,
                title: request.title
            }),
        })
            .then(response => response.json())
            .then(data => sendResponse({ success: true, data: data }))
            .catch(error => sendResponse({ success: false, error: error.toString() }));

        return true; // Keep the message channel open for async response
    }
});
