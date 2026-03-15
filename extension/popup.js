document.addEventListener('DOMContentLoaded', async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  
  const titleInput = document.getElementById('title');
  const urlInput = document.getElementById('url');
  const notesArea = document.getElementById('notes');
  const saveBtn = document.getElementById('saveBtn');
  const statusDiv = document.getElementById('status');

  // Set initial values
  titleInput.value = tab.title;
  urlInput.value = tab.url;

  // Load API secret from storage if exists
  const storage = await chrome.storage.local.get(['apiSecret', 'apiBase']);
  const apiSecret = storage.apiSecret || 'change_this_to_a_random_32_char_string'; // default for local dev
  const apiBase = storage.apiBase || 'http://localhost:8000';

  saveBtn.addEventListener('click', async () => {
    saveBtn.disabled = true;
    statusDiv.textContent = 'Saving...';
    statusDiv.className = '';

    try {
      const response = await fetch(`${apiBase}/api/articles`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-API-Secret': apiSecret
        },
        body: JSON.stringify({
          url: urlInput.value,
          title: titleInput.value,
          notes: notesArea.value,
          source: 'extension'
        })
      });

      const data = await response.json();

      if (response.ok) {
        if (data.duplicate) {
          statusDiv.textContent = 'Already in your Second Brain!';
          statusDiv.className = 'error';
        } else {
          statusDiv.textContent = '✓ Saved successfully!';
          statusDiv.className = 'success';
          setTimeout(() => window.close(), 1500);
        }
      } else {
        throw new Error(data.detail || 'Failed to save');
      }
    } catch (err) {
      statusDiv.textContent = `Error: ${err.message}`;
      statusDiv.className = 'error';
      saveBtn.disabled = false;
    }
  });
});
