document.addEventListener('DOMContentLoaded', () => {
    const resumeInput = document.querySelector('#resume-input');
    if (resumeInput) {
        resumeInput.addEventListener('change', (e) => {
            const fileNameDisplay = document.querySelector('#file-name-display');
            if (fileNameDisplay && e.target.files.length > 0) {
                fileNameDisplay.textContent = `Selected: ${e.target.files[0].name}`;
            }
        });
    }
});
