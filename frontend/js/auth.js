document.addEventListener("DOMContentLoaded", async () => {
    const loginForm = document.getElementById("login-form");
    const signupForm = document.getElementById("signup-form");
    const forgotPasswordButton = document.getElementById("forgot-password");
    const socialButtons = [...document.querySelectorAll("#google-login, #google-signup")];
    const authMode = document.body.dataset.authMode;

    try {
        const sessionData = await API.get("/session");
        if (sessionData.authenticated) {
            window.location.href = "index.html";
            return;
        }
    } catch (_error) {
        // Staying on the auth page is expected when no session exists.
    }

    loginForm?.addEventListener("submit", async (event) => {
        event.preventDefault();

        const email = normalizeEmail(document.getElementById("login-email").value);
        const password = document.getElementById("login-password").value.trim();

        if (!email || !password) {
            alert("Please enter both your email and password.");
            return;
        }

        try {
            const response = await API.post("/login", { email, password });
            API.setToken(response.auth_token);
            alert(response.message || "Login successful.");
            window.location.href = normalizeRedirect(response.redirect_url);
        } catch (error) {
            alert(error.message);
        }
    });

    signupForm?.addEventListener("submit", async (event) => {
        event.preventDefault();

        const name = document.getElementById("signup-name").value.trim();
        const username = document.getElementById("signup-username").value.trim();
        const email = normalizeEmail(document.getElementById("signup-email").value);
        const password = document.getElementById("signup-password").value.trim();
        const confirmPassword = document.getElementById("signup-confirm-password").value.trim();

        if (!name || !username || !email || !password || !confirmPassword) {
            alert("Please complete the required sign up fields.");
            return;
        }

        if (username.length < 3) {
            alert("Please choose a username with at least 3 characters.");
            return;
        }

        if (password.length < 6) {
            alert("Please use a password with at least 6 characters.");
            return;
        }

        if (password !== confirmPassword) {
            alert("Passwords do not match yet. Please re-enter them.");
            return;
        }

        try {
            const response = await API.post("/signup", {
                name,
                username,
                email,
                password
            });
            API.setToken(response.auth_token);
            alert(response.message || "Account created successfully.");
            window.location.href = normalizeRedirect(response.redirect_url);
        } catch (error) {
            alert(error.message);
        }
    });

    forgotPasswordButton?.addEventListener("click", () => {
        const email = normalizeEmail(document.getElementById("login-email")?.value);

        if (!email && authMode === "login") {
            alert("Enter your registered email first, then try the password help option again.");
            return;
        }

        alert("Password reset email integration can be added later on the backend.");
    });

    socialButtons.forEach((button) => {
        button.addEventListener("click", () => {
            alert("Google sign-in is not connected yet in this demo.");
        });
    });

    function normalizeEmail(value) {
        return String(value || "").trim().toLowerCase();
    }

    function normalizeRedirect(value) {
        const redirectValue = String(value || "").trim();
        return redirectValue.replace(/^\//, "") || "index.html";
    }
});
