(() => {
    const preview = document.querySelector('[data-expense-preview]');
    if (!preview) {
        return;
    }

    const startInput = document.querySelector('[name="start_date"]');
    const endInput = document.querySelector('[name="end_date"]');
    const message = preview.querySelector('[data-preview-message]');
    const amounts = preview.querySelector('[data-preview-amounts]');
    const duration = preview.querySelector('[data-duration-days]');
    const perDiemTotal = preview.querySelector('[data-per-diem-total]');
    const lodgingTotal = preview.querySelector('[data-lodging-total]');
    const expenseTotal = preview.querySelector('[data-expense-total]');
    const perDiemRate = Number(preview.dataset.perDiemRate);
    const lodgingRate = Number(preview.dataset.lodgingRate);
    const formatter = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 });

    const formatFcfa = (amount) => `${formatter.format(amount)} FCFA`;
    const parseDate = (value) => {
        const parts = value.split('-').map(Number);
        if (parts.length !== 3 || parts.some(Number.isNaN)) {
            return null;
        }
        return Date.UTC(parts[0], parts[1] - 1, parts[2]);
    };

    const updatePreview = () => {
        if (!startInput.value || !endInput.value) {
            preview.hidden = true;
            return;
        }

        const start = parseDate(startInput.value);
        const end = parseDate(endInput.value);
        if (start === null || end === null || end < start) {
            preview.hidden = false;
            message.textContent = 'La date de fin doit être égale ou postérieure à la date de début.';
            message.hidden = false;
            amounts.hidden = true;
            return;
        }

        const days = Math.floor((end - start) / 86400000) + 1;
        const perDiem = days * perDiemRate;
        const lodging = days * lodgingRate;
        message.hidden = true;
        amounts.hidden = false;
        duration.textContent = `${days} jour${days > 1 ? 's' : ''}`;
        perDiemTotal.textContent = formatFcfa(perDiem);
        lodgingTotal.textContent = formatFcfa(lodging);
        expenseTotal.textContent = formatFcfa(perDiem + lodging);
        preview.hidden = false;
    };

    startInput.addEventListener('input', updatePreview);
    endInput.addEventListener('input', updatePreview);
    updatePreview();
})();
