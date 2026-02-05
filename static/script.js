document.addEventListener('DOMContentLoaded', () => {
    const dropZone = document.getElementById('drop-zone');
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

    async function handleFile(file) {
        // Show preview
        const reader = new FileReader();
        reader.onload = (e) => {
            previewImage.src = e.target.result;
        };
        reader.readAsDataURL(file);

        // Upload and analyze
        loading.classList.remove('hidden');
        resultDiv.classList.add('hidden');

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/analyze', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();
            
            if (response.ok && data && data.ok !== false) {
                displayResults(data);
            } else {
                if (data && data.debug_image) {
                    previewImage.src = `/static/${data.debug_image}`;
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
        
        // Use debug image if available
        if (data.debug_image) {
            previewImage.src = `/static/${data.debug_image}`;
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
