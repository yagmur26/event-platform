document.addEventListener("DOMContentLoaded", () => {
    // Mobil menü açma/kapama
    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");
    if (navToggle && navLinks) {
        navToggle.addEventListener("click", () => {
            navLinks.classList.toggle("open");
        });
    }

    // Giriş / Kayıt ol sekme geçişleri (auth.html)
    const authTabs = document.querySelectorAll(".auth-tab");
    const authForms = document.querySelectorAll(".auth-form");
    authTabs.forEach(tab => {
        tab.addEventListener("click", () => {
            authTabs.forEach(t => t.classList.remove("active"));
            authForms.forEach(f => f.classList.add("hidden"));
            
            tab.classList.add("active");
            const targetForm = document.getElementById(tab.dataset.target);
            if (targetForm) targetForm.classList.remove("hidden");
        });
    });
});