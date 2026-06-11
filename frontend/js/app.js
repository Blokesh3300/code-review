/**
 * AI Code Review & Rewrite Agent
 * Frontend Application Script
 */

document.addEventListener("DOMContentLoaded", () => {
    // UI State
    const state = {
        activeTab: "review", // 'review' or 'rewrite'
        modelProvider: "gemini",
        reviewMode: "single",
        language: "python",
        originalCode: "",
        reviewResults: null,
        rewriteResults: null,
        chatHistory: [],
        token: localStorage.getItem("auth_token") || null,
        userEmail: localStorage.getItem("user_email") || null,
        workspacePath: null,
        repoGraph: null,
        repoResults: null
    };

    // Elements
    const elements = {
        tabReviewBtn: document.getElementById("tab-review-btn"),
        tabRewriteBtn: document.getElementById("tab-rewrite-btn"),
        reviewSection: document.getElementById("review-section"),
        rewriteSection: document.getElementById("rewrite-section"),
        
        providerSelect: document.getElementById("provider-select"),
        reviewModeSelect: document.getElementById("review-mode-select"),
        langSelect: document.getElementById("lang-select"),
        fileInput: document.getElementById("file-input"),
        themeSelect: document.getElementById("theme-select"),
        codeEditor: document.getElementById("code-editor"),
        
        btnSubmitReview: document.getElementById("btn-submit-review"),
        btnSubmitRewrite: document.getElementById("btn-submit-rewrite"),
        rewriteInstructions: document.getElementById("rewrite-instructions"),
        
        loadingOverlay: document.getElementById("loading-overlay"),
        loadingText: document.getElementById("loading-text"),
        
        reviewOutputContainer: document.getElementById("review-output-container"),
        reviewScore: document.getElementById("review-score"),
        reviewSummary: document.getElementById("review-summary"),
        reviewIssuesList: document.getElementById("review-issues-list"),
        
        rewriteOutputContainer: document.getElementById("rewrite-output-container"),
        rewriteExplanation: document.getElementById("rewrite-explanation"),
        diffOutputContainer: document.getElementById("diff-output-container"),
        btnCopyRewrite: document.getElementById("btn-copy-rewrite"),
        welcomeContainer: document.getElementById("welcome-container"),
        
        tabDashboardBtn: document.getElementById("tab-dashboard-btn"),
        tabVideoBtn: document.getElementById("tab-video-btn"),
        tabRagBtn: document.getElementById("tab-rag-btn"),
        codeEditorContainer: document.getElementById("code-editor-container"),
        dashboardUploadContainer: document.getElementById("dashboard-upload-container"),
        dashboardZipCard: document.getElementById("dashboard-zip-card"),
        zipFileInput: document.getElementById("zip-file-input"),
        githubUrlInput: document.getElementById("github-url-input"),
        githubBranchInput: document.getElementById("github-branch-input"),
        btnImportGithub: document.getElementById("btn-import-github"),
        dashboardOutputContainer: document.getElementById("dashboard-output-container"),
        
        videoUploadContainer: document.getElementById("video-upload-container"),
        videoFileInput: document.getElementById("video-file-input"),
        videoOutputContainer: document.getElementById("video-output-container"),
        videoUiList: document.getElementById("video-ui-list"),
        videoUxList: document.getElementById("video-ux-list"),
        videoPerfList: document.getElementById("video-perf-list"),
        videoAccessList: document.getElementById("video-access-list"),
        
        ragControlContainer: document.getElementById("rag-control-container"),
        btnRagIndex: document.getElementById("btn-rag-index"),
        ragIndexStatus: document.getElementById("rag-index-status"),
        ragSearchInput: document.getElementById("rag-search-input"),
        btnRagSearch: document.getElementById("btn-rag-search"),
        ragSearchThread: document.getElementById("rag-search-thread"),
        
        tabRepoBtn: document.getElementById("tab-repo-btn"),
        repoControlContainer: document.getElementById("repo-control-container"),
        btnRepoIndex: document.getElementById("btn-repo-index"),
        repoIndexStatus: document.getElementById("repo-index-status"),
        repoSearchInput: document.getElementById("repo-search-input"),
        btnRepoSearch: document.getElementById("btn-repo-search"),
        repoFileSelect: document.getElementById("repo-file-select"),
        repoFileDeps: document.getElementById("repo-file-deps"),
        repoOutputContainer: document.getElementById("repo-output-container"),
        repoExplanation: document.getElementById("repo-explanation"),
        repoSubgraphViewer: document.getElementById("repo-subgraph-viewer"),
        
        btnExportPdf: document.getElementById("btn-export-pdf"),
        btnExportMd: document.getElementById("btn-export-md"),
        btnExportHtml: document.getElementById("btn-export-html"),
        btnExportJson: document.getElementById("btn-export-json"),
        
        scoreProject: document.getElementById("score-project"),
        scoreSecurity: document.getElementById("score-security"),
        scorePerformance: document.getElementById("score-performance"),
        scoreMaintainability: document.getElementById("score-maintainability"),
        
        statFiles: document.getElementById("stat-files"),
        statLines: document.getElementById("stat-lines"),
        
        chatToggleBtn: document.getElementById("chat-toggle-btn"),
        chatDrawer: document.getElementById("chat-drawer"),
        chatCloseBtn: document.getElementById("chat-close-btn"),
        chatMessagesThread: document.getElementById("chat-messages-thread"),
        chatForm: document.getElementById("chat-form"),
        chatInput: document.getElementById("chat-input"),

        // Auth layout elements
        btnLoginModal: document.getElementById("btn-login-modal"),
        userProfileMenu: document.getElementById("user-profile-menu"),
        userEmailDisplay: document.getElementById("user-email-display"),
        btnLogout: document.getElementById("btn-logout"),
        btnKeySettings: document.getElementById("btn-key-settings"),
        
        authModal: document.getElementById("auth-modal"),
        authModalClose: document.getElementById("auth-modal-close"),
        authViewLogin: document.getElementById("auth-view-login"),
        authViewRegister: document.getElementById("auth-view-register"),
        authViewForgot: document.getElementById("auth-view-forgot"),
        authViewReset: document.getElementById("auth-view-reset"),
        
        formLogin: document.getElementById("form-login"),
        formRegister: document.getElementById("form-register"),
        formForgot: document.getElementById("form-forgot"),
        formReset: document.getElementById("form-reset"),
        
        btnGotoForgot: document.getElementById("btn-goto-forgot"),
        btnGotoRegister: document.getElementById("btn-goto-register"),
        btnGotoLogin: document.getElementById("btn-goto-login"),
        btnForgotToLogin: document.getElementById("btn-forgot-to-login"),
        btnGotoReset: document.getElementById("btn-goto-reset"),
        btnResetToLogin: document.getElementById("btn-reset-to-login"),
        
        authInfoBox: document.getElementById("auth-info-box"),
        authInfoText: document.getElementById("auth-info-text"),
        
        // Keys modal elements
        keyModal: document.getElementById("key-modal"),
        keyModalClose: document.getElementById("key-modal-close"),
        
        geminiKeyStatus: document.getElementById("gemini-key-status"),
        geminiKeyInputGroup: document.getElementById("gemini-key-input-group"),
        geminiKeyInput: document.getElementById("gemini-key-input"),
        btnSaveGeminiKey: document.getElementById("btn-save-gemini-key"),
        geminiKeyDisplayGroup: document.getElementById("gemini-key-display-group"),
        geminiKeyMasked: document.getElementById("gemini-key-masked"),
        btnDeleteGeminiKey: document.getElementById("btn-delete-gemini-key"),
        
        groqKeyStatus: document.getElementById("groq-key-status"),
        groqKeyInputGroup: document.getElementById("groq-key-input-group"),
        groqKeyInput: document.getElementById("groq-key-input"),
        btnSaveGroqKey: document.getElementById("btn-save-groq-key"),
        groqKeyDisplayGroup: document.getElementById("groq-key-display-group"),
        groqKeyMasked: document.getElementById("groq-key-masked"),
        btnDeleteGroqKey: document.getElementById("btn-delete-groq-key"),
        
        // Explorer Sidebar elements
        btnToggleSidebar: document.getElementById("btn-toggle-sidebar"),
        fileExplorerSidebar: document.getElementById("file-explorer-sidebar"),
        btnCloseExplorer: document.getElementById("btn-close-explorer"),
        fileTreeContainer: document.getElementById("file-tree-container")
    };

    // Helper to perform authenticated requests
    async function apiFetch(url, options = {}) {
        options.headers = options.headers || {};
        if (state.token) {
            options.headers["Authorization"] = `Bearer ${state.token}`;
        }
        return fetch(url, options);
    }

    // Monaco Editor Initialization
    let editorLoaded = false;
    
    function initMonaco() {
        if (typeof require === "undefined") {
            console.error("Monaco loader.js not found.");
            return;
        }
        
        require.config({ paths: { vs: 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.45.0/min/vs' } });
        require(['vs/editor/editor.main'], function () {
            window.editor = monaco.editor.create(document.getElementById('code-editor'), {
                value: `// Paste or upload your code here...\ndef example_function(x):\n    # Write helper logic here\n    return x * 2`,
                language: state.language || 'python',
                theme: 'vs-dark',
                automaticLayout: true,
                scrollBeyondLastLine: false,
                mouseWheelZoom: true,
                lineNumbers: 'on',
                folding: true,
                tabSize: 4,
                insertSpaces: true,
                autoIndent: 'full',
                scrollbar: {
                    vertical: 'auto',
                    horizontal: 'auto',
                    verticalScrollbarSize: 10,
                    horizontalScrollbarSize: 10
                }
            });
            editorLoaded = true;
            console.log("Monaco Editor initialized successfully.");
        });
    }
    
    initMonaco();

    // Tab Switching
    function setTab(tab) {
        state.activeTab = tab;
        
        // Reset tab buttons style
        elements.tabReviewBtn.classList.remove("border-indigo-500", "text-indigo-400");
        elements.tabReviewBtn.classList.add("border-transparent", "text-slate-400");
        elements.tabRewriteBtn.classList.remove("border-indigo-500", "text-indigo-400");
        elements.tabRewriteBtn.classList.add("border-transparent", "text-slate-400");
        elements.tabDashboardBtn.classList.remove("border-indigo-500", "text-indigo-400");
        elements.tabDashboardBtn.classList.add("border-transparent", "text-slate-400");
        elements.tabVideoBtn.classList.remove("border-indigo-500", "text-indigo-400");
        elements.tabVideoBtn.classList.add("border-transparent", "text-slate-400");
        elements.tabRagBtn.classList.remove("border-indigo-500", "text-indigo-400");
        elements.tabRagBtn.classList.add("border-transparent", "text-slate-400");
        elements.tabRepoBtn.classList.remove("border-indigo-500", "text-indigo-400");
        elements.tabRepoBtn.classList.add("border-transparent", "text-slate-400");

        // Hide all control containers (left-pane)
        elements.codeEditorContainer.classList.add("hidden");
        elements.dashboardUploadContainer.classList.add("hidden");
        elements.videoUploadContainer.classList.add("hidden");
        elements.ragControlContainer.classList.add("hidden");
        elements.repoControlContainer.classList.add("hidden");

        // Hide all action sections
        elements.reviewSection.classList.add("hidden");
        elements.rewriteSection.classList.add("hidden");

        // Hide all output containers (right-pane)
        elements.reviewOutputContainer.classList.add("hidden");
        elements.rewriteOutputContainer.classList.add("hidden");
        elements.dashboardOutputContainer.classList.add("hidden");
        elements.videoOutputContainer.classList.add("hidden");
        elements.repoOutputContainer.classList.add("hidden");
        elements.welcomeContainer.classList.remove("hidden");

        if (tab === "review") {
            elements.tabReviewBtn.classList.add("border-indigo-500", "text-indigo-400");
            elements.tabReviewBtn.classList.remove("border-transparent", "text-slate-400");
            elements.codeEditorContainer.classList.remove("hidden");
            elements.reviewSection.classList.remove("hidden");
            if (state.reviewResults) {
                elements.welcomeContainer.classList.add("hidden");
                elements.reviewOutputContainer.classList.remove("hidden");
            }
            if (window.editor) {
                setTimeout(() => { window.editor.layout(); }, 50);
            }
        } else if (tab === "rewrite") {
            elements.tabRewriteBtn.classList.add("border-indigo-500", "text-indigo-400");
            elements.tabRewriteBtn.classList.remove("border-transparent", "text-slate-400");
            elements.codeEditorContainer.classList.remove("hidden");
            elements.rewriteSection.classList.remove("hidden");
            if (state.rewriteResults) {
                elements.welcomeContainer.classList.add("hidden");
                elements.rewriteOutputContainer.classList.remove("hidden");
            }
            if (window.editor) {
                setTimeout(() => { window.editor.layout(); }, 50);
            }
        } else if (tab === "dashboard") {
            elements.tabDashboardBtn.classList.add("border-indigo-500", "text-indigo-400");
            elements.tabDashboardBtn.classList.remove("border-transparent", "text-slate-400");
            elements.dashboardUploadContainer.classList.remove("hidden");
            if (state.dashboardResults) {
                elements.welcomeContainer.classList.add("hidden");
                elements.dashboardOutputContainer.classList.remove("hidden");
            }
        } else if (tab === "video") {
            elements.tabVideoBtn.classList.add("border-indigo-500", "text-indigo-400");
            elements.tabVideoBtn.classList.remove("border-transparent", "text-slate-400");
            elements.videoUploadContainer.classList.remove("hidden");
            if (state.videoResults) {
                elements.welcomeContainer.classList.add("hidden");
                elements.videoOutputContainer.classList.remove("hidden");
            }
        } else if (tab === "rag") {
            elements.tabRagBtn.classList.add("border-indigo-500", "text-indigo-400");
            elements.tabRagBtn.classList.remove("border-transparent", "text-slate-400");
            elements.ragControlContainer.classList.remove("hidden");
        } else if (tab === "repo") {
            elements.tabRepoBtn.classList.add("border-indigo-500", "text-indigo-400");
            elements.tabRepoBtn.classList.remove("border-transparent", "text-slate-400");
            elements.repoControlContainer.classList.remove("hidden");
            if (state.repoResults) {
                elements.welcomeContainer.classList.add("hidden");
                elements.repoOutputContainer.classList.remove("hidden");
            }
        }
    }

    elements.tabReviewBtn.addEventListener("click", () => setTab("review"));
    elements.tabRewriteBtn.addEventListener("click", () => setTab("rewrite"));
    elements.tabDashboardBtn.addEventListener("click", () => setTab("dashboard"));
    elements.tabVideoBtn.addEventListener("click", () => setTab("video"));
    elements.tabRagBtn.addEventListener("click", () => setTab("rag"));

    // File Import Helper
    elements.fileInput.addEventListener("change", (e) => {
        const file = e.target.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = (event) => {
            if (window.editor) {
                window.editor.setValue(event.target.result);
            }
            // Attempt to detect language by extension
            const ext = file.name.split(".").pop().toLowerCase();
            const langMap = {
                py: "python",
                js: "javascript",
                ts: "typescript",
                html: "html",
                css: "css",
                cpp: "cpp",
                java: "java",
                go: "go",
                rs: "rust"
            };
            if (langMap[ext]) {
                elements.langSelect.value = langMap[ext];
                state.language = langMap[ext];
                if (window.editor) {
                    const model = window.editor.getModel();
                    if (model) {
                        monaco.editor.setModelLanguage(model, langMap[ext]);
                    }
                }
            }
        };
        reader.readAsText(file);
    });

    // Sync form options
    elements.providerSelect.addEventListener("change", (e) => {
        state.modelProvider = e.target.value;
    });

    if (elements.reviewModeSelect) {
        elements.reviewModeSelect.addEventListener("change", (e) => {
            state.reviewMode = e.target.value;
        });
    }

    elements.langSelect.addEventListener("change", (e) => {
        state.language = e.target.value;
        if (window.editor) {
            const model = window.editor.getModel();
            if (model) {
                monaco.editor.setModelLanguage(model, state.language);
            }
        }
    });

    if (elements.themeSelect) {
        elements.themeSelect.addEventListener("change", (e) => {
            if (window.editor) {
                monaco.editor.setTheme(e.target.value);
            }
        });
    }

    // Loading overlay controls
    function showLoading(message = "Processing...") {
        elements.loadingText.textContent = message;
        elements.loadingOverlay.classList.remove("hidden");
        elements.loadingOverlay.classList.add("flex");
    }

    function hideLoading() {
        elements.loadingOverlay.classList.add("hidden");
        elements.loadingOverlay.classList.remove("flex");
    }

    // Submit Code Review
    elements.btnSubmitReview.addEventListener("click", async () => {
        const code = window.editor ? window.editor.getValue().trim() : "";
        if (!code) {
            alert("Please paste or upload some code first.");
            return;
        }

        showLoading("Analyzing your code...");
        elements.reviewOutputContainer.classList.add("hidden");
        elements.welcomeContainer.classList.add("hidden");

        try {
            const response = await apiFetch("/api/review/code", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    code: code,
                    language: state.language,
                    model_provider: state.modelProvider,
                    review_mode: state.reviewMode || "single"
                })
            });

            const data = await response.json();
            if (response.ok && data.success) {
                renderReviewResults(data);
            } else {
                alert(`Error: ${data.detail || data.error || 'Failed to review code'}`);
            }
        } catch (error) {
            console.error("Review request failed:", error);
            alert("Network error. Please make sure the FastAPI server is running.");
        } finally {
            hideLoading();
        }
    });

    // Submit Code Rewrite
    elements.btnSubmitRewrite.addEventListener("click", async () => {
        const code = window.editor ? window.editor.getValue().trim() : "";
        const instructions = elements.rewriteInstructions.value.trim();
        
        if (!code) {
            alert("Please paste or upload some code first.");
            return;
        }
        if (!instructions) {
            alert("Please provide refactoring instructions.");
            return;
        }

        showLoading("Refactoring code...");
        elements.rewriteOutputContainer.classList.add("hidden");
        elements.welcomeContainer.classList.add("hidden");

        try {
            const response = await apiFetch("/api/rewrite/code", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    code: code,
                    language: state.language,
                    instructions: instructions,
                    model_provider: state.modelProvider
                })
            });

            const data = await response.json();
            if (response.ok && data.success) {
                renderRewriteResults(data);
            } else {
                alert(`Error: ${data.detail || data.error || 'Failed to refactor code'}`);
            }
        } catch (error) {
            console.error("Rewrite request failed:", error);
            alert("Network error. Please make sure the FastAPI server is running.");
        } finally {
            hideLoading();
        }
    });

    // Render Code Review
    function renderReviewResults(data) {
        state.reviewResults = data;
        elements.reviewScore.textContent = data.score !== null ? `${data.score}/100` : "N/A";
        
        // Color code review score
        elements.reviewScore.className = "text-3xl font-bold ";
        if (data.score >= 80) {
            elements.reviewScore.classList.add("text-emerald-400");
        } else if (data.score >= 60) {
            elements.reviewScore.classList.add("text-amber-400");
        } else {
            elements.reviewScore.classList.add("text-rose-400");
        }

        // Render summary Markdown
        elements.reviewSummary.innerHTML = marked.parse(data.summary || "");

        // Render detailed issues
        elements.reviewIssuesList.innerHTML = "";
        if (!data.issues || data.issues.length === 0) {
            elements.reviewIssuesList.innerHTML = `
                <div class="text-slate-400 text-sm italic py-4 text-center">
                    No issues found! Your code looks clean.
                </div>
            `;
        } else {
            data.issues.forEach(issue => {
                const item = document.createElement("div");
                item.className = "p-4 rounded-lg bg-slate-800/40 border border-slate-700/60 flex flex-col gap-2";
                
                const severityColors = {
                    info: "bg-blue-500/10 text-blue-400 border-blue-500/20",
                    warning: "bg-amber-500/10 text-amber-400 border-amber-500/20",
                    error: "bg-rose-500/10 text-rose-400 border-rose-500/20"
                };

                const severityBadge = severityColors[issue.severity.toLowerCase()] || "bg-slate-500/10 text-slate-400 border-slate-500/20";
                
                const agentBadge = issue.agent ? `
                    <span class="px-2 py-0.5 rounded text-[10px] font-bold uppercase border border-indigo-500/20 bg-indigo-500/10 text-indigo-300">
                        Agent: ${issue.agent}
                    </span>
                ` : "";

                item.innerHTML = `
                    <div class="flex items-center justify-between gap-2">
                        <div class="flex items-center gap-2 flex-wrap">
                            <span class="px-2 py-0.5 rounded text-xs font-semibold uppercase border ${severityBadge}">
                                ${issue.severity}
                            </span>
                            <span class="text-xs text-slate-400 uppercase font-medium tracking-wide">
                                ${issue.category}
                            </span>
                            ${agentBadge}
                        </div>
                        ${issue.line ? `<span class="text-xs text-indigo-400 font-mono">Line ${issue.line}</span>` : ""}
                    </div>
                    <p class="text-slate-200 text-sm mt-1">${issue.message}</p>
                    ${issue.suggestion ? `
                        <div class="mt-2 bg-slate-950/60 p-3 rounded border border-slate-800">
                            <div class="text-xs text-slate-500 mb-1 font-semibold">Suggested Fix:</div>
                            <pre class="text-xs text-indigo-300 overflow-x-auto whitespace-pre-wrap"><code class="hljs">${escapeHtml(issue.suggestion)}</code></pre>
                        </div>
                    ` : ""}
                `;
                elements.reviewIssuesList.appendChild(item);
            });
        }

        elements.reviewOutputContainer.classList.remove("hidden");
    }

    // Render Rewrite results
    function renderRewriteResults(data) {
        state.rewriteResults = data;
        
        // Render explanation
        elements.rewriteExplanation.innerHTML = marked.parse(data.explanation || "");

        // Generate unified diff patch format
        const originalCode = window.editor ? window.editor.getValue() : "";
        const rewrittenCode = data.rewritten_code;
        const filename = "code." + (
            state.language === "python" ? "py" : 
            state.language === "javascript" ? "js" : 
            state.language === "typescript" ? "ts" : 
            state.language === "java" ? "java" : 
            state.language === "cpp" ? "cpp" : "txt"
        );

        const diffString = Diff.createTwoFilesPatch(
            "Original",
            "Refactored",
            originalCode,
            rewrittenCode,
            filename,
            filename,
            { context: 3 }
        );

        // Render side-by-side comparison using diff2html
        elements.diffOutputContainer.innerHTML = "";
        const diff2htmlUi = new Diff2HtmlUI(elements.diffOutputContainer, diffString, {
            drawFileList: false,
            matching: 'lines',
            outputFormat: 'side-by-side',
            highlight: true,
            synchronizedScroll: true
        });
        
        diff2htmlUi.draw();
        diff2htmlUi.highlightCode();

        elements.rewriteOutputContainer.classList.remove("hidden");
    }

    // Dashboard Drag-and-Drop Event Bindings
    if (elements.dashboardZipCard) {
        elements.dashboardZipCard.addEventListener("click", () => {
            elements.zipFileInput.click();
        });

        elements.dashboardZipCard.addEventListener("dragover", (e) => {
            e.preventDefault();
            elements.dashboardZipCard.classList.add("dragover");
        });

        elements.dashboardZipCard.addEventListener("dragleave", () => {
            elements.dashboardZipCard.classList.remove("dragover");
        });

        elements.dashboardZipCard.addEventListener("drop", (e) => {
            e.preventDefault();
            elements.dashboardZipCard.classList.remove("dragover");
            const file = e.dataTransfer.files[0];
            if (file) {
                if (file.name.endsWith(".zip")) {
                    uploadZipFile(file);
                } else {
                    alert("Please drop a valid ZIP project file.");
                }
            }
        });
    }

    elements.zipFileInput.addEventListener("change", (e) => {
        const file = e.target.files[0];
        if (file) uploadZipFile(file);
    });

    if (elements.btnImportGithub) {
        elements.btnImportGithub.addEventListener("click", () => {
            importGithubRepo();
        });
    }

    // Import GitHub Repository
    async function importGithubRepo() {
        const githubUrl = elements.githubUrlInput.value.trim();
        const branch = elements.githubBranchInput.value.trim();
        
        if (!githubUrl) {
            alert("Please enter a GitHub repository URL.");
            return;
        }

        showLoading("Importing & Auditing GitHub Repository...");
        elements.dashboardOutputContainer.classList.add("hidden");
        
        try {
            const response = await apiFetch("/api/upload/github", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    github_url: githubUrl,
                    branch: branch || null
                })
            });

            const data = await response.json();
            if (response.ok && data.success) {
                state.dashboardResults = data;
                state.workspacePath = data.workspace_path;
                
                // Show Explorer toggle button and sidebar
                elements.btnToggleSidebar.classList.remove("hidden");
                elements.fileExplorerSidebar.classList.remove("hidden");
                renderFileTree(data.folder_structure);
                
                renderDashboard(data);
            } else {
                alert(`Error: ${data.detail || data.error || 'Failed to import GitHub repository'}`);
            }
        } catch (error) {
            console.error("GitHub import request failed:", error);
            alert("Network error occurred during repository import.");
        } finally {
            hideLoading();
        }
    }

    // Upload ZIP File
    async function uploadZipFile(file) {
        showLoading("Extracting & Auditing Project Code...");
        elements.dashboardOutputContainer.classList.add("hidden");
        
        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await apiFetch("/api/upload/zip", {
                method: "POST",
                body: formData
            });

            const data = await response.json();
            if (response.ok && data.success) {
                state.dashboardResults = data;
                state.workspacePath = data.workspace_path;
                
                // Show Explorer toggle button and sidebar
                elements.btnToggleSidebar.classList.remove("hidden");
                elements.fileExplorerSidebar.classList.remove("hidden");
                renderFileTree(data.folder_structure);
                
                renderDashboard(data);
            } else {
                alert(`Error: ${data.detail || data.error || 'Failed to analyze ZIP archive'}`);
            }
        } catch (error) {
            console.error("ZIP upload request failed:", error);
            alert("Network error occurred during project scan.");
        } finally {
            hideLoading();
        }
    }

    // Chart instances tracking
    let severityChart = null;
    let languagesChart = null;

    // Render Dashboard Charts
    function renderDashboard(data) {
        elements.scoreProject.textContent = `${data.scores.project}%`;
        elements.scoreSecurity.textContent = `${data.scores.security}%`;
        elements.scorePerformance.textContent = `${data.scores.performance}%`;
        elements.scoreMaintainability.textContent = `${data.scores.maintainability}%`;

        elements.statFiles.textContent = data.total_files;
        elements.statLines.textContent = data.total_lines.toLocaleString();

        const severityCounts = { critical: 0, high: 0, medium: 0, low: 0 };
        if (data.findings) {
            data.findings.forEach(f => {
                const sev = f.severity.toLowerCase();
                if (sev === "error" || sev === "critical") severityCounts.critical++;
                else if (sev === "warning" || sev === "high") severityCounts.high++;
                else if (sev === "info" || sev === "medium") severityCounts.medium++;
                else severityCounts.low++;
            });
        }

        // Draw Severity Doughnut Chart
        const ctxSeverity = document.getElementById("chart-severity").getContext("2d");
        if (severityChart) severityChart.destroy();
        
        severityChart = new Chart(ctxSeverity, {
            type: "doughnut",
            data: {
                labels: ["Critical", "High", "Medium", "Low"],
                datasets: [{
                    data: [severityCounts.critical, severityCounts.high, severityCounts.medium, severityCounts.low],
                    backgroundColor: ["#f87171", "#fbbf24", "#60a5fa", "#34d399"],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "right",
                        labels: { color: "#94a3b8", font: { family: "Inter", size: 10 } }
                    }
                },
                cutout: "70%"
            }
        });

        // Draw Language Distribution Chart
        const langLabels = Object.keys(data.languages);
        const langData = Object.values(data.languages);

        const ctxLanguages = document.getElementById("chart-languages").getContext("2d");
        if (languagesChart) languagesChart.destroy();

        languagesChart = new Chart(ctxLanguages, {
            type: "bar",
            data: {
                labels: langLabels,
                datasets: [{
                    label: "File Count",
                    data: langData,
                    backgroundColor: "rgba(99, 102, 241, 0.7)",
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: "y",
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { color: "rgba(255, 255, 255, 0.05)" },
                        ticks: { color: "#64748b", font: { size: 9 } }
                    },
                    y: {
                        grid: { display: false },
                        ticks: { color: "#94a3b8", font: { size: 9 } }
                    }
                }
            }
        });

        elements.welcomeContainer.classList.add("hidden");
        elements.dashboardOutputContainer.classList.remove("hidden");
    }

    // Toggle Chat Drawer
    elements.chatToggleBtn.addEventListener("click", () => {
        elements.chatDrawer.classList.toggle("hidden");
        elements.chatMessagesThread.scrollTop = elements.chatMessagesThread.scrollHeight;
    });

    elements.chatCloseBtn.addEventListener("click", () => {
        elements.chatDrawer.classList.add("hidden");
    });

    // Chat Message Submission Handler
    elements.chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const userPrompt = elements.chatInput.value.trim();
        if (!userPrompt) return;

        appendChatMessage("user", userPrompt);
        elements.chatInput.value = "";
        
        const typingIndicator = showTypingIndicator();

        const codeContext = window.editor ? window.editor.getValue().trim() : "";
        let reviewReportContext = "";
        if (state.reviewResults) {
            reviewReportContext = JSON.stringify(state.reviewResults.issues);
        }
        let rewrittenCodeContext = "";
        if (state.rewriteResults) {
            rewrittenCodeContext = state.rewriteResults.rewritten_code;
        }

        try {
            const response = await apiFetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    messages: state.chatHistory,
                    code: codeContext || null,
                    review_report: reviewReportContext || null,
                    rewritten_code: rewrittenCodeContext || null,
                    model_provider: state.modelProvider,
                    workspace_path: state.workspacePath || null
                })
            });

            const data = await response.json();
            typingIndicator.remove();

            if (response.ok && data.success) {
                appendChatMessage("assistant", data.message);
            } else {
                appendChatMessage("assistant", `Error: ${data.detail || data.error || 'Failed to generate response.'}`);
            }
        } catch (error) {
            typingIndicator.remove();
            console.error("Chat request failed:", error);
            appendChatMessage("assistant", "Sorry, an unexpected network connection error occurred.");
        }
    });

    // Append Chat Message Helper
    function appendChatMessage(role, content) {
        state.chatHistory.push({ role, content });

        const messageWrapper = document.createElement("div");
        
        if (role === "user") {
            messageWrapper.className = "flex justify-end gap-2.5 max-w-[85%] ml-auto";
            messageWrapper.innerHTML = `
                <div class="p-3 rounded-2xl chat-user-bubble text-xs leading-relaxed shadow-sm">
                    ${escapeHtml(content)}
                </div>
            `;
        } else {
            messageWrapper.className = "flex gap-2.5 max-w-[85%]";
            messageWrapper.innerHTML = `
                <div class="h-7 w-7 rounded-full bg-indigo-500/10 text-indigo-400 flex items-center justify-center flex-shrink-0">
                    <i class="fas fa-robot text-xs"></i>
                </div>
                <div class="p-3 rounded-2xl chat-assistant-bubble markdown-body text-xs leading-relaxed shadow-sm">
                    ${marked.parse(content)}
                </div>
            `;
        }

        elements.chatMessagesThread.appendChild(messageWrapper);
        elements.chatMessagesThread.scrollTop = elements.chatMessagesThread.scrollHeight;
        
        // Code block highlighting
        messageWrapper.querySelectorAll("pre code").forEach((block) => {
            hljs.highlightElement(block);
        });
    }

    // Show Chat Loading/Typing Indicator
    function showTypingIndicator() {
        const indicator = document.createElement("div");
        indicator.className = "flex gap-2.5 max-w-[85%]";
        indicator.innerHTML = `
            <div class="h-7 w-7 rounded-full bg-indigo-500/10 text-indigo-400 flex items-center justify-center flex-shrink-0">
                <i class="fas fa-robot text-xs"></i>
            </div>
            <div class="p-3 rounded-2xl chat-assistant-bubble text-xs text-slate-500 flex items-center gap-1">
                <span class="animate-bounce font-bold">.</span>
                <span class="animate-bounce font-bold" style="animation-delay: 0.2s">.</span>
                <span class="animate-bounce font-bold" style="animation-delay: 0.4s">.</span>
            </div>
        `;
        elements.chatMessagesThread.appendChild(indicator);
        elements.chatMessagesThread.scrollTop = elements.chatMessagesThread.scrollHeight;
        return indicator;
    }

    // Copy to clipboard helper
    elements.btnCopyRewrite.addEventListener("click", () => {
        if (!state.rewriteResults || !state.rewriteResults.rewritten_code) return;
        
        navigator.clipboard.writeText(state.rewriteResults.rewritten_code)
            .then(() => {
                const originalText = elements.btnCopyRewrite.innerHTML;
                elements.btnCopyRewrite.innerHTML = `<i class="fas fa-check mr-2"></i> Copied!`;
                setTimeout(() => {
                    elements.btnCopyRewrite.innerHTML = originalText;
                }, 2000);
            })
            .catch(err => {
                console.error("Could not copy code: ", err);
            });
    });

    // Helper to escape HTML tags to display raw code safely
    function escapeHtml(text) {
        if (!text) return "";
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Video Drag-and-Drop Event Bindings
    if (elements.videoUploadContainer) {
        elements.videoUploadContainer.addEventListener("click", () => {
            elements.videoFileInput.click();
        });
        elements.videoFileInput.addEventListener("change", (e) => {
            const file = e.target.files[0];
            if (file) uploadVideoFile(file);
        });
        elements.videoUploadContainer.addEventListener("dragover", (e) => {
            e.preventDefault();
            elements.videoUploadContainer.classList.add("dragover");
        });
        elements.videoUploadContainer.addEventListener("dragleave", () => {
            elements.videoUploadContainer.classList.remove("dragover");
        });
        elements.videoUploadContainer.addEventListener("drop", (e) => {
            e.preventDefault();
            elements.videoUploadContainer.classList.remove("dragover");
            const file = e.dataTransfer.files[0];
            if (file) {
                const ext = file.name.split(".").pop().toLowerCase();
                if (["mp4", "mov", "webm"].includes(ext)) {
                    uploadVideoFile(file);
                } else {
                    alert("Please drop a valid video file (.mp4, .mov, .webm).");
                }
            }
        });
    }

    async function uploadVideoFile(file) {
        showLoading("Extracting keyframes & auditing video...");
        elements.videoOutputContainer.classList.add("hidden");
        
        const formData = new FormData();
        formData.append("file", file);
        formData.append("interval_sec", 1.0);

        try {
            const response = await apiFetch("/api/video/review", {
                method: "POST",
                body: formData
            });

            const data = await response.json();
            if (response.ok && data.success) {
                state.videoResults = data;
                renderVideoReview(data);
            } else {
                alert(`Error: ${data.detail || data.error || 'Failed to analyze video recording'}`);
            }
        } catch (error) {
            console.error("Video upload failed:", error);
            alert("Network error occurred during video visual scan.");
        } finally {
            hideLoading();
        }
    }

    function renderVideoReview(data) {
        // Render UI Problems
        elements.videoUiList.innerHTML = "";
        if (!data.ui_problems || data.ui_problems.length === 0) {
            elements.videoUiList.innerHTML = `<div class="text-slate-400 text-xs italic py-2 text-center">No UI issues identified.</div>`;
        } else {
            data.ui_problems.forEach(issue => {
                elements.videoUiList.appendChild(createVisualIssueCard(issue));
            });
        }

        // Render UX Problems
        elements.videoUxList.innerHTML = "";
        if (!data.ux_problems || data.ux_problems.length === 0) {
            elements.videoUxList.innerHTML = `<div class="text-slate-400 text-xs italic py-2 text-center">No UX issues identified.</div>`;
        } else {
            data.ux_problems.forEach(issue => {
                elements.videoUxList.appendChild(createVisualIssueCard(issue));
            });
        }

        // Render Performance Issues
        elements.videoPerfList.innerHTML = "";
        if (!data.performance_issues || data.performance_issues.length === 0) {
            elements.videoPerfList.innerHTML = `<div class="text-slate-400 text-xs italic py-2 text-center">No performance bottlenecks identified.</div>`;
        } else {
            data.performance_issues.forEach(issue => {
                elements.videoPerfList.appendChild(createVisualIssueCard(issue));
            });
        }

        // Render Accessibility Issues
        elements.videoAccessList.innerHTML = "";
        if (!data.accessibility_issues || data.accessibility_issues.length === 0) {
            elements.videoAccessList.innerHTML = `<div class="text-slate-400 text-xs italic py-2 text-center">No accessibility issues identified.</div>`;
        } else {
            data.accessibility_issues.forEach(issue => {
                elements.videoAccessList.appendChild(createVisualIssueCard(issue));
            });
        }

        elements.welcomeContainer.classList.add("hidden");
        elements.videoOutputContainer.classList.remove("hidden");
    }

    function createVisualIssueCard(issue) {
        const item = document.createElement("div");
        item.className = "p-4 rounded-lg bg-slate-800/40 border border-slate-700/60 flex flex-col gap-2";
        
        const severityColors = {
            critical: "bg-rose-500/10 text-rose-400 border-rose-500/20",
            high: "bg-amber-500/10 text-amber-400 border-amber-500/20",
            medium: "bg-blue-500/10 text-blue-400 border-blue-500/20",
            low: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
        };
        const severityBadge = severityColors[issue.severity.toLowerCase()] || "bg-slate-500/10 text-slate-400 border-slate-500/20";
        
        item.innerHTML = `
            <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="flex items-center gap-2">
                    <span class="px-2 py-0.5 rounded text-[10px] font-semibold uppercase border ${severityBadge}">
                        ${issue.severity}
                    </span>
                    <span class="text-[10px] text-slate-400 font-mono">Timestamp: ${issue.timestamp.toFixed(1)}s</span>
                </div>
            </div>
            <p class="text-slate-200 text-xs mt-1 leading-relaxed">${escapeHtml(issue.message)}</p>
            ${issue.recommendation ? `
                <div class="mt-2 bg-slate-950/60 p-2.5 rounded border border-slate-800">
                    <div class="text-[10px] text-slate-500 mb-1 font-semibold">Recommendation:</div>
                    <p class="text-xs text-indigo-300 leading-relaxed font-sans">${escapeHtml(issue.recommendation)}</p>
                </div>
            ` : ""}
        `;
        return item;
    }

    // RAG Workspace Indexing
    if (elements.btnRagIndex) {
        elements.btnRagIndex.addEventListener("click", async () => {
            showLoading("Indexing project files for semantic search...");
            try {
                const response = await apiFetch("/api/rag/index", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: state.workspacePath || "." })
                });
                const data = await response.json();
                if (response.ok && data.success) {
                    elements.ragIndexStatus.innerHTML = `
                        <span class="text-emerald-400 font-semibold"><i class="fas fa-check-circle mr-1"></i> Indexed:</span> 
                        ${data.total_files} files, ${data.total_chunks} chunks.
                    `;
                    elements.ragIndexStatus.className = "text-xs text-slate-300 font-medium";
                } else {
                    elements.ragIndexStatus.textContent = `Indexing failed: ${data.detail || data.error || 'Unknown error'}`;
                    elements.ragIndexStatus.className = "text-xs text-rose-400 font-medium";
                }
            } catch (error) {
                console.error("RAG indexing failed:", error);
                alert("Failed to reach RAG indexing service.");
            } finally {
                hideLoading();
            }
        });
    }

    // RAG Codebase Query/Search
    if (elements.btnRagSearch) {
        const runSearch = async () => {
            const queryText = elements.ragSearchInput.value.trim();
            if (!queryText) {
                alert("Please enter a question or query term.");
                return;
            }

            elements.ragSearchThread.innerHTML = `
                <div class="text-slate-400 italic text-center py-4 flex items-center justify-center gap-2">
                    <div class="h-4 w-4 border-2 border-indigo-500 border-t-transparent animate-spin rounded-full"></div>
                    <span>Searching codebase vectors...</span>
                </div>
            `;

            try {
                const response = await apiFetch("/api/rag/query", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ query: queryText, top_k: 5 })
                });
                const data = await response.json();
                if (response.ok && data.success) {
                    renderRagSearchResults(data);
                } else {
                    elements.ragSearchThread.innerHTML = `
                        <div class="text-rose-400 text-center py-4 font-semibold">
                            Error: ${data.detail || data.error || 'Failed to search workspace'}
                        </div>
                    `;
                }
            } catch (error) {
                console.error("RAG search failed:", error);
                elements.ragSearchThread.innerHTML = `
                    <div class="text-rose-400 text-center py-4 font-semibold">
                        Network connection to search engine failed.
                    </div>
                `;
            }
        };

        elements.btnRagSearch.addEventListener("click", runSearch);
        elements.ragSearchInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                runSearch();
            }
        });
    }

    function renderRagSearchResults(data) {
        elements.ragSearchThread.innerHTML = "";
        
        // Render synthesized answer bubble
        const answerBox = document.createElement("div");
        answerBox.className = "p-4 rounded-xl bg-slate-900/80 border border-slate-800 flex flex-col gap-2";
        answerBox.innerHTML = `
            <div class="text-xs font-bold text-indigo-400 uppercase tracking-wider flex items-center gap-1.5">
                <i class="fas fa-magic"></i><span>AI Companion Response</span>
            </div>
            <div class="markdown-body leading-relaxed mt-1 text-slate-200">
                ${marked.parse(data.answer)}
            </div>
        `;
        elements.ragSearchThread.appendChild(answerBox);

        // Code block highlighting for the answer
        answerBox.querySelectorAll("pre code").forEach((block) => {
            hljs.highlightElement(block);
        });

        // Render matching code chunks
        if (data.retrieved_chunks && data.retrieved_chunks.length > 0) {
            const sourcesHeader = document.createElement("div");
            sourcesHeader.className = "text-[10px] text-slate-500 font-bold uppercase tracking-wider mt-3 mb-1 px-1";
            sourcesHeader.textContent = `Retrieved Source Contexts (${data.retrieved_chunks.length})`;
            elements.ragSearchThread.appendChild(sourcesHeader);

            data.retrieved_chunks.forEach((chunk, index) => {
                const chunkBox = document.createElement("div");
                chunkBox.className = "p-3 rounded-lg bg-slate-950/60 border border-slate-900 flex flex-col gap-1.5";
                chunkBox.innerHTML = `
                    <div class="flex items-center justify-between text-[9px] text-slate-500 font-semibold">
                        <span>#${index + 1} - ${escapeHtml(chunk.file_path)} (Lines ${chunk.start_line}-${chunk.end_line})</span>
                        <span>Score: ${chunk.score.toFixed(3)}</span>
                    </div>
                    <pre class="text-[10px] text-indigo-300/90 overflow-x-auto whitespace-pre-wrap"><code class="hljs">${escapeHtml(chunk.content)}</code></pre>
                `;
                elements.ragSearchThread.appendChild(chunkBox);
            });
        }
    }

    elements.tabRepoBtn.addEventListener("click", () => setTab("repo"));

    // Repo Workspace Indexing
    if (elements.btnRepoIndex) {
        elements.btnRepoIndex.addEventListener("click", async () => {
            showLoading("Parsing definitions and building codebase dependency graph...");
            try {
                const response = await apiFetch("/api/repo/index", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: state.workspacePath || "." })
                });
                const data = await response.json();
                if (response.ok && data.success) {
                    state.repoGraph = data.dependency_graph;
                    
                    // Update index status text
                    elements.repoIndexStatus.innerHTML = `
                        <span class="text-emerald-400 font-semibold"><i class="fas fa-check-circle mr-1"></i> Indexed:</span> 
                        ${data.total_files} files mapped.
                    `;
                    elements.repoIndexStatus.className = "text-xs text-slate-300 font-medium";

                    // Populate select dropdown
                    elements.repoFileSelect.innerHTML = '<option value="">-- Select File --</option>';
                    const files = Object.keys(data.dependency_graph).sort();
                    if (files.length > 0) {
                        files.forEach(file => {
                            const opt = document.createElement("option");
                            opt.value = file;
                            opt.textContent = file;
                            elements.repoFileSelect.appendChild(opt);
                        });
                        elements.repoFileSelect.value = "";
                        elements.repoFileDeps.innerHTML = `<div class="text-slate-500 italic text-center py-4">Select a file from the dropdown above to map its import links.</div>`;
                    } else {
                        elements.repoFileSelect.innerHTML = '<option value="">-- No files found --</option>';
                        elements.repoFileDeps.innerHTML = `<div class="text-slate-500 italic text-center py-4">No code files detected.</div>`;
                    }
                } else {
                    elements.repoIndexStatus.textContent = `Indexing failed: ${data.detail || data.error || 'Unknown error'}`;
                    elements.repoIndexStatus.className = "text-xs text-rose-400 font-medium";
                }
            } catch (error) {
                console.error("Repo indexing failed:", error);
                alert("Failed to reach codebase understanding service.");
            } finally {
                hideLoading();
            }
        });
    }

    if (elements.repoFileSelect) {
        elements.repoFileSelect.addEventListener("change", (e) => {
            updateRepoFileDetails(e.target.value);
        });
    }

    function updateRepoFileDetails(selectedFile) {
        if (!selectedFile || !state.repoGraph) {
            elements.repoFileDeps.innerHTML = `<div class="text-slate-500 italic text-center py-4">Select a file from the list above to view dependencies.</div>`;
            return;
        }

        const outgoing = state.repoGraph[selectedFile] || [];
        const incoming = [];
        for (const [file, deps] of Object.entries(state.repoGraph)) {
            if (deps.includes(selectedFile)) {
                incoming.push(file);
            }
        }

        elements.repoFileDeps.innerHTML = `
            <div class="flex flex-col gap-3">
                <div class="p-3 bg-slate-900/40 rounded-xl border border-slate-800 flex flex-col gap-2">
                    <div class="text-[10px] text-indigo-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                        <i class="fas fa-sign-out-alt"></i><span>Outgoing Dependencies (${outgoing.length})</span>
                    </div>
                    <p class="text-[10px] text-slate-500 font-medium">Modules that this file imports directly</p>
                    ${outgoing.length > 0 ? `
                        <ul class="list-disc pl-4 space-y-1 mt-1 text-[11px] text-slate-300">
                            ${outgoing.map(file => `
                                <li>
                                    <span class="hover:text-indigo-400 cursor-pointer text-slate-300 transition-colors font-mono break-all" onclick="window.selectRepoExplorerFile('${file}')">
                                        ${escapeHtml(file)}
                                    </span>
                                </li>
                            `).join("")}
                        </ul>
                    ` : `<span class="text-[11px] text-slate-500 italic mt-1 font-medium">No local outgoing dependencies.</span>`}
                </div>

                <div class="p-3 bg-slate-900/40 rounded-xl border border-slate-800 flex flex-col gap-2">
                    <div class="text-[10px] text-indigo-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                        <i class="fas fa-sign-in-alt"></i><span>Incoming Dependencies (${incoming.length})</span>
                    </div>
                    <p class="text-[10px] text-slate-500 font-medium">Modules that import this file directly</p>
                    ${incoming.length > 0 ? `
                        <ul class="list-disc pl-4 space-y-1 mt-1 text-[11px] text-slate-300">
                            ${incoming.map(file => `
                                <li>
                                    <span class="hover:text-indigo-400 cursor-pointer text-slate-300 transition-colors font-mono break-all" onclick="window.selectRepoExplorerFile('${file}')">
                                        ${escapeHtml(file)}
                                    </span>
                                </li>
                            `).join("")}
                        </ul>
                    ` : `<span class="text-[11px] text-slate-500 italic mt-1 font-medium">No local incoming dependencies.</span>`}
                </div>
            </div>
        `;
    }

    window.selectRepoExplorerFile = (file) => {
        if (elements.repoFileSelect) {
            elements.repoFileSelect.value = file;
            updateRepoFileDetails(file);
        }
    };

    // Repo Codebase Search/Query
    if (elements.btnRepoSearch) {
        const runRepoSearch = async () => {
            const queryText = elements.repoSearchInput.value.trim();
            if (!queryText) {
                alert("Please enter an architectural question or concept query.");
                return;
            }

            showLoading("Analyzing codebase structure & dependencies...");
            try {
                const response = await apiFetch("/api/repo/query", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ query: queryText, top_k: 3 })
                });
                const data = await response.json();
                if (response.ok && data.success) {
                    state.repoResults = data;
                    renderRepoSearchResults(data);
                    
                    // Show output container in right pane
                    elements.welcomeContainer.classList.add("hidden");
                    elements.repoOutputContainer.classList.remove("hidden");
                } else {
                    alert(`Search failed: ${data.detail || data.error || 'Unknown error'}`);
                }
            } catch (error) {
                console.error("Repo search failed:", error);
                alert("Failed to reach codebase query service.");
            } finally {
                hideLoading();
            }
        };

        elements.btnRepoSearch.addEventListener("click", runRepoSearch);
        elements.repoSearchInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                runRepoSearch();
            }
        });
    }

    function renderRepoSearchResults(data) {
        // 1. Render LLM Synthesized Answer
        elements.repoExplanation.innerHTML = marked.parse(data.answer);
        
        // Code block highlighting
        elements.repoExplanation.querySelectorAll("pre code").forEach((block) => {
            hljs.highlightElement(block);
        });

        // 2. Render Retrieved Dependency Subgraph
        elements.repoSubgraphViewer.innerHTML = "";
        
        if (data.retrieved_files && data.retrieved_files.length > 0) {
            data.retrieved_files.forEach((file, index) => {
                const localDeps = data.dependency_subgraph[file] || [];
                
                const card = document.createElement("div");
                card.className = "p-3 rounded-xl bg-slate-900/60 border border-slate-800 flex flex-col gap-2 transition-all hover:border-indigo-500/30";
                
                card.innerHTML = `
                    <div class="flex items-center justify-between">
                        <div class="flex items-center gap-2 min-w-0">
                            <span class="h-5 w-5 rounded bg-indigo-500/10 text-indigo-400 flex items-center justify-center text-[10px] font-bold">
                                ${index + 1}
                            </span>
                            <span class="text-xs font-bold text-slate-200 font-mono truncate cursor-pointer hover:text-indigo-400 transition-colors" onclick="window.selectRepoExplorerFile('${file}')">
                                ${escapeHtml(file)}
                            </span>
                        </div>
                        <span class="text-[9px] px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 font-semibold border border-indigo-500/25">
                            Direct Match
                        </span>
                    </div>
                    <div class="text-[10px] text-slate-500 pl-7">
                        Imports in Subgraph:
                        ${localDeps.length > 0 ? `
                            <div class="flex flex-wrap gap-1.5 mt-1.5">
                                ${localDeps.map(dep => `
                                    <span class="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-750 text-[9px] text-slate-300 font-mono border border-slate-700/80 cursor-pointer hover:text-indigo-400 transition-all" onclick="window.selectRepoExplorerFile('${dep}')">
                                        ${escapeHtml(dep)}
                                    </span>
                                `).join("")}
                            </div>
                        ` : `
                            <span class="text-[9px] text-slate-650 italic block mt-0.5">None inside subgraph</span>
                        `}
                    </div>
                `;
                
                elements.repoSubgraphViewer.appendChild(card);
            });

            // Also render other nodes in the expanded subgraph
            const retrievedSet = new Set(data.retrieved_files);
            Object.keys(data.dependency_subgraph).forEach(file => {
                if (!retrievedSet.has(file)) {
                    const localDeps = data.dependency_subgraph[file] || [];
                    
                    const card = document.createElement("div");
                    card.className = "p-3 rounded-xl bg-slate-900/30 border border-slate-800/60 flex flex-col gap-2 transition-all hover:border-indigo-500/20";
                    
                    card.innerHTML = `
                        <div class="flex items-center justify-between">
                            <div class="flex items-center gap-2 min-w-0">
                                <span class="h-5 w-5 rounded bg-slate-800 text-slate-500 flex items-center justify-center text-[10px] font-bold">
                                    +
                                </span>
                                <span class="text-xs font-semibold text-slate-400 font-mono truncate cursor-pointer hover:text-indigo-400 transition-colors" onclick="window.selectRepoExplorerFile('${file}')">
                                    ${escapeHtml(file)}
                                </span>
                            </div>
                            <span class="text-[9px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-500 font-medium border border-slate-700/50">
                                Context Neighbor
                            </span>
                        </div>
                        <div class="text-[10px] text-slate-500 pl-7">
                            Imports in Subgraph:
                            ${localDeps.length > 0 ? `
                                <div class="flex flex-wrap gap-1.5 mt-1.5">
                                    ${localDeps.map(dep => `
                                        <span class="px-2 py-0.5 rounded bg-slate-850 hover:bg-slate-800 text-[9px] text-slate-400 font-mono border border-slate-750 cursor-pointer hover:text-indigo-400 transition-all" onclick="window.selectRepoExplorerFile('${dep}')">
                                            ${escapeHtml(dep)}
                                        </span>
                                    `).join("")}
                                </div>
                            ` : `
                                <span class="text-[9px] text-slate-650 italic block mt-0.5">None inside subgraph</span>
                            `}
                        </div>
                    `;
                    
                    elements.repoSubgraphViewer.appendChild(card);
                }
            });
        } else {
            elements.repoSubgraphViewer.innerHTML = `<div class="text-slate-500 italic text-center py-4">No matching subgraph context retrieved.</div>`;
        }
    }

    // Report Exports
    function getSeverityCounts() {
        const counts = { critical: 0, high: 0, medium: 0, low: 0 };
        
        if (state.reviewResults && state.reviewResults.issues) {
            state.reviewResults.issues.forEach(i => {
                const sev = i.severity.toLowerCase();
                if (sev === "error" || sev === "critical") counts.critical++;
                else if (sev === "warning" || sev === "high") counts.high++;
                else if (sev === "info" || sev === "medium") counts.medium++;
                else counts.low++;
            });
        } else if (state.dashboardResults && state.dashboardResults.findings) {
            state.dashboardResults.findings.forEach(f => {
                const sev = f.severity.toLowerCase();
                if (sev === "error" || sev === "critical") counts.critical++;
                else if (sev === "warning" || sev === "high") counts.high++;
                else if (sev === "info" || sev === "medium") counts.medium++;
                else counts.low++;
            });
        }
        return counts;
    }

    function getProjectMetrics() {
        if (state.dashboardResults && state.dashboardResults.scores) {
            return {
                project_score: state.dashboardResults.scores.project,
                security_score: state.dashboardResults.scores.security,
                performance_score: state.dashboardResults.scores.performance,
                maintainability_score: state.dashboardResults.scores.maintainability,
                total_files: state.dashboardResults.total_files,
                total_lines: state.dashboardResults.total_lines
            };
        }
        
        // Dynamic calculation for single file
        const code = window.editor ? window.editor.getValue() : "";
        const totalLines = code ? code.split("\n").length : 0;
        
        let critical = 0, high = 0, medium = 0, low = 0;
        if (state.reviewResults && state.reviewResults.issues) {
            state.reviewResults.issues.forEach(i => {
                const sev = i.severity.toLowerCase();
                if (sev === "error" || sev === "critical") critical++;
                else if (sev === "warning" || sev === "high") high++;
                else if (sev === "info" || sev === "medium") medium++;
                else low++;
            });
        }
        
        const score = state.reviewResults ? state.reviewResults.score : 80;
        return {
            project_score: score || 80,
            security_score: Math.max(30, 100 - (critical * 15 + high * 8)),
            performance_score: Math.max(30, 100 - (high * 10 + medium * 5)),
            maintainability_score: Math.max(30, 100 - (medium * 8 + low * 3)),
            total_files: 1,
            total_lines: totalLines
        };
    }

    async function triggerReportExport(format) {
        const reviewActive = !!state.reviewResults;
        const dashboardActive = !!state.dashboardResults;
        
        if (!reviewActive && !dashboardActive) {
            alert("Please complete a code review or project dashboard scan before exporting a report.");
            return;
        }

        showLoading(`Generating professional ${format.toUpperCase()} report...`);

        let executiveSummary = "";
        let findings = [];
        let recommendations = [];
        const rewrittenCodeSamples = {};

        if (reviewActive) {
            executiveSummary = state.reviewResults.summary || "Automated code review diagnostics report.";
            findings = state.reviewResults.issues.map(i => `[Line ${i.line || 'N/A'}] ${i.message}`);
            recommendations = state.reviewResults.issues.map(i => i.suggestion).filter(Boolean);
            
            if (state.rewriteResults && state.rewriteResults.rewritten_code) {
                rewrittenCodeSamples["refactored_code.txt"] = state.rewriteResults.rewritten_code;
            }
        } else {
            executiveSummary = `Project Static Code Audit. Scanned ${state.dashboardResults.total_files} files with score of ${state.dashboardResults.scores.project}%.`;
            findings = state.dashboardResults.findings.map(f => `[${f.file}:${f.line}] ${f.message}`);
            recommendations = state.dashboardResults.findings.map(f => f.recommendation).filter(Boolean);
        }

        const payload = {
            executive_summary: executiveSummary,
            findings: findings.slice(0, 50), // Cap for report sizing limits
            severity_counts: getSeverityCounts(),
            recommendations: recommendations.slice(0, 30),
            rewritten_code_samples: rewrittenCodeSamples,
            project_metrics: getProjectMetrics(),
            export_format: format
        };

        try {
            const response = await apiFetch("/api/report/generate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await response.json();
            if (response.ok && data.success) {
                if (format === "pdf") {
                    // Handle PDF Base64 download
                    const byteCharacters = atob(data.pdf_base64);
                    const byteNumbers = new Array(byteCharacters.length);
                    for (let i = 0; i < byteCharacters.length; i++) {
                        byteNumbers[i] = byteCharacters.charCodeAt(i);
                    }
                    const byteArray = new Uint8Array(byteNumbers);
                    const blob = new Blob([byteArray], { type: "application/pdf" });
                    const link = document.createElement("a");
                    link.href = window.URL.createObjectURL(blob);
                    link.download = "code_review_report.pdf";
                    link.click();
                } else {
                    // Handle text based downloads
                    let mimeType = "text/plain";
                    let filename = "report.txt";
                    if (format === "markdown") {
                        mimeType = "text/markdown";
                        filename = "code_review_report.md";
                    } else if (format === "html") {
                        mimeType = "text/html";
                        filename = "code_review_report.html";
                    } else if (format === "json") {
                        mimeType = "application/json";
                        filename = "code_review_report.json";
                    }
                    
                    const blob = new Blob([data.content], { type: mimeType });
                    const link = document.createElement("a");
                    link.href = window.URL.createObjectURL(blob);
                    link.download = filename;
                    link.click();
                }
            } else {
                alert(`Failed to generate report: ${data.detail || data.error || 'Unknown error'}`);
            }
        } catch (error) {
            console.error("Report export failed:", error);
            alert("Network error occurred during report synthesis.");
        } finally {
            hideLoading();
        }
    }

    // Bind exporter events
    if (elements.btnExportPdf) {
        elements.btnExportPdf.addEventListener("click", () => triggerReportExport("pdf"));
        elements.btnExportMd.addEventListener("click", () => triggerReportExport("markdown"));
        elements.btnExportHtml.addEventListener("click", () => triggerReportExport("html"));
        elements.btnExportJson.addEventListener("click", () => triggerReportExport("json"));
    }

    // Toggle sidebar controls
    if (elements.btnToggleSidebar) {
        elements.btnToggleSidebar.addEventListener("click", () => {
            elements.fileExplorerSidebar.classList.toggle("hidden");
        });
    }
    
    if (elements.btnCloseExplorer) {
        elements.btnCloseExplorer.addEventListener("click", () => {
            elements.fileExplorerSidebar.classList.add("hidden");
        });
    }

    // File Tree rendering recursive methods
    function renderFileTree(rootNode) {
        elements.fileTreeContainer.innerHTML = "";
        if (!rootNode) return;
        
        const treeRoot = document.createElement("div");
        treeRoot.className = "flex flex-col gap-1";
        
        // Skip outer redundant root folder if it has children
        if (rootNode.children && rootNode.children.length > 0) {
            rootNode.children.forEach(child => {
                treeRoot.appendChild(createTreeNode(child));
            });
        } else {
            treeRoot.appendChild(createTreeNode(rootNode));
        }
        elements.fileTreeContainer.appendChild(treeRoot);
    }
    
    function createTreeNode(node) {
        const container = document.createElement("div");
        container.className = "tree-node mt-0.5";
        
        const item = document.createElement("div");
        item.className = "tree-item";
        
        const isDir = node.type === "directory";
        const iconClass = isDir ? "fa-folder text-indigo-400" : getFileIcon(node.name);
        
        let caretHtml = "";
        if (isDir) {
            caretHtml = `<i class="fas fa-chevron-right tree-item-caret mr-1"></i>`;
        } else {
            caretHtml = `<span class="w-[14px]"></span>`;
        }
        
        item.innerHTML = `
            ${caretHtml}
            <i class="far ${iconClass} tree-item-icon"></i>
            <span class="truncate" title="${node.name}">${node.name}</span>
        `;
        container.appendChild(item);
        
        if (isDir) {
            const childrenContainer = document.createElement("div");
            childrenContainer.className = "tree-children hidden";
            if (node.children) {
                node.children.forEach(child => {
                    childrenContainer.appendChild(createTreeNode(child));
                });
            }
            container.appendChild(childrenContainer);
            
            item.addEventListener("click", (e) => {
                e.stopPropagation();
                const caret = item.querySelector(".tree-item-caret");
                if (caret) caret.classList.toggle("open");
                childrenContainer.classList.toggle("hidden");
            });
        } else {
            item.addEventListener("click", async (e) => {
                e.stopPropagation();
                document.querySelectorAll(".tree-item").forEach(el => el.classList.remove("active"));
                item.classList.add("active");
                loadFileIntoEditor(node);
            });
        }
        return container;
    }
    
    function getFileIcon(fileName) {
        const ext = fileName.split(".").pop().toLowerCase();
        const iconMap = {
            py: "fa-file-code text-emerald-400",
            js: "fa-file-code text-yellow-400",
            ts: "fa-file-code text-blue-400",
            html: "fa-file-code text-orange-400",
            css: "fa-file-code text-pink-400",
            java: "fa-file-code text-red-400",
            cpp: "fa-file-code text-cyan-400",
            c: "fa-file-code text-slate-400",
            h: "fa-file-code text-purple-400",
            go: "fa-file-code text-cyan-500",
            rs: "fa-file-code text-amber-600",
            kt: "fa-file-code text-cyan-500",
            swift: "fa-file-code text-orange-400",
            json: "fa-file-code text-teal-400",
            yaml: "fa-file-code text-violet-400",
            yml: "fa-file-code text-violet-400",
            sql: "fa-file-code text-purple-400",
            txt: "fa-file-alt text-slate-300",
            md: "fa-file-alt text-indigo-300"
        };
        return iconMap[ext] || "fa-file text-slate-400";
    }
    
    async function loadFileIntoEditor(node) {
        if (!state.workspacePath) return;
        const filePath = state.workspacePath + "/" + node.path;
        
        showLoading(`Loading ${node.name}...`);
        try {
            const response = await apiFetch(`/api/upload/file-content?path=${encodeURIComponent(filePath)}`);
            const data = await response.json();
            if (response.ok && data.success) {
                if (window.editor) {
                    window.editor.setValue(data.content);
                }
                if (node.language) {
                    elements.langSelect.value = node.language;
                    state.language = node.language;
                    if (window.editor) {
                        const model = window.editor.getModel();
                        if (model) monaco.editor.setModelLanguage(model, node.language);
                    }
                }
            } else {
                alert(`Error: ${data.detail || 'Failed to read file content'}`);
            }
        } catch (error) {
            console.error("Failed to load file:", error);
            alert("Network error occurred while opening file.");
        } finally {
            hideLoading();
        }
    }

    // Authentication view controllers
    function updateAuthUI() {
        if (state.token) {
            elements.btnLoginModal.classList.add("hidden");
            elements.userProfileMenu.classList.remove("hidden");
            elements.userEmailDisplay.textContent = state.userEmail || "Logged In";
        } else {
            elements.btnLoginModal.classList.remove("hidden");
            elements.userProfileMenu.classList.add("hidden");
            elements.userEmailDisplay.textContent = "";
        }
    }
    
    function showAuthView(viewName) {
        elements.authViewLogin.classList.add("hidden");
        elements.authViewRegister.classList.add("hidden");
        elements.authViewForgot.classList.add("hidden");
        elements.authViewReset.classList.add("hidden");
        elements.authInfoBox.classList.add("hidden");
        
        if (viewName === "login") {
            elements.authViewLogin.classList.remove("hidden");
        } else if (viewName === "register") {
            elements.authViewRegister.classList.remove("hidden");
        } else if (viewName === "forgot") {
            elements.authViewForgot.classList.remove("hidden");
        } else if (viewName === "reset") {
            elements.authViewReset.classList.remove("hidden");
        }
    }
    
    function showAuthInfo(message) {
        elements.authInfoText.innerHTML = message;
        elements.authInfoBox.classList.remove("hidden");
    }
    
    // Init Auth UI
    updateAuthUI();
    
    // Auth Modal open/close listeners
    elements.btnLoginModal.addEventListener("click", () => {
        showAuthView("login");
        elements.authModal.classList.remove("hidden");
        elements.authModal.classList.add("flex");
    });
    
    elements.authModalClose.addEventListener("click", () => {
        elements.authModal.classList.add("hidden");
        elements.authModal.classList.remove("flex");
    });
    
    // Auth navigation buttons
    elements.btnGotoForgot.addEventListener("click", () => showAuthView("forgot"));
    elements.btnGotoRegister.addEventListener("click", () => showAuthView("register"));
    elements.btnGotoLogin.addEventListener("click", () => showAuthView("login"));
    elements.btnForgotToLogin.addEventListener("click", () => showAuthView("login"));
    elements.btnResetToLogin.addEventListener("click", () => showAuthView("login"));
    elements.btnGotoReset.addEventListener("click", () => showAuthView("reset"));
    
    // Sign In form handler
    elements.formLogin.addEventListener("submit", async (e) => {
        e.preventDefault();
        const email = document.getElementById("login-email").value.trim();
        const password = document.getElementById("login-password").value;
        
        showLoading("Signing in...");
        try {
            const response = await fetch("/api/auth/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email, password })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                state.token = data.token;
                localStorage.setItem("auth_token", data.token);
                
                const profileRes = await fetch("/api/auth/me", {
                    headers: { "Authorization": `Bearer ${data.token}` }
                });
                const profileData = await profileRes.json();
                if (profileRes.ok && profileData.success) {
                    state.userEmail = profileData.email;
                    localStorage.setItem("user_email", profileData.email);
                }
                
                updateAuthUI();
                elements.authModal.classList.add("hidden");
                elements.authModal.classList.remove("flex");
                alert("Login successful!");
            } else {
                if (response.status === 403 && data.detail && typeof data.detail === "object" && data.detail.verification_url) {
                    showAuthInfo(`
                        <div class="space-y-2 w-full">
                            <div class="text-rose-400 font-semibold text-sm">✗ Login Failed: Account not verified</div>
                            <div class="text-slate-300 flex items-center gap-1.5">
                                <span class="inline-block w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
                                <span>Verification Status: <strong>Pending Activation</strong></span>
                            </div>
                            <div class="bg-indigo-900/30 border border-indigo-500/10 rounded-lg p-2.5 my-2">
                                <div class="font-medium text-indigo-300 mb-1">Testing Link (SMTP Bypass):</div>
                                <a href="${data.detail.verification_url}" target="_blank" class="inline-block bg-emerald-500/20 hover:bg-emerald-500/35 border border-emerald-500/30 text-emerald-400 rounded-lg px-3 py-1.5 font-bold transition-all text-center w-full">Click here to verify email automatically</a>
                            </div>
                            <div class="text-slate-400 border-t border-slate-800 pt-1.5 mt-1.5">
                                <div class="font-medium text-slate-300 mb-1">Next Steps:</div>
                                <ol class="list-decimal list-inside space-y-1 pl-1">
                                    <li>Verify your email using the development link above.</li>
                                    <li>Switch to the Sign In tab and log in.</li>
                                </ol>
                            </div>
                        </div>
                    `);
                } else if (response.status === 403 && (data.detail === "Account locked" || data.detail?.message === "Account locked")) {
                    showAuthInfo(`
                        <div class="space-y-2 w-full">
                            <div class="text-rose-400 font-semibold text-sm">✗ Login Failed: Account Locked</div>
                            <div class="text-slate-300 flex items-center gap-1.5">
                                <span class="inline-block w-2 h-2 rounded-full bg-rose-500"></span>
                                <span>Status: <strong>Account Locked</strong></span>
                            </div>
                            <div class="text-slate-300 bg-slate-900/40 p-2.5 rounded-lg border border-slate-800 my-2">
                                <strong>Your account has been locked.</strong> Please contact administration.
                            </div>
                        </div>
                    `);
                } else if (response.status === 403) {
                    showAuthInfo(`
                        <div class="space-y-2 w-full">
                            <div class="text-rose-400 font-semibold text-sm">✗ Login Failed: Account not verified</div>
                            <div class="text-slate-300 flex items-center gap-1.5">
                                <span class="inline-block w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
                                <span>Verification Status: <strong>Pending Activation</strong></span>
                            </div>
                            <div class="text-slate-300 bg-slate-900/40 p-2.5 rounded-lg border border-slate-800 my-2">
                                <strong>Check your email for verification.</strong>
                            </div>
                            <div class="text-slate-400 border-t border-slate-800 pt-1.5 mt-1.5">
                                <div class="font-medium text-slate-300 mb-1">Next Steps:</div>
                                <ol class="list-decimal list-inside space-y-1 pl-1">
                                    <li>Find the verification email sent to your address.</li>
                                    <li>Click the link inside to verify your email.</li>
                                    <li>Return here to log in.</li>
                                </ol>
                            </div>
                        </div>
                    `);
                } else {
                    const errorMsg = (typeof data.detail === "string") ? data.detail : (data.detail?.message || data.error || 'Invalid email or password.');
                    alert(`Login failed: ${errorMsg}`);
                }
            }
        } catch (error) {
            console.error("Login failed:", error);
            alert("Connection error to authentication services.");
        } finally {
            hideLoading();
        }
    });
    
    // Create Account form handler
    elements.formRegister.addEventListener("submit", async (e) => {
        e.preventDefault();
        const email = document.getElementById("register-email").value.trim();
        const password = document.getElementById("register-password").value;
        
        showLoading("Creating account...");
        try {
            const response = await fetch("/api/auth/register", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email, password })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                if (data.auto_verified) {
                    showAuthInfo(`
                        <div class="space-y-2 w-full">
                            <div class="text-emerald-400 font-semibold text-sm">✓ Account created successfully!</div>
                            <div class="text-slate-300 flex items-center gap-1.5">
                                <span class="inline-block w-2 h-2 rounded-full bg-emerald-500"></span>
                                <span>Verification Status: <strong>Verified</strong></span>
                            </div>
                            <div class="text-slate-300 bg-slate-900/40 p-2.5 rounded-lg border border-slate-800 my-2">
                                <strong>Your account has been automatically verified (Development Mode).</strong>
                            </div>
                            <div class="text-slate-400 border-t border-slate-800 pt-1.5 mt-1.5">
                                <div class="font-medium text-slate-300 mb-1">Next Steps:</div>
                                <ol class="list-decimal list-inside space-y-1 pl-1">
                                    <li>Switch back to the Sign In tab and log in immediately.</li>
                                </ol>
                            </div>
                        </div>
                    `);
                } else if (data.verification_url) {
                    showAuthInfo(`
                        <div class="space-y-2 w-full">
                            <div class="text-emerald-400 font-semibold text-sm">✓ Account created successfully!</div>
                            <div class="text-slate-300 flex items-center gap-1.5">
                                <span class="inline-block w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
                                <span>Verification Status: <strong>Pending Activation (Development Mode)</strong></span>
                            </div>
                            <div class="bg-indigo-900/30 border border-indigo-500/10 rounded-lg p-2.5 my-2">
                                <div class="font-medium text-indigo-300 mb-1">Testing Link (SMTP Bypass):</div>
                                <a href="${data.verification_url}" target="_blank" class="inline-block bg-emerald-500/20 hover:bg-emerald-500/35 border border-emerald-500/30 text-emerald-400 rounded-lg px-3 py-1.5 font-bold transition-all text-center w-full">Click here to verify email automatically</a>
                            </div>
                            <div class="text-slate-400 border-t border-slate-800 pt-1.5 mt-1.5">
                                <div class="font-medium text-slate-300 mb-1">Next Steps:</div>
                                <ol class="list-decimal list-inside space-y-1 pl-1">
                                    <li>Verify your email using the development link above.</li>
                                    <li>Return here to log in.</li>
                                </ol>
                            </div>
                        </div>
                    `);
                } else {
                    showAuthInfo(`
                        <div class="space-y-2 w-full">
                            <div class="text-emerald-400 font-semibold text-sm">✓ Account created successfully!</div>
                            <div class="text-slate-300 flex items-center gap-1.5">
                                <span class="inline-block w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
                                <span>Verification Status: <strong>Pending Activation</strong></span>
                            </div>
                            <div class="text-slate-300 bg-slate-900/40 p-2.5 rounded-lg border border-slate-800 my-2">
                                <strong>Check your email for verification.</strong>
                            </div>
                            <div class="text-slate-400 border-t border-slate-800 pt-1.5 mt-1.5">
                                <div class="font-medium text-slate-300 mb-1">Next Steps:</div>
                                <ol class="list-decimal list-inside space-y-1 pl-1">
                                    <li>Check your email inbox or spam folder for the activation link.</li>
                                    <li>Click the link to verify your email.</li>
                                    <li>Once verified, switch back to the Sign In tab and log in.</li>
                                </ol>
                            </div>
                        </div>
                    `);
                }
            } else {
                alert(`Registration failed: ${data.detail || data.error || 'Email already taken.'}`);
            }
        } catch (error) {
            console.error("Registration failed:", error);
            alert("Connection error to auth database.");
        } finally {
            hideLoading();
        }
    });
    
    // Forgot Password form handler
    elements.formForgot.addEventListener("submit", async (e) => {
        e.preventDefault();
        const email = document.getElementById("forgot-email").value.trim();
        
        showLoading("Generating password token...");
        try {
            const response = await fetch("/api/auth/forgot-password", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                showAuthInfo(`
                    <strong>Link generated!</strong><br>
                    A password reset link was printed to the server logs.<br>
                    Paste the reset token here to verify new password credentials.
                `);
            } else {
                alert(`Failed: ${data.detail || 'Internal error.'}`);
            }
        } catch (error) {
            console.error("Forgot password failed:", error);
            alert("Network connection error.");
        } finally {
            hideLoading();
        }
    });
    
    // Reset Password form handler
    elements.formReset.addEventListener("submit", async (e) => {
        e.preventDefault();
        const token = document.getElementById("reset-token").value.trim();
        const new_password = document.getElementById("reset-new-password").value;
        
        showLoading("Updating credentials...");
        try {
            const response = await fetch("/api/auth/reset-password", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token, new_password })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                showAuthInfo(`
                    <strong>Password Updated!</strong><br>
                    You can now sign in using your new credentials.
                `);
                setTimeout(() => showAuthView("login"), 1500);
            } else {
                alert(`Reset failed: ${data.detail || data.error || 'Invalid reset token.'}`);
            }
        } catch (error) {
            console.error("Reset password failed:", error);
            alert("Network connection error.");
        } finally {
            hideLoading();
        }
    });
    
    // Logout listener — calls backend to invalidate JWT server-side
    elements.btnLogout.addEventListener("click", async () => {
        if (state.token) {
            try {
                await fetch("/api/auth/logout", {
                    method: "POST",
                    headers: { "Authorization": `Bearer ${state.token}` }
                });
            } catch (_) {
                // Proceed with local logout even if server call fails
            }
        }
        state.token = null;
        state.userEmail = null;
        localStorage.removeItem("auth_token");
        localStorage.removeItem("user_email");
        updateAuthUI();
        alert("You have been logged out successfully.");
    });
    
    // API Keys configuration manager listeners
    elements.btnKeySettings.addEventListener("click", () => {
        loadAPIKeyStatuses();
        elements.keyModal.classList.remove("hidden");
        elements.keyModal.classList.add("flex");
    });
    
    elements.keyModalClose.addEventListener("click", () => {
        elements.keyModal.classList.add("hidden");
        elements.keyModal.classList.remove("flex");
    });
    
    async function loadAPIKeyStatuses() {
        if (!state.token) return;
        showLoading("Fetching API Key status...");
        try {
            await Promise.all([
                checkKeyStatus("gemini"),
                checkKeyStatus("groq")
            ]);
        } catch (error) {
            console.error("API keys loading failed:", error);
        } finally {
            hideLoading();
        }
    }
    
    async function checkKeyStatus(provider) {
        try {
            const response = await apiFetch(`/api/keys/${provider}`);
            const data = await response.json();
            
            const statusEl = document.getElementById(`${provider}-key-status`);
            const inputGroup = document.getElementById(`${provider}-key-input-group`);
            const displayGroup = document.getElementById(`${provider}-key-display-group`);
            const maskedEl = document.getElementById(`${provider}-key-masked`);
            const inputField = document.getElementById(`${provider}-key-input`);
            
            if (response.ok && data.success && data.has_key) {
                statusEl.textContent = "Active";
                statusEl.className = "text-[10px] px-2 py-0.5 rounded-full font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20";
                
                inputGroup.classList.add("hidden");
                displayGroup.classList.remove("hidden");
                maskedEl.textContent = data.masked_key || "Stored";
                inputField.value = "";
            } else {
                statusEl.textContent = "Not Set";
                statusEl.className = "text-[10px] px-2 py-0.5 rounded-full font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/20";
                
                inputGroup.classList.remove("hidden");
                displayGroup.classList.add("hidden");
                maskedEl.textContent = "";
            }
        } catch (error) {
            console.error(`Failed key status check: ${provider}`, error);
        }
    }
    
    async function saveKey(provider) {
        const inputField = document.getElementById(`${provider}-key-input`);
        const apiKey = inputField.value.trim();
        if (!apiKey) {
            alert(`Please enter a key.`);
            return;
        }
        
        showLoading(`Verifying & saving ${provider} key...`);
        try {
            const response = await apiFetch("/api/keys", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ provider, api_key: apiKey })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                alert(`Successfully saved your ${provider.toUpperCase()} API key.`);
                checkKeyStatus(provider);
            } else {
                alert(`Validation failed: ${data.detail || data.error || 'Incorrect key credentials.'}`);
            }
        } catch (error) {
            console.error(`Failed to save ${provider} key:`, error);
            alert("Network connection error.");
        } finally {
            hideLoading();
        }
    }
    
    async function deleteKey(provider) {
        if (!confirm(`Permanently remove your saved ${provider.toUpperCase()} API key?`)) return;
        
        showLoading(`Removing stored credentials...`);
        try {
            const response = await apiFetch(`/api/keys/${provider}`, {
                method: "DELETE"
            });
            const data = await response.json();
            if (response.ok && data.success) {
                alert(`Deleted stored ${provider.toUpperCase()} key.`);
                checkKeyStatus(provider);
            } else {
                alert(`Failed to delete key: ${data.detail || data.error || 'Unknown error'}`);
            }
        } catch (error) {
            console.error(`Failed to delete ${provider} key:`, error);
            alert("Network connection error.");
        } finally {
            hideLoading();
        }
    }
    
    elements.btnSaveGeminiKey.addEventListener("click", () => saveKey("gemini"));
    elements.btnSaveGroqKey.addEventListener("click", () => saveKey("groq"));
    elements.btnDeleteGeminiKey.addEventListener("click", () => deleteKey("gemini"));
    elements.btnDeleteGroqKey.addEventListener("click", () => deleteKey("groq"));
});
