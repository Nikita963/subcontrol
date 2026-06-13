/** SubControl frontend helpers */

document.addEventListener("DOMContentLoaded", () => {
    const alerts = document.querySelectorAll(".alert-success");
    alerts.forEach((alert) => {
        setTimeout(() => {
            const closeBtn = alert.querySelector(".btn-close");
            if (closeBtn) closeBtn.click();
        }, 5000);
    });
});
