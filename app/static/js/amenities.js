document.addEventListener("DOMContentLoaded", () => {
    const buttons = document.querySelectorAll(".amenity-pill");
    const hiddenInput = document.getElementById("amenities_json");
    const selected = new Set();

    buttons.forEach((btn) => {
        btn.addEventListener("click", () => {
            const value = btn.dataset.amenity;
            if (selected.has(value)) {
                selected.delete(value);
                btn.classList.remove("bg-blue-700", "text-white", "border-blue-700");
                btn.classList.add("bg-white", "text-gray-700", "border-gray-300");
            } else {
                selected.add(value);
                btn.classList.remove("bg-white", "text-gray-700", "border-gray-300");
                btn.classList.add("bg-blue-700", "text-white", "border-blue-700");
            }
            hiddenInput.value = JSON.stringify(Array.from(selected));
        });
    });
});