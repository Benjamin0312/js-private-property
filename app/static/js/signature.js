function initSignaturePad(canvasId, clearBtnId, hiddenInputId) {
    const canvas = document.getElementById(canvasId);
    const clearBtn = document.getElementById(clearBtnId);
    const hiddenInput = document.getElementById(hiddenInputId);
    if (!canvas || !hiddenInput) return;

    const ctx = canvas.getContext("2d");
    let drawing = false;
    let hasStrokes = false;

    function resizeCanvas() {
        const rect = canvas.getBoundingClientRect();
        const ratio = Math.max(window.devicePixelRatio || 1, 1);
        canvas.width = rect.width * ratio;
        canvas.height = rect.height * ratio;
        ctx.scale(ratio, ratio);
        ctx.lineWidth = 2.2;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.strokeStyle = "#0f172a";
    }

    resizeCanvas();
    window.addEventListener("resize", () => {
        if (!hasStrokes) resizeCanvas();
    });

    function getPos(e) {
        const rect = canvas.getBoundingClientRect();
        const clientX = e.touches ? e.touches[0].clientX : e.clientX;
        const clientY = e.touches ? e.touches[0].clientY : e.clientY;
        return {
            x: clientX - rect.left,
            y: clientY - rect.top
        };
    }

    function startDraw(e) {
        e.preventDefault();
        drawing = true;
        hasStrokes = true;
        const pos = getPos(e);
        ctx.beginPath();
        ctx.moveTo(pos.x, pos.y);
    }

    function moveDraw(e) {
        if (!drawing) return;
        e.preventDefault();
        const pos = getPos(e);
        ctx.lineTo(pos.x, pos.y);
        ctx.stroke();
        hiddenInput.value = canvas.toDataURL("image/png");
    }

    function endDraw() {
        if (!drawing) return;
        drawing = false;
        ctx.closePath();
        if (hasStrokes) {
            hiddenInput.value = canvas.toDataURL("image/png");
        }
    }

    canvas.addEventListener("mousedown", startDraw);
    canvas.addEventListener("mousemove", moveDraw);
    window.addEventListener("mouseup", endDraw);

    canvas.addEventListener("touchstart", startDraw, { passive: false });
    canvas.addEventListener("touchmove", moveDraw, { passive: false });
    canvas.addEventListener("touchend", endDraw);

    if (clearBtn) {
        clearBtn.addEventListener("click", () => {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            hasStrokes = false;
            hiddenInput.value = "";
        });
    }
}

document.addEventListener("DOMContentLoaded", () => {
    initSignaturePad("signature-pad", "clear-signature", "signature_data");
    initSignaturePad("witness-signature-pad", "clear-witness-signature", "witness_signature_data");
    initSignaturePad("landlord-signature-pad", "clear-landlord-signature", "landlord_signature_data");
});