document.addEventListener('DOMContentLoaded', () => {
  const storageKey = 'eggqual_api_base';
  const urlApi = new URLSearchParams(window.location.search).get('api');
  if (urlApi != null && String(urlApi).trim()) {
    try {
      localStorage.setItem(storageKey, String(urlApi).trim());
    } catch (_) {}
  }

  const storedApi = (() => {
    try {
      return localStorage.getItem(storageKey) || '';
    } catch (_) {
      return '';
    }
  })();

  const defaultApi = (window.APP_CONFIG && window.APP_CONFIG.API_BASE ? String(window.APP_CONFIG.API_BASE) : '');
  let apiBase = String(storedApi || defaultApi || '').replace(/\/+$/, '');

  const apiBaseInput = document.getElementById('api-base-input');
  const apiBaseSave = document.getElementById('api-base-save');
  const apiBaseClear = document.getElementById('api-base-clear');

  function setApiBase(next) {
    apiBase = String(next || '').trim().replace(/\/+$/, '');
    try {
      if (apiBase) localStorage.setItem(storageKey, apiBase);
      else localStorage.removeItem(storageKey);
    } catch (_) {}
    if (apiBaseInput) apiBaseInput.value = apiBase;
    const apiBaseEl = document.getElementById('api-base');
    if (apiBaseEl) {
      apiBaseEl.textContent = apiBase || '(未配置)';
    }
  }

  if (apiBaseInput) apiBaseInput.value = apiBase;
  if (apiBaseSave) {
    apiBaseSave.addEventListener('click', () => {
      setApiBase(apiBaseInput ? apiBaseInput.value : '');
    });
  }
  if (apiBaseClear) {
    apiBaseClear.addEventListener('click', () => {
      setApiBase('');
    });
  }
  const apiBaseEl = document.getElementById('api-base');
  if (apiBaseEl) {
    apiBaseEl.textContent = apiBase || '(未配置)';
  }
  const dropZone = document.getElementById('drop-zone');
  const fileInput = document.getElementById('file-input');
  const fileInput = document.getElementById('file-input');
  const loading = document.getElementById('loading');
  const resultDiv = document.getElementById('result');
  const previewImage = document.getElementById('preview-image');

  dropZone.addEventListener('click', () => fileInput.click());

  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('bg-gray-50');
  });

  dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('bg-gray-50');
  });

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('bg-gray-50');
    if (e.dataTransfer.files.length) {
      handleFile(e.dataTransfer.files[0]);
    }
  });

  fileInput.addEventListener('change', (e) => {
    if (e.target.files.length) {
      handleFile(e.target.files[0]);
    }
  });

  function joinUrl(base, path) {
    if (!base) return path;
    return base.replace(/\/+$/, '') + '/' + String(path || '').replace(/^\/+/, '');
  }

  function debugImageUrl(data) {
    if (!data || !data.debug_image) return null;
    return joinUrl(apiBase, `/static/${data.debug_image}`);
  }

  async function handleFile(file) {
    const reader = new FileReader();
    reader.onload = (e) => {
      previewImage.src = e.target.result;
    };
    reader.readAsDataURL(file);

    if (!apiBase) {
      alert('请先设置后端地址（例如：https://你的后端域名 或 http://localhost:8000）。也可用URL参数 ?api=... 一键设置。');
      return;
    }

    loading.classList.remove('hidden');
    resultDiv.classList.add('hidden');

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch(joinUrl(apiBase, '/analyze'), {
        method: 'POST',
        body: formData
      });

      const data = await response.json();

      if (response.ok && data && data.ok !== false) {
        displayResults(data);
      } else {
        const dbg = debugImageUrl(data);
        if (dbg) {
          previewImage.src = dbg;
        }
        alert('Analysis failed: ' + ((data && data.error) || 'Unknown error'));
      }
    } catch (error) {
      alert('Error: ' + error.message);
    } finally {
      loading.classList.add('hidden');
    }
  }

  function displayResults(data) {
    resultDiv.classList.remove('hidden');

    const dbg = debugImageUrl(data);
    if (dbg) {
      previewImage.src = dbg;
    }

    document.getElementById('score-life').textContent = String(data.stats[0]);
    document.getElementById('score-phys-atk').textContent = String(data.stats[1]);
    document.getElementById('score-mag-atk').textContent = String(data.stats[2]);
    document.getElementById('score-mag-def').textContent = String(data.stats[3]);
    document.getElementById('score-phys-def').textContent = String(data.stats[4]);
    const totalScore = (data && data.score_float != null) ? data.score_float : data.score;
    document.getElementById('total-score').textContent = String(totalScore);
  }
});
