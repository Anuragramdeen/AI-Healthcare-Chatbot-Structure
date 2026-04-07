document.addEventListener("DOMContentLoaded", async () => {
    const storageKeyTheme = "healthai-theme";
    const viewMeta = {
        home: ["Health Chatbot Dashboard", "AI-powered care companion"],
        "symptom-checker": ["AI Symptom Checker", "Powered by AI"],
        "prescription-analyzer": ["Prescription Analyzer", "Review medicines and safety notes"],
        "medical-history": ["Medical History", "View your recent care events"],
        "profile-settings": ["Profile Settings", "Manage your personal information"]
    };

    const elements = {
        views: [...document.querySelectorAll(".view")],
        openButtons: [...document.querySelectorAll("[data-open-view]")],
        backButton: document.getElementById("view-back-button"),
        headerTitle: document.getElementById("header-title"),
        headerSubtitle: document.getElementById("header-subtitle"),
        sosButton: document.getElementById("sos-button"),
        themeToggle: document.getElementById("theme-toggle"),
        logoutButton: document.getElementById("logout-button"),
        profileFields: [...document.querySelectorAll("[data-profile-field]")],
        profileEditButton: document.getElementById("profile-edit-btn"),
        profileFirstName: document.getElementById("profile-first-name"),
        profileNameHeading: document.getElementById("profile-name-heading"),
        profileEmailHeading: document.getElementById("profile-email-heading"),
        profileAvatar: document.getElementById("profile-avatar"),
        consultationCount: document.getElementById("consultation-count"),
        healthScore: document.getElementById("health-score"),
        medicationCount: document.getElementById("medication-count"),
        heroScore: document.getElementById("hero-score"),
        historyTotalCount: document.getElementById("history-total-count"),
        historySymptomCount: document.getElementById("history-symptom-count"),
        historyPrescriptionCount: document.getElementById("history-prescription-count"),
        historyList: document.getElementById("history-list"),
        historyFilters: [...document.querySelectorAll("[data-history-filter]")],
        messages: document.getElementById("messages"),
        chatForm: document.getElementById("chat-form"),
        userInput: document.getElementById("user-input"),
        sendButton: document.getElementById("send-btn"),
        symptomChips: [...document.querySelectorAll("[data-symptom]")],
        prescriptionInput: document.getElementById("prescription-input"),
        prescriptionImageInput: document.getElementById("prescription-image-input"),
        clearPrescriptionImagesButton: document.getElementById("clear-prescription-images"),
        prescriptionImagePreview: document.getElementById("prescription-image-preview"),
        prescriptionUploadHelp: document.getElementById("prescription-upload-help"),
        loadSampleButton: document.getElementById("load-sample-prescription"),
        analyzePrescriptionButton: document.getElementById("analyze-prescription"),
        analysisStatus: document.getElementById("analysis-status"),
        analysisSummary: document.getElementById("analysis-summary"),
        analysisResults: document.getElementById("analysis-results"),
        analysisAlerts: document.getElementById("analysis-alerts")
    };

    const state = {
        activeView: "home",
        isProfileEditing: false,
        historyFilter: "all",
        chatInitialized: false,
        currentUser: null,
        profile: createEmptyProfile(),
        history: [],
        uploadedPrescriptionImages: []
    };

    const samplePrescription = [
        "Paracetamol 500mg - 1 tablet twice daily after food",
        "Cetirizine 10mg - 1 tablet at bedtime",
        "ORS - sip after each loose stool"
    ].join("\n");

    applyStoredTheme();
    bindEventListeners();
    renderPrescriptionImagePreview();
    renderPrescriptionPlaceholder();

    try {
        await hydrateDashboard();
        switchView("home");
    } catch (error) {
        handleAuthFailure(error);
        return;
    }

    window.addEventListener("beforeunload", () => {
        state.uploadedPrescriptionImages.forEach((image) => URL.revokeObjectURL(image.url));
    });

    function bindEventListeners() {
        elements.openButtons.forEach((button) => {
            button.addEventListener("click", () => switchView(button.dataset.openView));
        });

        elements.backButton.addEventListener("click", () => switchView("home"));

        elements.themeToggle.addEventListener("click", () => {
            const isDark = document.body.classList.toggle("theme-dark");
            localStorage.setItem(storageKeyTheme, isDark ? "dark" : "light");
            updateThemeIcon(isDark);
        });

        elements.sosButton.addEventListener("click", () => {
            window.location.href = "sos.html";
        });

        elements.logoutButton.addEventListener("click", async () => {
            try {
                await API.get("/logout");
            } catch (_error) {
                // Redirecting to the login page is still safe if logout fails.
            }
            API.clearToken();
            window.location.href = "login.html";
        });

        elements.profileEditButton.addEventListener("click", async () => {
            if (state.isProfileEditing) {
                await saveProfile();
                return;
            }
            state.isProfileEditing = true;
            renderProfile();
        });

        elements.historyFilters.forEach((button) => {
            button.addEventListener("click", () => {
                state.historyFilter = button.dataset.historyFilter;
                renderHistory();
            });
        });

        elements.chatForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            const text = elements.userInput.value.trim();
            if (!text) {
                return;
            }
            await handleSymptomMessage(text);
        });

        elements.symptomChips.forEach((chip) => {
            chip.addEventListener("click", async () => {
                await handleSymptomMessage(`I am experiencing ${chip.dataset.symptom.toLowerCase()}.`);
            });
        });

        elements.loadSampleButton.addEventListener("click", () => {
            elements.prescriptionInput.value = samplePrescription;
            elements.prescriptionInput.focus();
        });

        elements.prescriptionImageInput.addEventListener("change", (event) => {
            const files = Array.from(event.target.files || []).filter((file) => file.type.startsWith("image/"));
            setUploadedPrescriptionImages(files);
        });

        elements.clearPrescriptionImagesButton.addEventListener("click", () => {
            clearUploadedPrescriptionImages();
        });

        elements.analyzePrescriptionButton.addEventListener("click", async () => {
            await requestPrescriptionAnalysis();
        });
    }

    async function hydrateDashboard() {
        const profileResponse = await API.get("/profile");
        state.currentUser = profileResponse.user;
        state.profile = normalizeProfile(profileResponse.user);
        renderProfile();
        await refreshHistory();
        updateStats();
    }

    function switchView(viewName) {
        state.activeView = viewName;
        elements.views.forEach((view) => {
            const isActive = view.dataset.view === viewName;
            view.hidden = !isActive;
            view.classList.toggle("is-active", isActive);
        });

        const [title, subtitle] = viewMeta[viewName];
        elements.headerTitle.textContent = title;
        elements.headerSubtitle.textContent = subtitle;
        elements.backButton.classList.toggle("is-visible", viewName !== "home");

        if (viewName === "symptom-checker" && !state.chatInitialized) {
            addMessage(
                "Hello! I'm Health Chatbot, your AI health assistant. Please describe your symptoms, and I'll help organize first-step guidance. Remember, I'm here to provide information, not replace professional medical advice.",
                "bot"
            );
            state.chatInitialized = true;
        }

        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    async function handleSymptomMessage(text) {
        addMessage(text, "user");
        elements.userInput.value = "";
        elements.sendButton.disabled = true;
        const typingMessage = addMessage("Health Chatbot is preparing AI guidance...", "bot", true);

        try {
            const response = await API.post("/predict", { symptoms: text });
            typingMessage.remove();
            addMessage(formatPredictionMessage(response.response), "bot");
            await refreshHistory();
        } catch (error) {
            typingMessage.remove();
            handleRequestError(error, "We could not analyze those symptoms right now.");
        } finally {
            elements.sendButton.disabled = false;
        }
    }

    async function requestPrescriptionAnalysis() {
        const input = elements.prescriptionInput.value.trim();

        if (!input && !state.uploadedPrescriptionImages.length) {
            alert("Add prescription text or upload at least one image first.");
            return;
        }

        const formData = new FormData();
        if (input) {
            formData.append("prescription_text", input);
        }
        state.uploadedPrescriptionImages.forEach((image) => {
            formData.append("images", image.file);
        });

        elements.analyzePrescriptionButton.disabled = true;
        elements.analysisStatus.textContent = "Analyzing prescription details...";

        try {
            const response = await API.post("/prescription", formData);
            renderPrescriptionResults(response.analysis);
            await refreshHistory();
        } catch (error) {
            renderPrescriptionPlaceholder("We could not analyze the prescription right now.");
            handleRequestError(error, "We could not analyze that prescription.");
        } finally {
            elements.analyzePrescriptionButton.disabled = false;
        }
    }

    function renderPrescriptionResults(analysis) {
        elements.analysisStatus.textContent = analysis.statusText || "Analysis completed.";
        elements.analysisSummary.innerHTML = (analysis.summary || []).map((item) => `
            <article class="summary-card">
                <span>${escapeHtml(item.label)}</span>
                <strong>${escapeHtml(item.value)}</strong>
            </article>
        `).join("");

        elements.analysisResults.innerHTML = (analysis.items || []).map((item) => `
            <article class="analysis-card">
                <h4>${escapeHtml(item.medicine_name || item.medicineName || item.name)}</h4>
                <p>${escapeHtml(item.details || item.instruction || "No details provided.")}</p>
                <div class="analysis-meta">
                    <span class="small-pill">${escapeHtml(item.timing || "Follow the prescription.")}</span>
                    <span class="small-pill">${escapeHtml(item.caution || "Confirm with pharmacist.")}</span>
                </div>
            </article>
        `).join("");

        const alerts = [...(analysis.alerts || [])];
        if (analysis.disclaimer) {
            alerts.push(analysis.disclaimer);
        }
        elements.analysisAlerts.innerHTML = alerts.map((item) => `
            <article class="alert-item">
                <p>${escapeHtml(item)}</p>
            </article>
        `).join("");
    }

    function renderPrescriptionPlaceholder(statusText = "Use the example or paste your own medicine notes to generate a summary.") {
        elements.analysisStatus.textContent = statusText;
        elements.analysisSummary.innerHTML = `
            <article class="summary-card">
                <span>Medicines reviewed</span>
                <strong>0</strong>
            </article>
            <article class="summary-card">
                <span>Images attached</span>
                <strong>0</strong>
            </article>
            <article class="summary-card">
                <span>Recommended next step</span>
                <strong>Add prescription details</strong>
            </article>
        `;
        elements.analysisResults.innerHTML = "";
        elements.analysisAlerts.innerHTML = "";
    }

    async function saveProfile() {
        const payload = {
            fullName: getProfileFieldValue("fullName"),
            email: getProfileFieldValue("email"),
            phone: getProfileFieldValue("phone"),
            dateOfBirth: getProfileFieldValue("dateOfBirth"),
            address: getProfileFieldValue("address"),
            bloodGroup: getProfileFieldValue("bloodGroup"),
            allergies: getProfileFieldValue("allergies"),
            currentMedications: getProfileFieldValue("currentMedications"),
            emergencyContact: getProfileFieldValue("emergencyContact"),
            username: state.currentUser?.username || ""
        };

        try {
            const response = await API.put("/profile", payload);
            state.currentUser = response.user;
            state.profile = normalizeProfile(response.user);
            state.isProfileEditing = false;
            renderProfile();
            await refreshHistory();
            updateStats();
        } catch (error) {
            handleRequestError(error, "We could not save your profile.");
        }
    }

    async function refreshHistory() {
        const response = await API.get("/history");
        state.history = response.history || [];
        renderHistory();
        updateStats();
    }

    function renderProfile() {
        elements.profileFields.forEach((field) => {
            field.value = state.profile[field.dataset.profileField] || "";
            field.disabled = !state.isProfileEditing;
        });

        const fullName = state.profile.fullName || state.currentUser?.name || "User";
        const firstName = fullName.split(" ")[0];
        const welcomeName = state.currentUser?.username || firstName;

        elements.profileFirstName.textContent = welcomeName;
        elements.profileNameHeading.textContent = fullName;
        elements.profileEmailHeading.textContent = state.profile.email || "Not provided";
        elements.profileAvatar.textContent = firstName.charAt(0).toUpperCase();
        elements.profileEditButton.innerHTML = state.isProfileEditing
            ? '<i class="fa-regular fa-floppy-disk"></i><span>Save Profile</span>'
            : '<i class="fa-regular fa-pen-to-square"></i><span>Edit Profile</span>';
    }

    function renderHistory() {
        elements.historyFilters.forEach((button) => {
            button.classList.toggle("is-active", button.dataset.historyFilter === state.historyFilter);
        });

        const filteredHistory = state.history.filter((item) => state.historyFilter === "all" || item.type === state.historyFilter);

        if (!filteredHistory.length) {
            elements.historyList.innerHTML = `
                <article class="panel empty-state">
                    <h4>No history entries yet</h4>
                    <p>Use the symptom checker or prescription analyzer to create your first care event.</p>
                </article>
            `;
            updateHistoryCounts();
            return;
        }

        elements.historyList.innerHTML = filteredHistory.map((item) => `
            <article class="history-item">
                <div class="history-top">
                    <div>
                        <span class="history-type ${escapeHtml(item.type)}">${escapeHtml(historyLabel(item.type))}</span>
                        <h4>${escapeHtml(item.title)}</h4>
                        <p>${escapeHtml(item.summary)}</p>
                    </div>
                    <span class="history-meta">${escapeHtml(formatDateTime(item.timestamp))}</span>
                </div>
                <p class="history-detail">${escapeHtml(item.detail)}</p>
            </article>
        `).join("");

        updateHistoryCounts();
    }

    function updateStats() {
        const medicationTotal = parseMedicationCount(state.profile.currentMedications);
        const healthScore = Math.min(99, 40 + Object.values(state.profile).filter((value) => String(value || "").trim()).length * 5);
        const careSessions = state.history.filter((item) => item.type !== "profile").length;

        elements.consultationCount.textContent = String(careSessions);
        elements.healthScore.textContent = `${healthScore}%`;
        elements.heroScore.textContent = `${healthScore}%`;
        elements.medicationCount.textContent = String(medicationTotal);
        updateHistoryCounts();
    }

    function updateHistoryCounts() {
        elements.historyTotalCount.textContent = String(state.history.length);
        elements.historySymptomCount.textContent = String(state.history.filter((item) => item.type === "symptom").length);
        elements.historyPrescriptionCount.textContent = String(state.history.filter((item) => item.type === "prescription").length);
    }

    function setUploadedPrescriptionImages(files) {
        state.uploadedPrescriptionImages.forEach((image) => URL.revokeObjectURL(image.url));
        state.uploadedPrescriptionImages = files.slice(0, 4).map((file) => ({
            file,
            name: file.name,
            size: formatFileSize(file.size),
            url: URL.createObjectURL(file)
        }));
        renderPrescriptionImagePreview();
    }

    function clearUploadedPrescriptionImages() {
        state.uploadedPrescriptionImages.forEach((image) => URL.revokeObjectURL(image.url));
        state.uploadedPrescriptionImages = [];
        elements.prescriptionImageInput.value = "";
        renderPrescriptionImagePreview();
    }

    function renderPrescriptionImagePreview() {
        if (!state.uploadedPrescriptionImages.length) {
            elements.prescriptionUploadHelp.textContent = "Upload JPG or PNG prescription photos.";
            elements.prescriptionImagePreview.innerHTML = '<div class="upload-empty">No prescription images uploaded yet.</div>';
            return;
        }

        elements.prescriptionUploadHelp.textContent = `${state.uploadedPrescriptionImages.length} image${state.uploadedPrescriptionImages.length === 1 ? "" : "s"} ready for analysis.`;
        elements.prescriptionImagePreview.innerHTML = state.uploadedPrescriptionImages.map((image, index) => `
            <article class="upload-preview-card">
                <img src="${image.url}" alt="Uploaded prescription ${index + 1}">
                <div class="upload-preview-copy">
                    <strong>${escapeHtml(image.name)}</strong>
                    <span>${escapeHtml(image.size)}</span>
                </div>
            </article>
        `).join("");
    }

    function normalizeProfile(user) {
        const profile = user?.profile || createEmptyProfile();
        return {
            fullName: profile.fullName || user?.name || "",
            email: profile.email || user?.email || "",
            username: user?.username || profile.username || "",
            phone: profile.phone || "",
            dateOfBirth: profile.dateOfBirth || "",
            address: profile.address || "",
            bloodGroup: profile.bloodGroup || "",
            allergies: profile.allergies || "",
            currentMedications: profile.currentMedications || "",
            emergencyContact: profile.emergencyContact || ""
        };
    }

    function createEmptyProfile() {
        return {
            fullName: "",
            email: "",
            username: "",
            phone: "",
            dateOfBirth: "",
            address: "",
            bloodGroup: "",
            allergies: "",
            currentMedications: "",
            emergencyContact: ""
        };
    }

    function getProfileFieldValue(fieldName) {
        const field = elements.profileFields.find((item) => item.dataset.profileField === fieldName);
        return field ? field.value.trim() : "";
    }

    function formatPredictionMessage(response) {
        const blocks = [
            `Possible condition: ${response.disease || "General health concern"}`,
            response.description || "No additional details were returned.",
            `Severity: ${response.severity || "Unknown"}`
        ];

        if (Array.isArray(response.recommendedActions) && response.recommendedActions.length) {
            blocks.push(`Next steps: ${response.recommendedActions.join(" ")}`);
        }

        if (response.disclaimer) {
            blocks.push(response.disclaimer);
        }

        return blocks.join("\n\n");
    }

    function applyStoredTheme() {
        const isDark = localStorage.getItem(storageKeyTheme) === "dark";
        document.body.classList.toggle("theme-dark", isDark);
        updateThemeIcon(isDark);
    }

    function updateThemeIcon(isDark) {
        elements.themeToggle.innerHTML = isDark
            ? '<i class="fa-regular fa-sun"></i>'
            : '<i class="fa-regular fa-moon"></i>';
    }

    function handleRequestError(error, fallbackMessage) {
        if (error.status === 401) {
            handleAuthFailure(error);
            return;
        }
        alert(error.message || fallbackMessage);
    }

    function handleAuthFailure(_error) {
        API.clearToken();
        window.location.href = "login.html";
    }

    function historyLabel(type) {
        if (type === "symptom") return "Symptom Check";
        if (type === "prescription") return "Prescription";
        if (type === "profile") return "Profile Update";
        return "Care Event";
    }

    function parseMedicationCount(medications) {
        return String(medications || "").split(/[,\n]/).map((item) => item.trim()).filter(Boolean).length || 0;
    }

    function formatFileSize(value) {
        if (value < 1024 * 1024) {
            return `${Math.max(1, Math.round(value / 1024))} KB`;
        }
        return `${(value / (1024 * 1024)).toFixed(1)} MB`;
    }

    function addMessage(text, author, isTyping = false) {
        const message = document.createElement("article");
        message.className = `message ${author}`;
        message.innerHTML = `
            <p>${escapeHtml(text)}</p>
            <span class="message-time">${isTyping ? "typing..." : formatTime(new Date())}</span>
        `;
        elements.messages.appendChild(message);
        elements.messages.scrollTop = elements.messages.scrollHeight;
        return message;
    }

    function formatTime(date) {
        return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    }

    function formatDateTime(value) {
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) {
            return "Recently";
        }
        return `${date.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })} at ${formatTime(date)}`;
    }

    function escapeHtml(value) {
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }
});
