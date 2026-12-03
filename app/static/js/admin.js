document.addEventListener("DOMContentLoaded", () => {
    const deleteForms = document.querySelectorAll(".confirm-delete");
    deleteForms.forEach(form => {
        form.addEventListener("submit", (e) => {
            if (!confirm("Bu kaydı silmek istediğinize emin misiniz? Bu işlem geri alınamaz.")) {
                e.preventDefault();
            }
        });
    });
});