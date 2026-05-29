const handleVideoEnd = (e) => {
    window.scrollBy({ top: window.innerHeight, behavior: 'smooth' });
};

const observer = new MutationObserver((mutations) => {
    mutations.forEach(mutation => {
        mutation.addedNodes.forEach(node => {
            const video = node.nodeName === 'VIDEO' ? node : node.querySelector?.('video');
            if (video && !video.dataset.autoScrollAttached) {
                video.addEventListener('ended', handleVideoEnd);
                video.dataset.autoScrollAttached = "true";
            }
        });
    });
});

observer.observe(document.body, { childList: true, subtree: true });
