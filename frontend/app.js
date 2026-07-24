/**
 * MCP NEXUS - ULTRA PREMIUM FRONTEND LOGIC
 */

let sessionRequestCount = parseInt(localStorage.getItem('mcp_session_requests') || '0', 10);

document.addEventListener('DOMContentLoaded', () => {
    initMagneticNav();
    initNavigation();
    loadDashboardData();
    loadToolsData();
    initSyncButton();
    updateRequestCounter();

    // Auto-refresh continuously in background so UI updates immediately when servers connect
    initAutoSync();
    
    // Initialize Markdown configuration
    if (typeof marked !== 'undefined' && typeof hljs !== 'undefined') {
        marked.setOptions({
            highlight: function(code, lang) {
                const language = hljs.getLanguage(lang) ? lang : 'plaintext';
                return hljs.highlight(code, { language }).value;
            },
            langPrefix: 'hljs language-',
            breaks: true,
            gfm: true
        });
    }

    initChat();
    initInspector();
    initExplorer();
    initSuggestionChips();
    initObservability();
});

function initAutoSync() {
    // Poll every 3 seconds to keep metrics, servers, tools, resources, prompts up to date
    setInterval(async () => {
        const activeView = document.querySelector('.view-container.active')?.id;
        if (activeView === 'view-dashboard' || activeView === 'view-servers') {
            await loadDashboardData();
        } else if (activeView === 'view-tools') {
            await loadToolsData();
        } else if (activeView === 'view-explorer') {
            await loadResourcesData();
            await loadPromptsData();
        } else if (activeView === 'view-observability') {
            if (window._obsController) window._obsController.refreshActiveTab();
        }
    }, 3000);
}

function updateRequestCounter() {
    const el = document.getElementById('metric-requests');
    if (el) el.textContent = sessionRequestCount;
}

function initSyncButton() {
    const syncBtn = document.getElementById('sync-network-btn');
    if (!syncBtn) return;

    syncBtn.addEventListener('click', async () => {
        const icon = syncBtn.querySelector('i');
        if (icon) icon.style.transform = 'rotate(360deg)';
        await loadDashboardData();
        await loadToolsData();
        await loadResourcesData();
        await loadPromptsData();
        setTimeout(() => { if (icon) icon.style.transform = 'none'; }, 600);
    });
}

/**
 * Magnetic Hover Effect for Sidebar Navigation
 */
function initMagneticNav() {
    const navItems = document.querySelectorAll('.nav-item');
    
    navItems.forEach(item => {
        item.addEventListener('mousemove', (e) => {
            const rect = item.getBoundingClientRect();
            const x = e.clientX - rect.left - rect.width / 2;
            const y = e.clientY - rect.top - rect.height / 2;
            
            gsap.to(item, {
                x: x * 0.1,
                y: y * 0.1,
                duration: 0.3,
                ease: "power2.out"
            });
        });
        
        item.addEventListener('mouseleave', () => {
            gsap.to(item, {
                x: 0,
                y: 0,
                duration: 0.5,
                ease: "elastic.out(1, 0.5)"
            });
        });
    });
}

/**
 * Handle SPA Navigation with GSAP Animations
 */
function initNavigation() {
    const navItems = document.querySelectorAll('.nav-item');
    const views = document.querySelectorAll('.view-container');

    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            const targetViewId = item.getAttribute('data-view');
            
            navItems.forEach(nav => nav.classList.remove('active'));
            item.classList.add('active');

            views.forEach(view => {
                if (view.id === `view-${targetViewId}`) {
                    view.classList.add('active');
                    gsap.fromTo(view, 
                        { y: 30, opacity: 0, scale: 0.98 }, 
                        { y: 0, opacity: 1, scale: 1, duration: 0.5, ease: "power2.out", clearProps: "transform" }
                    );
                } else {
                    view.classList.remove('active');
                }
            });

            // Trigger view-specific data refresh
            if (targetViewId === 'dashboard' || targetViewId === 'servers') {
                loadDashboardData();
            } else if (targetViewId === 'tools') {
                loadToolsData();
            } else if (targetViewId === 'explorer') {
                loadResourcesData();
                loadPromptsData();
            } else if (targetViewId === 'observability') {
                if (window._obsController) window._obsController.refreshActiveTab();
            }
        });
    });
}

/**
 * Fetch and Render Dashboard Data
 */
async function loadDashboardData() {
    try {
        const [serversRes, toolsRes] = await Promise.all([
            fetch('/api/v1/servers'),
            fetch('/api/v1/tools')
        ]);
        
        const servers = serversRes.ok ? await serversRes.json() : [];
        const tools = toolsRes.ok ? await toolsRes.json() : [];
        
        const connectedCount = servers.filter(s => s.status === 'connected').length;
        animateCounter('metric-servers', connectedCount);
        animateCounter('metric-tools', tools.length);
        
        const grid = document.getElementById('dashboard-server-grid');
        const fullGrid = document.getElementById('full-server-grid');
        if (grid) grid.innerHTML = '';
        if (fullGrid) fullGrid.innerHTML = '';
        
        servers.forEach((server, index) => {
            const isConnected = server.status === 'connected';
            const statusColor = isConnected ? 'var(--accent-emerald)' : 'var(--text-tertiary)';
            const statusText = isConnected ? 'Connected' : 'Offline';
            const pulseClass = isConnected ? 'animating connected' : '';
            
            // ==========================================
            // Dashboard Mini Card
            // ==========================================
            if (grid) {
                const wrapper = document.createElement('div');
                wrapper.className = 'glow-wrapper';
                const card = document.createElement('div');
                card.className = 'glass-card server-card';
                
                gsap.fromTo(wrapper, 
                    { opacity: 0, y: 30, scale: 0.98 }, 
                    { opacity: 1, y: 0, scale: 1, duration: 0.8, delay: index * 0.05, ease: "expo.out", clearProps: "transform" }
                );

                card.innerHTML = `
                    <div class="server-header">
                        <div class="server-icon">
                            <i data-lucide="server" stroke-width="1.5" width="22" height="22" style="color: #fff"></i>
                        </div>
                        <div class="status-indicator">
                            <div class="status-dot ${pulseClass}"></div>
                            <span style="color: #fff">${statusText}</span>
                        </div>
                    </div>
                    <div class="server-title">${server.name}</div>
                    <div class="server-desc">MCP RPC Endpoint</div>
                `;
                wrapper.appendChild(card);
                grid.appendChild(wrapper);
            }

            // ==========================================
            // Server Explorer Expanded Card
            // ==========================================
            if (fullGrid) {
                const fullWrapper = document.createElement('div');
                fullWrapper.className = 'glow-wrapper';
                const fullCard = document.createElement('div');
                fullCard.className = 'glass-card server-card';
                
                // Extract capabilities (mocked logic based on what standard MCP servers usually have)
                let capsHTML = '';
                const caps = ['resources', 'tools', 'prompts'];
                caps.forEach(cap => {
                    capsHTML += `<span class="tag"><i data-lucide="check-circle-2" width="12" style="margin-right: 4px; color: var(--accent-emerald)"></i> ${cap}</span>`;
                });

                // Add server-specific descriptions and industry tags
                const serverDescMap = {
                    "Finance & Stock Market Intelligence": { desc: "Live stock quotes, crypto rates, forex conversion & market news", ind: "Financial Markets" },
                    "Weather & Geo": { desc: "Live worldwide weather, forecasts & geocoding", ind: "Weather & Geo" },
                    "Database Analytics": { desc: "SQLite database querying and analytics", ind: "Data Science" },
                    "GitHub Integration": { desc: "Public GitHub API integrations & repo analytics", ind: "Developer Tools" },
                    "Web Search & Intelligence": { desc: "Live web search, breaking news & web content extraction", ind: "Search & Web AI" },
                    "DevOps Monitor": { desc: "System administration and metrics", ind: "SRE / DevOps" },
                    "NLP Processor": { desc: "Natural language analysis", ind: "AI / Content" },
                    "File System": { desc: "Local file system access", ind: "OS Integration" }
                };
                const sInfo = serverDescMap[server.name] || { desc: "MCP Server", ind: "Integration" };

                fullCard.innerHTML = `
                    <div class="server-header" style="margin-bottom: 24px;">
                        <div style="display: flex; gap: 16px; align-items: center;">
                            <div class="server-icon" style="width: 56px; height: 56px;">
                                <i data-lucide="hard-drive" stroke-width="1.5" width="28" height="28" style="color: #fff"></i>
                            </div>
                            <div>
                                <div class="server-title" style="font-size: 1.4rem;">${server.name}</div>
                                <div class="server-desc" style="margin-bottom: 0;">stdio • local process</div>
                            </div>
                        </div>
                        <div class="status-indicator" style="background: rgba(16,185,129,0.1); border-color: rgba(16,185,129,0.2);">
                            <div class="status-dot ${pulseClass}"></div>
                            <span style="color: var(--accent-emerald)">${statusText}</span>
                        </div>
                    </div>
                    <div class="server-desc" style="margin-bottom: 16px; color: var(--text-primary); font-size: 0.9rem;">
                        ${sInfo.desc}
                    </div>
                    <div class="server-industry">Industry: ${sInfo.ind}</div>
                    <div style="flex-grow: 1; margin-top: 16px; border-top: 1px solid rgba(255,255,255,0.06); padding-top: 16px;">
                        <h4 style="font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--text-tertiary); margin-bottom: 12px;">Supported Primitives</h4>
                        <div class="capability-tags" style="border: none; padding: 0;">
                            ${capsHTML}
                        </div>
                    </div>
                `;
                fullWrapper.appendChild(fullCard);
                fullGrid.appendChild(fullWrapper);
            }
        });
        
        lucide.createIcons();
        
    } catch (err) {
        console.error("Error loading dashboard:", err);
    }
}

/**
 * ==========================================================================
 * MODULE: NEXUS CHAT & REQUEST FLOW GRAPH
 * ==========================================================================
 */
function initChat() {
    const input = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-msg-btn');
    const history = document.getElementById('chat-history');

    if (!input || !sendBtn || !history) return;

    // Auto-grow textarea logic
    input.addEventListener('input', function() {
        this.style.height = 'auto';
        this.style.height = (this.scrollHeight) + 'px';
        
        // Enable/disable send button based on content
        if (this.value.trim().length > 0) {
            sendBtn.style.opacity = '1';
            sendBtn.style.pointerEvents = 'auto';
        } else {
            sendBtn.style.opacity = '0.5';
            sendBtn.style.pointerEvents = 'none';
        }
    });

    // We store the full chat history array to send to the backend
    let chatMessages = [];

    const sendMessage = async () => {
        const text = input.value.trim();
        if (!text || input.disabled) return;

        // Increment request counter metrics
        sessionRequestCount++;
        localStorage.setItem('mcp_session_requests', sessionRequestCount);
        updateRequestCounter();

        // Dock & Floating Status UI setup
        const floatDock = document.getElementById('floating-status-dock');
        const floatText = document.getElementById('floating-status-text');
        const dockWrapper = document.getElementById('dock-input-wrapper');
        
        // Disable input while generating
        input.disabled = true;
        sendBtn.disabled = true;
        sendBtn.innerHTML = '<i data-lucide="loader-2" class="spin" width="18" style="color: var(--accent-emerald);"></i>';
        if (typeof lucide !== 'undefined') lucide.createIcons({ root: sendBtn });
        
        input.placeholder = "Nexus is processing request...";
        input.style.height = 'auto'; // Reset height
        if (dockWrapper) dockWrapper.classList.add('is-generating');
        if (floatDock) floatDock.classList.add('visible');
        if (floatText) floatText.textContent = "Nexus AI is initializing...";

        const startTime = Date.now();

        // -------------------------
        // DYNAMIC RIGHT PANEL LOGIC
        // -------------------------
        document.getElementById('req-summary-text').textContent = text.length > 80 ? text.substring(0, 80) + '...' : text;
        document.getElementById('req-summary-text').style.color = '#fff';
        document.getElementById('req-summary-text').style.fontStyle = 'normal';
        document.getElementById('req-time').textContent = new Date().toLocaleTimeString();
        document.getElementById('meta-latency').textContent = 'Processing...';
        
        const execList = document.getElementById('exec-status-list');
        if (execList) {
            execList.innerHTML = `
                <div class="exec-step active" id="step-understanding">
                    <div class="step-icon"><i data-lucide="loader-2" class="spin" width="16"></i></div>
                    Understanding Request
                </div>
            `;
            if (typeof lucide !== 'undefined') lucide.createIcons({ root: execList });
        }
        // -------------------------

        // Append User Message to UI
        appendMessage('user', text);
        input.value = '';

        // Trigger continuous cinematic flow
        let isGenerating = true;
        const loopFlow = async () => {
            while (isGenerating) {
                await animateRequestFlowForward();
                if (!isGenerating) break;
                await new Promise(r => setTimeout(r, 200));
                if (!isGenerating) break;
                await animateRequestFlowReturn();
                await new Promise(r => setTimeout(r, 200));
            }
        };
        loopFlow();

        // Add to history state
        chatMessages.push({ role: 'user', content: text });

        // Add assistant message with rich live status header + streaming container
        const assistantMsgDiv = appendMessage('assistant', `
            <div class="nexus-live-status-card">
                <div class="nexus-shimmer-bar"></div>
                <div class="nexus-live-status-header">
                    <div class="nexus-live-status-left">
                        <i data-lucide="loader-2" class="spin" style="width: 16px; height: 16px; color: var(--accent-emerald);"></i>
                        <span class="nexus-status-text">Understanding prompt & routing...</span>
                    </div>
                </div>
            </div>
            <div class="nexus-stream-body">
                <div class="typing-indicator"><span></span><span></span><span></span></div>
            </div>
        `);
        assistantMsgDiv.classList.add('is-generating');
        
        const contentDiv = assistantMsgDiv.querySelector('.message-content');
        const streamBodyDiv = assistantMsgDiv.querySelector('.nexus-stream-body');
        const statusTextEl = assistantMsgDiv.querySelector('.nexus-status-text');

        let assistantText = '';
        let activeProvider = '';
        let hasStartedText = false;

        try {
            const response = await fetch('/api/v1/chat/stream', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt: text, history: chatMessages.slice(0, -1) }) // send all prior history
            });

            if (!response.ok) {
                isGenerating = false;
                throw new Error('Network response was not ok');
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder("utf-8");
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');
                buffer = lines.pop(); // Keep incomplete line in buffer
                
                for (const line of lines) {
                    const trimmedLine = line.trim();
                    if (!trimmedLine || !trimmedLine.startsWith('data: ')) continue;
                    
                    const dataStr = trimmedLine.slice(6);
                    if (!dataStr) continue;
                    
                    try {
                        const data = JSON.parse(dataStr);
                        
                        // Handle SSE event types
                        if (data.type === 'message') {
                            hasStartedText = true;
                            const generatingStep = document.getElementById('step-generating');
                            if (!generatingStep) appendExecutionStep('Generating Response');
                            
                            assistantText += data.text || data.content || '';

                            const parsedHTML = typeof marked !== 'undefined' ? marked.parse(assistantText) : assistantText.replace(/\n/g, '<br>');

                            if (streamBodyDiv) {
                                streamBodyDiv.innerHTML = `
                                    ${parsedHTML}
                                    <span class="nexus-streaming-cursor"></span>
                                    <div class="nexus-generating-footer-banner">
                                        <div class="nexus-generating-footer-left">
                                            <span class="nexus-pulse-dot"></span>
                                            <span>Generating response...</span>
                                        </div>
                                    </div>
                                `;
                            }
                            if (floatText) floatText.textContent = "Generating streaming response...";
                            history.scrollTop = history.scrollHeight;

                        } else if (data.type === 'provider') {
                            activeProvider = data.name || 'unknown';
                            const providerBadge = _buildProviderBadge(activeProvider);
                            const headerEl = assistantMsgDiv.querySelector('.msg-author');
                            if (headerEl) {
                                const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                                headerEl.innerHTML = `Nexus AI ${providerBadge} <span class="msg-time">${timeStr}</span>`;
                            }

                        } else if (data.type === 'tool_start' || data.type === 'status') {
                            const statusMsg = data.message || (data.name ? `Executing tool: ${data.name}` : 'Thinking...');
                            if (statusTextEl) statusTextEl.textContent = statusMsg;
                            if (floatText) floatText.textContent = data.name ? `Calling tool: ${data.name}...` : statusMsg;
                            
                            logActivity('tool', statusMsg);
                            if (data.name) updateActiveTool(data.name, data.message || 'Executing...');
                            appendExecutionStep(data.name ? `Using tool: ${data.name}` : statusMsg);

                        } else if (data.type === 'tool_end') {
                            logActivity('success', data.message || 'Tool execution complete');
                            if (statusTextEl && !hasStartedText) statusTextEl.textContent = 'Processing tool results...';
                            setTimeout(() => updateActiveTool('Idle', 'No tool running', true), 2000);

                        } else if (data.type === 'error') {
                            logActivity('error', data.message || 'Error occurred');
                            const currentHTML = typeof marked !== 'undefined' ? marked.parse(assistantText) : assistantText.replace(/\n/g, '<br>');
                            if (streamBodyDiv) {
                                streamBodyDiv.innerHTML = currentHTML + `
                                    <div style="margin-top: 12px; padding: 12px; background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); border-radius: 6px; color: #ef4444; line-height: 1.5;">
                                        <div style="display: flex; align-items: flex-start; gap: 8px;">
                                            <i data-lucide="alert-triangle" style="width:18px; height:18px; flex-shrink: 0; margin-top: 2px;"></i>
                                            <span>${data.message.replace(/\n/g, '<br>')}</span>
                                        </div>
                                    </div>
                                `;
                                if (typeof lucide !== 'undefined') lucide.createIcons({ root: streamBodyDiv });
                            }
                            isGenerating = false;
                        }
                    } catch (e) {
                        console.warn("Failed to parse SSE line:", trimmedLine, e);
                    }
                }
            }

            // Save final assistant response to history
            chatMessages.push({ role: 'assistant', content: assistantText });

        } catch (err) {
            isGenerating = false;
            if (streamBodyDiv) {
                streamBodyDiv.innerHTML = `<span style="color: #ef4444;">Connection to Nexus failed. Please check that the backend is running.</span>`;
            }
            console.error(err);
        } finally {
            isGenerating = false;
            
            // Clean up generating states
            assistantMsgDiv.classList.remove('is-generating');
            if (dockWrapper) dockWrapper.classList.remove('is-generating');
            if (floatDock) floatDock.classList.remove('visible');

            // Re-enable send button & reset icon
            sendBtn.disabled = false;
            sendBtn.innerHTML = '<i data-lucide="send" width="18"></i>';
            input.disabled = false;
            input.placeholder = "Send a message to the Nexus...";
            if (typeof lucide !== 'undefined') lucide.createIcons({ root: sendBtn });
            input.focus();

            // Finalize Stream Body HTML (remove cursor & generating footer)
            if (streamBodyDiv) {
                const finalHTML = typeof marked !== 'undefined' ? marked.parse(assistantText) : assistantText.replace(/\n/g, '<br>');
                streamBodyDiv.innerHTML = finalHTML || (assistantText ? finalHTML : '<em>No response generated.</em>');
            }

            // Update status card in bubble to finished state
            const statusCard = assistantMsgDiv.querySelector('.nexus-live-status-card');
            if (statusCard) {
                statusCard.style.background = 'rgba(255, 255, 255, 0.02)';
                statusCard.style.borderColor = 'rgba(255, 255, 255, 0.08)';
                statusCard.innerHTML = `
                    <div class="nexus-live-status-header" style="color: var(--text-tertiary);">
                        <div class="nexus-live-status-left">
                            <i data-lucide="check-circle-2" style="width: 14px; height: 14px; color: var(--accent-emerald);"></i>
                            <span>Request processed successfully</span>
                        </div>
                    </div>
                `;
                if (typeof lucide !== 'undefined') lucide.createIcons({ root: statusCard });
            }

            // Finalize Right Panel Execution Steps & Latency
            const latencySecs = ((Date.now() - startTime) / 1000).toFixed(1) + 's';
            document.getElementById('meta-latency').textContent = latencySecs;
            if (activeProvider) {
                document.getElementById('meta-model').innerHTML = `<i data-lucide="zap" width="14"></i> ${activeProvider}`;
                if (typeof lucide !== 'undefined') lucide.createIcons({ root: document.getElementById('meta-model') });
            }
            
            if (execList) {
                const activeSteps = execList.querySelectorAll('.exec-step.active');
                activeSteps.forEach(step => {
                    step.className = 'exec-step completed';
                    const iconDiv = step.querySelector('.step-icon');
                    if (iconDiv) {
                        iconDiv.innerHTML = '<i data-lucide="check-circle-2" width="16"></i>';
                    }
                });
                if (typeof lucide !== 'undefined') lucide.createIcons({ root: execList });
            }
        }
    };

    sendBtn.addEventListener('click', sendMessage);
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    // Draw initial SVG paths
    drawFlowPaths();
    window.addEventListener('resize', drawFlowPaths);
}

function drawFlowPaths() {
    const nodes = [
        { id: 'node-client', path: 'path-client-planner', targetId: 'node-planner' },
        { id: 'node-planner', path: 'path-planner-router', targetId: 'node-router' },
        { id: 'node-router', path: 'path-router-server', targetId: 'node-server' },
        { id: 'node-server', path: 'path-server-tool', targetId: 'node-tool' }
    ];
    
    const container = document.getElementById('request-flow-graph')?.getBoundingClientRect();
    if (!container) return;
    
    const getCenter = (el) => {
        const iconEl = el.querySelector('.node-icon');
        const targetRect = iconEl ? iconEl.getBoundingClientRect() : el.getBoundingClientRect();
        return {
            x: targetRect.left - container.left + (targetRect.width / 2),
            y: targetRect.top - container.top + (targetRect.height / 2)
        };
    };
    
    nodes.forEach(n => {
        const nodeEl = document.getElementById(n.id);
        const targetEl = document.getElementById(n.targetId);
        const pathEl = document.getElementById(n.path);
        
        if (nodeEl && targetEl && pathEl) {
            const start = getCenter(nodeEl);
            const end = getCenter(targetEl);
            // Draw straight vertical lines for the sidebar
            pathEl.setAttribute('d', `M ${start.x},${start.y} L ${end.x},${end.y}`);
        }
    });
}


function appendMessage(role, text) {
    const history = document.getElementById('chat-history');
    const msgDiv = document.createElement('div');
    msgDiv.className = `chat-message premium-msg ${role}`;
    
    const icon = role === 'user' ? 'user' : 'hexagon';
    const author = role === 'user' ? 'You' : 'Nexus AI';
    const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    if (role === 'user') {
        msgDiv.innerHTML = `
            <div class="msg-content-wrapper">
                <div class="msg-bubble markdown-body">
                    ${text}
                    <div class="msg-footer-time">${time} <i data-lucide="check-check" width="14" class="msg-read-icon"></i></div>
                </div>
            </div>
        `;
    } else {
        msgDiv.innerHTML = `
            <div class="msg-avatar"><i data-lucide="${icon}" width="24"></i></div>
            <div class="msg-content-wrapper">
                <div class="msg-author">${author} <span class="msg-time">${time}</span></div>
                <div class="msg-bubble markdown-body">${text}</div>
            </div>
        `;
    }
    
    history.appendChild(msgDiv);
    
    lucide.createIcons({ root: msgDiv });
    
    history.scrollTop = history.scrollHeight;
    return msgDiv;
}

/**
 * Build a small inline badge showing which LLM provider is responding.
 * Ollama gets a yellow "local" badge to clearly indicate fallback mode.
 */
function _buildProviderBadge(providerName) {
    const providerConfig = {
        gemini:  { label: 'Gemini',         color: '#4285F4', bg: 'rgba(66,133,244,0.15)' },
        groq:    { label: 'Groq',           color: '#A855F7', bg: 'rgba(168,85,247,0.15)' },
        ollama:  { label: 'Ollama (local)',  color: '#F59E0B', bg: 'rgba(245,158,11,0.15)' },
    };
    const cfg = providerConfig[providerName] || { label: providerName, color: '#9CA3AF', bg: 'rgba(156,163,175,0.15)' };

    return `<span class="provider-badge" style="
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-size: 0.65rem;
        font-family: var(--font-mono);
        font-weight: 500;
        color: ${cfg.color};
        background: ${cfg.bg};
        border: 1px solid ${cfg.color}33;
        padding: 2px 8px;
        border-radius: 99px;
        margin-left: 8px;
        margin-top: 4px;
        letter-spacing: 0.03em;
        backdrop-filter: blur(4px);
    ">
        <span style="width:6px;height:6px;border-radius:50%;background:${cfg.color};display:inline-block;"></span>
        ${cfg.label}
    </span>`;
}

/**
 * Cinematic SVG Request Flow Animation Split
 */


function appendExecutionStep(message) {
    const execList = document.getElementById('exec-status-list');
    if (!execList) return;
    
    // Mark all previous as completed
    const activeSteps = execList.querySelectorAll('.exec-step.active');
    activeSteps.forEach(step => {
        step.className = 'exec-step completed';
        const iconDiv = step.querySelector('.step-icon');
        if (iconDiv) {
            iconDiv.innerHTML = '<i data-lucide="check-circle-2" width="16"></i>';
        }
    });
    
    const newStep = document.createElement('div');
    newStep.className = 'exec-step active';
    newStep.innerHTML = `
        <div class="step-icon"><i data-lucide="loader-2" class="spin" width="16"></i></div>
        ${message}
    `;
    execList.appendChild(newStep);
    lucide.createIcons({ root: newStep });
}

const pulseNode = (node) => {
    node.classList.add('active');
    setTimeout(() => node.classList.remove('active'), 800);
};

const animatePath = (path, reverse = false) => {
    return new Promise(resolve => {
        const length = path.getTotalLength();
        path.style.strokeDasharray = length;
        path.style.strokeDashoffset = reverse ? -length : length;
        path.style.stroke = "rgba(16, 185, 129, 0.8)"; 
        path.style.filter = "url(#glow)";
        
        gsap.to(path.style, {
            strokeDashoffset: 0,
            duration: 0.6,
            ease: "power2.inOut",
            onComplete: () => {
                gsap.to(path.style, {
                    stroke: "rgba(255,255,255,0.1)",
                    filter: "none",
                    duration: 0.4
                });
                resolve();
            }
        });
    });
};

async function animateRequestFlowForward() {
    const paths = [
        { pathId: 'path-client-planner', nodeId: 'node-client' },
        { pathId: 'path-planner-router', nodeId: 'node-planner' },
        { pathId: 'path-router-server', nodeId: 'node-router' },
        { pathId: 'path-server-tool', nodeId: 'node-server' }
    ];
    
    for (const p of paths) {
        const nodeEl = document.getElementById(p.nodeId);
        const pathEl = document.getElementById(p.pathId);
        if (nodeEl) pulseNode(nodeEl);
        if (pathEl) await animatePath(pathEl);
    }
    pulseNode(document.getElementById('node-tool'));
}

async function animateRequestFlowReturn() {
    const paths = [
        { pathId: 'path-server-tool', nodeId: 'node-tool' },
        { pathId: 'path-router-server', nodeId: 'node-server' },
        { pathId: 'path-planner-router', nodeId: 'node-router' },
        { pathId: 'path-client-planner', nodeId: 'node-planner' }
    ];
    
    for (const p of paths) {
        const nodeEl = document.getElementById(p.nodeId);
        const pathEl = document.getElementById(p.pathId);
        if (nodeEl) pulseNode(nodeEl);
        if (pathEl) await animatePath(pathEl, true);
    }
    pulseNode(document.getElementById('node-client'));
}

/**
 * Activity Log for Sidebar
 */
function logActivity(type, message) {
    const list = document.getElementById('activity-list');
    if (!list) return;

    const li = document.createElement('li');
    li.className = `activity-item ${type}`;
    
    let icon = 'info';
    if (type === 'tool') icon = 'wrench';
    if (type === 'success') icon = 'check-circle-2';
    if (type === 'error') icon = 'alert-circle';

    const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second:'2-digit' });

    li.innerHTML = `
        <div class="activity-icon"><i data-lucide="${icon}" width="14"></i></div>
        <div class="activity-content">
            <span class="activity-time">[${time}]</span>
            <span class="activity-msg">${message}</span>
        </div>
    `;
    
    list.prepend(li);
    lucide.createIcons({ root: li });
    
    // Keep max 10 items
    while(list.children.length > 10) {
        list.removeChild(list.lastChild);
    }
}

function updateActiveTool(name, state, isIdle = false) {
    const card = document.querySelector('.active-tool-card');
    if (!card) return;
    
    const iconWrapper = card.querySelector('.tool-icon-large');
    const nameEl = card.querySelector('.tool-name');
    const stateEl = card.querySelector('.tool-state');
    
    if (isIdle) {
        iconWrapper.className = 'tool-icon-large bg-dark-purple';
        iconWrapper.innerHTML = '<i data-lucide="blocks" width="24"></i>';
        stateEl.className = 'tool-state text-muted';
    } else {
        iconWrapper.className = 'tool-icon-large';
        iconWrapper.style.background = 'linear-gradient(135deg, rgba(245, 158, 11, 0.2), rgba(245, 158, 11, 0.05))';
        iconWrapper.style.border = '1px solid rgba(245, 158, 11, 0.2)';
        iconWrapper.style.color = '#F59E0B';
        iconWrapper.innerHTML = '<i data-lucide="wrench" width="24"></i>';
        stateEl.className = 'tool-state';
        stateEl.style.color = '#F59E0B';
    }
    
    nameEl.textContent = name;
    stateEl.textContent = state;
    lucide.createIcons({ root: card });
}

/**
 * Animate numbers counting up
 */
function animateCounter(elementId, targetValue) {
    const el = document.getElementById(elementId);
    if (!el) return;
    
    gsap.to(el, {
        innerHTML: targetValue,
        duration: 2,
        snap: { innerHTML: 1 },
        ease: "power2.out",
        onUpdate: function() {
            el.innerHTML = Math.round(this.targets()[0].innerHTML);
        }
    });
}

/**
 * ==========================================================================
 * MODULE: TOOLS REGISTRY
 * ==========================================================================
 */
async function loadToolsData() {
    try {
        const response = await fetch('/api/v1/tools');
        if (!response.ok) throw new Error('Failed to fetch tools');
        
        const tools = await response.json();
        const grid = document.getElementById('tools-grid');
        if (!grid) return;
        grid.innerHTML = '';

        animateCounter('metric-tools', tools.length);
        
        tools.forEach((tool, index) => {
            const wrapper = document.createElement('div');
            wrapper.className = 'glow-wrapper';
            const card = document.createElement('div');
            card.className = 'glass-card server-card';
            
            // Extract some schema keys for tags
            let schemaTags = '';
            if (tool.inputSchema && tool.inputSchema.properties) {
                const props = Object.keys(tool.inputSchema.properties).slice(0, 3);
                props.forEach(p => {
                    schemaTags += `<span class="tag">${p}</span>`;
                });
            }

            card.innerHTML = `
                <div class="server-header" style="margin-bottom: 16px;">
                    <div style="display: flex; gap: 12px; align-items: center;">
                        <div class="server-icon" style="width: 48px; height: 48px;">
                            <i data-lucide="wrench" stroke-width="1.5" width="24" height="24" style="color: var(--accent-emerald)"></i>
                        </div>
                        <div>
                            <div class="server-title" style="font-size: 1.1rem; margin-bottom: 2px;">${tool.name}</div>
                            <div class="server-desc" style="margin-bottom: 0;">${tool.server}</div>
                        </div>
                    </div>
                </div>
                <div style="flex-grow: 1; margin-bottom: 16px; color: var(--text-secondary); font-size: 0.85rem; line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;">
                    ${tool.description || 'No description provided.'}
                </div>
                <div>
                    <h4 style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-tertiary); margin-bottom: 8px;">Arguments</h4>
                    <div class="capability-tags" style="border: none; padding: 0;">
                        ${schemaTags || '<span style="color: var(--text-tertiary); font-size: 0.8rem;">None</span>'}
                    </div>
                </div>
            `;
            wrapper.appendChild(card);
            grid.appendChild(wrapper);
        });
        
        lucide.createIcons();
    } catch (err) {
        console.error("Error loading tools:", err);
    }
}

/**
 * ==========================================================================
 * MODULE: RPC INSPECTOR
 * ==========================================================================
 */
function initInspector() {
    const rpcList = document.getElementById('rpc-list');
    const jsonViewer = document.querySelector('.json-viewer');
    
    if (!rpcList || !jsonViewer) return;
    
    // Clear initial mock data
    rpcList.innerHTML = '';
    
    // Subscribe to SSE for live inspector logs
    const eventSource = new EventSource('/api/v1/inspector/stream');
    
    eventSource.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            appendRpcLog(data, rpcList, jsonViewer);
        } catch(e) {
            console.error("Error parsing inspector event:", e);
        }
    };
    
    eventSource.onerror = (err) => {
        console.error("Inspector EventSource failed:", err);
    };
}

function appendRpcLog(data, listEl, viewerEl) {
    const item = document.createElement('div');
    const isError = data.type === 'error' || data.direction === 'error';
    item.className = `rpc-item ${isError ? 'error' : 'success'}`;
    
    // Some basic formatting
    const method = data.type === 'jsonrpc.tool_call' ? `Tool: ${data.data?.tool || 'unknown'}` :
                   data.type === 'system.client_state' ? `Client State` :
                   data.method || data.data?.method || data.payload?.method || data.type || 'unknown';
    const server = data.server || data.data?.server || 'nexus';
    const time = new Date(data.timestamp).toLocaleTimeString();
    
    item.innerHTML = `
        <div class="rpc-method">${method}</div>
        <div class="rpc-meta">${time} • ${server}</div>
    `;
    
    // Click to view JSON
    item.addEventListener('click', () => {
        // Remove active class from all
        document.querySelectorAll('.rpc-item').forEach(el => el.classList.remove('active'));
        item.classList.add('active');
        
        // Render JSON with syntax highlighting (basic implementation)
        const jsonStr = JSON.stringify(data, null, 2);
        
        // Simple regex replace for basic syntax highlighting
        const highlighted = jsonStr
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
                let cls = 'json-value';
                if (/^"/.test(match)) {
                    if (/:$/.test(match)) {
                        cls = 'json-key';
                    } else {
                        cls = 'json-string';
                    }
                } else if (/true|false/.test(match)) {
                    cls = 'json-boolean';
                }
                return '<span class="' + cls + '">' + match + '</span>';
            });
            
        viewerEl.innerHTML = `<code>${highlighted}</code>`;
    });
    
    listEl.prepend(item);
    
    // Keep list somewhat contained
    if (listEl.children.length > 100) {
        listEl.removeChild(listEl.lastChild);
    }
}

/**
 * ==========================================================================
 * MODULE: RESOURCES & PROMPTS EXPLORER
 * ==========================================================================
 */
function initExplorer() {
    // Tabs logic
    const tabs = document.querySelectorAll('.explorer-tab');
    const panels = document.querySelectorAll('.explorer-panel');
    
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            panels.forEach(p => p.classList.remove('active'));
            
            tab.classList.add('active');
            const targetId = tab.getAttribute('data-tab');
            document.getElementById(targetId).classList.add('active');
            
            // Hide detail view when switching tabs
            document.getElementById('explorer-detail-wrapper').style.display = 'none';
        });
    });
    
    // Close detail view
    document.getElementById('close-detail-btn').addEventListener('click', () => {
        document.getElementById('explorer-detail-wrapper').style.display = 'none';
    });
    
    loadResourcesData();
    loadPromptsData();
}

async function loadResourcesData() {
    try {
        const response = await fetch('/api/v1/resources');
        if (!response.ok) return;
        const resources = await response.json();
        
        const grid = document.getElementById('resources-grid');
        grid.innerHTML = '';
        
        resources.forEach(res => {
            const card = document.createElement('div');
            card.className = 'explorer-card glow-wrapper';
            card.innerHTML = `
                <div class="card-header">
                    <div class="card-icon resource-icon">
                        <i data-lucide="database" width="20"></i>
                    </div>
                    <div>
                        <div class="card-title" style="word-break: break-all;">${res.uri}</div>
                        <div class="card-server">${res.server}</div>
                    </div>
                </div>
                <div class="card-desc">${res.description || 'No description provided.'}</div>
                <div class="card-meta">
                    <span class="meta-tag">Resource</span>
                    <span class="meta-tag">${res.mimeType || 'unknown'}</span>
                </div>
            `;
            
            card.addEventListener('click', async () => {
                showDetailLoading('Reading Resource...');
                try {
                    const readRes = await fetch('/api/v1/resources/read', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ server: res.server, uri: res.uri })
                    });
                    const data = await readRes.json();
                    
                    let contentStr = '';
                    if (data.contents && data.contents.length > 0) {
                        contentStr = data.contents[0].text || data.contents[0].blob || 'Empty resource';
                    }
                    showDetail(res.uri, contentStr);
                } catch (e) {
                    showDetail(res.uri, "Error loading resource: " + e.message);
                }
            });
            
            grid.appendChild(card);
        });
        lucide.createIcons();
    } catch (e) {
        console.error('Error loading resources:', e);
    }
}

async function loadPromptsData() {
    try {
        const response = await fetch('/api/v1/prompts');
        if (!response.ok) return;
        const prompts = await response.json();
        
        const grid = document.getElementById('prompts-grid');
        grid.innerHTML = '';
        
        prompts.forEach(p => {
            const card = document.createElement('div');
            card.className = 'explorer-card glow-wrapper';
            
            let argsHtml = '';
            if (p.arguments && p.arguments.length > 0) {
                argsHtml = p.arguments.map(a => `<span class="meta-tag">${a.name}${a.required ? '*' : ''}</span>`).join('');
            } else {
                argsHtml = '<span class="meta-tag" style="opacity: 0.5">No args</span>';
            }
            
            card.innerHTML = `
                <div class="card-header">
                    <div class="card-icon prompt-icon">
                        <i data-lucide="message-square-text" width="20"></i>
                    </div>
                    <div>
                        <div class="card-title">${p.name}</div>
                        <div class="card-server">${p.server}</div>
                    </div>
                </div>
                <div class="card-desc">${p.description || 'No description provided.'}</div>
                <div class="card-meta">
                    ${argsHtml}
                </div>
            `;
            
            card.addEventListener('click', async () => {
                // In a full implementation, we'd prompt the user for arguments first.
                // For this reviewer demo, we'll just try to render it with empty args.
                showDetailLoading('Rendering Prompt...');
                try {
                    const renderRes = await fetch('/api/v1/prompts/render', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ server: p.server, name: p.name, arguments: {} })
                    });
                    const data = await renderRes.json();
                    
                    let contentStr = '';
                    if (data.messages) {
                        contentStr = JSON.stringify(data.messages, null, 2);
                    } else {
                        contentStr = JSON.stringify(data, null, 2);
                    }
                    showDetail(p.name, contentStr);
                } catch (e) {
                    showDetail(p.name, "Error rendering prompt: " + e.message);
                }
            });
            
            grid.appendChild(card);
        });
        lucide.createIcons();
    } catch (e) {
        console.error('Error loading prompts:', e);
    }
}

function showDetailLoading(title) {
    const wrapper = document.getElementById('explorer-detail-wrapper');
    const titleEl = document.getElementById('explorer-detail-title');
    const contentEl = document.getElementById('explorer-detail-content');
    
    wrapper.style.display = 'block';
    titleEl.textContent = title;
    contentEl.innerHTML = '<code>Loading...</code>';
    
    // Smooth scroll to it
    wrapper.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function showDetail(title, content) {
    const titleEl = document.getElementById('explorer-detail-title');
    const contentEl = document.getElementById('explorer-detail-content');
    
    titleEl.textContent = title;
    // Basic escaping
    const escaped = (typeof content === 'string' ? content : JSON.stringify(content, null, 2))
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
    
    contentEl.innerHTML = `<code>${escaped}</code>`;
}

/**
 * ==========================================================================
 * MODULE: USE CASE SUGGESTION CHIPS
 * ==========================================================================
 */
function initSuggestionChips() {
    const chips = document.querySelectorAll('.dock-chip');
    const input = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-msg-btn');
    
    if (!input || !sendBtn) return;
    
    chips.forEach(chip => {
        chip.addEventListener('click', () => {
            const prompt = chip.getAttribute('data-prompt');
            if (prompt && !input.disabled) {
                input.value = prompt;
                input.dispatchEvent(new Event('input', { bubbles: true }));
                sendBtn.click();
            }
        });
    });

    // Tools Dropdown Menu Logic
    const dropdownBtn = document.getElementById('tools-dropdown-btn');
    const dropdownMenu = document.getElementById('tools-dropdown-menu');

    if (dropdownBtn && dropdownMenu) {
        dropdownBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = dropdownMenu.style.display === 'none' || !dropdownMenu.style.display;
            dropdownMenu.style.display = isHidden ? 'block' : 'none';
        });

        document.addEventListener('click', (e) => {
            if (!dropdownBtn.contains(e.target) && !dropdownMenu.contains(e.target)) {
                dropdownMenu.style.display = 'none';
            }
        });

        const dropdownItems = dropdownMenu.querySelectorAll('.dropdown-item');
        dropdownItems.forEach(item => {
            item.addEventListener('click', () => {
                const template = item.getAttribute('data-template');
                if (template) {
                    input.value = template;
                    input.focus();
                    // If template has brackets, highlight the text inside brackets for user ease
                    const bracketMatch = template.match(/\[(.*?)\]/);
                    if (bracketMatch) {
                        const startIdx = template.indexOf(bracketMatch[0]);
                        const endIdx = startIdx + bracketMatch[0].length;
                        input.setSelectionRange(startIdx, endIdx);
                    }
                }
                dropdownMenu.style.display = 'none';
            });
        });
    }
}

// =============================================================================
// OBSERVABILITY CONTROLLER
// =============================================================================

function initObservability() {
    window._obsController = new ObservabilityController();
}

class ObservabilityController {
    constructor() {
        this.activeTab = 'overview';
        this.currentLogLevel = 'ALL';
        this.logSearchQuery = '';
        this.sseConn = null;
        this.feedItems = [];
        this.MAX_FEED_ITEMS = 50;

        this._initTabs();
        this._initEventButtons();
        this._initLogFilters();
        this._connectSSE();

        // Initial data load for overview
        this.loadOverview();
    }

    // =========================================================================
    // TAB NAVIGATION
    // =========================================================================

    _initTabs() {
        document.querySelectorAll('.obs-tab').forEach(btn => {
            btn.addEventListener('click', () => {
                const tab = btn.dataset.obsTab;
                this._switchTab(tab);
            });
        });
    }

    _switchTab(tab) {
        this.activeTab = tab;
        document.querySelectorAll('.obs-tab').forEach(b => b.classList.toggle('active', b.dataset.obsTab === tab));
        document.querySelectorAll('.obs-panel').forEach(p => p.classList.toggle('active', p.id === `obs-panel-${tab}`));
        this.refreshActiveTab();
        if (typeof lucide !== 'undefined') lucide.createIcons();
    }

    refreshActiveTab() {
        switch (this.activeTab) {
            case 'overview': return this.loadOverview();
            case 'traces':   return this.loadTraces();
            case 'llm':      return this.loadLLM();
            case 'tools':    return this.loadTools();
            case 'logs':     return this.loadLogs();
            case 'errors':   return this.loadErrors();
            case 'system':   return this.loadSystem();
        }
    }

    // =========================================================================
    // BUTTON WIRING
    // =========================================================================

    _initEventButtons() {
        document.getElementById('obs-refresh-btn')?.addEventListener('click', () => this.loadOverview());
        document.getElementById('traces-refresh-btn')?.addEventListener('click', () => this.loadTraces());
        document.getElementById('logs-refresh-btn')?.addEventListener('click', () => this.loadLogs());
        document.getElementById('logs-export-btn')?.addEventListener('click', () => this.exportLogs());
        document.getElementById('errors-refresh-btn')?.addEventListener('click', () => this.loadErrors());
        document.getElementById('trace-detail-close')?.addEventListener('click', () => {
            document.getElementById('trace-detail-card').style.display = 'none';
        });
    }

    _initLogFilters() {
        document.querySelectorAll('.obs-log-filter').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.obs-log-filter').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this.currentLogLevel = btn.dataset.logLevel;
                this.loadLogs();
            });
        });

        const searchInput = document.getElementById('log-search');
        if (searchInput) {
            let debounceTimer;
            searchInput.addEventListener('input', (e) => {
                clearTimeout(debounceTimer);
                this.logSearchQuery = e.target.value;
                debounceTimer = setTimeout(() => this.loadLogs(), 350);
            });
        }
    }

    // =========================================================================
    // SSE — REAL-TIME EVENT STREAM
    // =========================================================================

    _connectSSE() {
        if (this.sseConn) this.sseConn.close();
        const BASE = '';
        this.sseConn = new EventSource(`${BASE}/api/v1/observability/stream`);

        this.sseConn.onmessage = (event) => {
            try {
                const payload = JSON.parse(event.data);
                this._onSSEEvent(payload);
            } catch (e) { /* ignore parse errors */ }
        };

        this.sseConn.onerror = () => {
            // Reconnect after 5 seconds
            setTimeout(() => this._connectSSE(), 5000);
        };
    }

    _onSSEEvent(payload) {
        const type = payload.type;
        const data = payload.data;

        // Update the live event feed
        this._pushFeedItem(type, data);

        // Optionally update KPI counters in real time without a full re-fetch
        if (type === 'http.request') {
            this._incKPI('kpi-http-total');
        } else if (type === 'llm.call') {
            this._incKPI('kpi-llm-total');
        } else if (type === 'tool.call') {
            this._incKPI('kpi-tool-total');
        } else if (type === 'error') {
            this._incKPI('kpi-errors');
        }

        // Auto-refresh if the matching tab is active
        if (type === 'system.snapshot' && this.activeTab === 'system') {
            this.loadSystem();
        }
    }

    _incKPI(id) {
        const el = document.getElementById(id);
        if (el && !isNaN(parseInt(el.textContent))) {
            el.textContent = parseInt(el.textContent) + 1;
        }
    }

    _pushFeedItem(type, data) {
        const feed = document.getElementById('obs-event-feed');
        if (!feed) return;

        const empty = feed.querySelector('.obs-feed-empty');
        if (empty) empty.remove();

        const typeMap = {
            'http.request': { cls: 'http', label: 'HTTP', text: `${data.method || 'GET'} ${data.path || ''} → ${data.status_code || ''}` },
            'llm.call':     { cls: 'llm',  label: 'LLM',  text: `${data.provider || ''} / ${data.model || ''} (${this._ms(data.duration_ms)})` },
            'tool.call':    { cls: 'tool', label: 'TOOL', text: `${data.tool_name || ''} on ${data.server_name || ''} (${this._ms(data.duration_ms)})` },
            'error':        { cls: 'error', label: 'ERR', text: `${data.error_type || 'Error'}: ${(data.message || '').substring(0, 60)}` },
            'system.snapshot': { cls: 'system', label: 'SYS', text: `CPU ${data.cpu_percent?.toFixed(1) || '--'}%  MEM ${data.memory_percent?.toFixed(1) || '--'}%` },
        };

        const info = typeMap[type] || { cls: 'system', label: type.toUpperCase(), text: JSON.stringify(data).substring(0, 80) };

        const item = document.createElement('div');
        item.className = 'obs-feed-item';
        item.innerHTML = `
            <span class="obs-feed-badge ${info.cls}">${info.label}</span>
            <span class="obs-feed-text">${this._esc(info.text)}</span>
            <span class="obs-feed-time">${this._relTime(data?.timestamp || Date.now()/1000)}</span>
        `;

        feed.insertBefore(item, feed.firstChild);

        this.feedItems.push(item);
        if (this.feedItems.length > this.MAX_FEED_ITEMS) {
            const old = this.feedItems.shift();
            old?.remove();
        }
    }

    // =========================================================================
    // OVERVIEW TAB
    // =========================================================================

    async loadOverview() {
        try {
            const BASE = '';
            const data = await fetch(`${BASE}/api/v1/observability/summary`).then(r => r.json());

            this._setText('obs-uptime', data.uptime_human || '--');
            this._setText('obs-last-updated', new Date().toLocaleTimeString());
            this._setText('kpi-http-total', this._fmt(data.total_http_requests));
            this._setText('kpi-llm-total', this._fmt(data.total_llm_calls));
            this._setText('kpi-tool-total', this._fmt(data.total_tool_calls));
            this._setText('kpi-errors', this._fmt(data.total_errors));
            this._setText('kpi-latency', data.http_latency_p95_ms > 0 ? `${Math.round(data.http_latency_p95_ms)}ms` : '--');
            this._setText('kpi-tokens', this._fmt((data.total_prompt_tokens || 0) + (data.total_completion_tokens || 0)));

            // Fetch metrics for sparklines
            const metrics = await fetch(`${BASE}/api/v1/observability/metrics`).then(r => r.json());
            this._drawSparkline('chart-http-latency', metrics.histograms?.http_latency?.samples || [], '#34d399', 'HTTP Latency (ms)');
            this._drawSparkline('chart-llm-latency', metrics.histograms?.llm_latency?.samples || [], '#818cf8', 'LLM Latency (ms)');

        } catch (e) {
            console.warn('Observability overview load failed:', e);
        }
    }

    // =========================================================================
    // TRACES TAB
    // =========================================================================

    async loadTraces() {
        const BASE = '';
        try {
            const traces = await fetch(`${BASE}/api/v1/observability/traces?limit=50`).then(r => r.json());
            const container = document.getElementById('traces-list');
            if (!container) return;

            if (!traces.length) {
                container.innerHTML = '<div class="obs-empty-state">No traces yet. Send a chat message to generate traces.</div>';
                return;
            }

            container.innerHTML = traces.map(t => `
                <div class="obs-trace-row" data-trace-id="${t.trace_id}">
                    <div class="obs-trace-status ${t.status}"></div>
                    <span class="obs-trace-name">${this._esc(t.name)}</span>
                    <span class="obs-trace-prompt">${this._esc(t.user_prompt || '')}</span>
                    <span class="obs-trace-duration">${t.duration_ms ? this._ms(t.duration_ms) : 'running'}</span>
                    <span class="obs-trace-spans">${t.span_count} spans</span>
                </div>
            `).join('');

            container.querySelectorAll('.obs-trace-row').forEach(row => {
                row.addEventListener('click', () => this.loadTraceDetail(row.dataset.traceId));
            });

        } catch (e) { console.warn('Traces load failed:', e); }
    }

    async loadTraceDetail(traceId) {
        const BASE = '';
        try {
            const trace = await fetch(`${BASE}/api/v1/observability/traces/${traceId}`).then(r => r.json());

            const card = document.getElementById('trace-detail-card');
            const title = document.getElementById('trace-detail-title');
            const waterfall = document.getElementById('trace-waterfall');
            if (!card) return;

            card.style.display = 'block';
            title.textContent = `${trace.name} — ${this._ms(trace.duration_ms)} (${trace.span_count} spans)`;

            if (!trace.spans?.length) {
                waterfall.innerHTML = '<div class="obs-empty-state">No spans in this trace.</div>';
                return;
            }

            // Waterfall: normalize span timings relative to trace start
            const traceStart = trace.start_time;
            const traceDuration = (trace.end_time || Date.now()/1000) - traceStart;

            waterfall.innerHTML = trace.spans.map(span => {
                const spanOffset = ((span.start_time - traceStart) / traceDuration) * 100;
                const spanWidth = span.duration_ms
                    ? Math.max(1, (span.duration_ms / (traceDuration * 1000)) * 100)
                    : 5;
                return `
                    <div class="obs-waterfall-span">
                        <div class="obs-wf-label" title="${this._esc(span.name)}">${this._esc(span.name)}</div>
                        <div class="obs-wf-bar-wrapper">
                            <div class="obs-wf-bar ${span.status}" style="left:${Math.min(spanOffset, 95)}%;width:${Math.min(spanWidth, 100 - spanOffset)}%"></div>
                        </div>
                        <div class="obs-wf-dur">${span.duration_ms ? this._ms(span.duration_ms) : '--'}</div>
                    </div>
                `;
            }).join('');

        } catch (e) { console.warn('Trace detail load failed:', e); }
    }

    // =========================================================================
    // LLM ANALYTICS TAB
    // =========================================================================

    async loadLLM() {
        const BASE = '';
        try {
            const data = await fetch(`${BASE}/api/v1/observability/llm`).then(r => r.json());

            this._setText('llm-total-calls', this._fmt(data.total_calls));
            this._setText('llm-prompt-tokens', this._fmt(data.total_prompt_tokens));
            this._setText('llm-completion-tokens', this._fmt(data.total_completion_tokens));
            this._setText('llm-error-rate', `${data.error_rate}%`);

            // Provider pie chart
            this._drawPieChart('chart-providers', data.provider_distribution || {});

            // Latency sparkline
            this._drawSparkline('chart-llm-latency-hist', data.latency_histogram?.samples || [], '#818cf8', 'ms');

            // Calls table
            const tbody = document.getElementById('llm-calls-body');
            if (tbody && data.calls?.length) {
                tbody.innerHTML = data.calls.slice(0, 50).map(c => `
                    <tr>
                        <td>${this._relTime(c.timestamp)}</td>
                        <td><span class="obs-badge-provider">${this._esc(c.provider)}</span></td>
                        <td style="font-family:var(--font-mono);font-size:0.78rem;">${this._esc(c.model)}</td>
                        <td style="font-family:var(--font-mono);">${this._ms(c.duration_ms)}</td>
                        <td>${this._fmt(c.prompt_tokens_est)}</td>
                        <td>${c.success ? '<span class="obs-badge-success">✓ OK</span>' : '<span class="obs-badge-error">✗ ERR</span>'}</td>
                    </tr>
                `).join('');
            } else if (tbody) {
                tbody.innerHTML = '<tr><td colspan="6" class="obs-empty-state">No LLM calls recorded yet.</td></tr>';
            }

        } catch (e) { console.warn('LLM analytics load failed:', e); }
    }

    // =========================================================================
    // TOOL METRICS TAB
    // =========================================================================

    async loadTools() {
        const BASE = '';
        try {
            const data = await fetch(`${BASE}/api/v1/observability/tools`).then(r => r.json());

            // Server distribution pie
            this._drawPieChart('chart-tool-servers', data.server_distribution || {});

            // Tool latency sparkline
            this._drawSparkline('chart-tool-latency', data.latency_histogram?.samples || [], '#fbbf24', 'ms');

            // Per-tool table
            const tbody = document.getElementById('tool-summary-body');
            if (tbody && data.per_tool?.length) {
                tbody.innerHTML = data.per_tool.map(t => `
                    <tr>
                        <td style="font-family:var(--font-mono);font-weight:600;">${this._esc(t.tool_name)}</td>
                        <td>${this._esc(t.server_name)}</td>
                        <td>${t.total_calls}</td>
                        <td>${t.error_count > 0 ? `<span class="obs-badge-error">${t.error_count}</span>` : '0'}</td>
                        <td>${t.success_rate}%</td>
                        <td style="font-family:var(--font-mono);">${this._ms(t.avg_duration_ms)}</td>
                    </tr>
                `).join('');
            } else if (tbody) {
                tbody.innerHTML = '<tr><td colspan="6" class="obs-empty-state">No tool calls recorded yet.</td></tr>';
            }

            // Recent calls table
            const callsBody = document.getElementById('tool-calls-body');
            if (callsBody && data.calls?.length) {
                callsBody.innerHTML = data.calls.slice(0, 50).map(c => `
                    <tr>
                        <td>${this._relTime(c.timestamp)}</td>
                        <td style="font-family:var(--font-mono);font-weight:600;">${this._esc(c.tool_name)}</td>
                        <td>${this._esc(c.server_name)}</td>
                        <td style="font-family:var(--font-mono);">${this._ms(c.duration_ms)}</td>
                        <td>${c.success ? '<span class="obs-badge-success">✓ OK</span>' : '<span class="obs-badge-error">✗ Fail</span>'}</td>
                    </tr>
                `).join('');
            } else if (callsBody) {
                callsBody.innerHTML = '<tr><td colspan="5" class="obs-empty-state">No tool calls recorded yet.</td></tr>';
            }

        } catch (e) { console.warn('Tool metrics load failed:', e); }
    }

    // =========================================================================
    // LOGS TAB
    // =========================================================================

    async loadLogs() {
        const BASE = '';
        const container = document.getElementById('obs-logs-container');
        if (!container) return;

        try {
            const params = new URLSearchParams({ limit: 200 });
            if (this.currentLogLevel !== 'ALL') params.set('level', this.currentLogLevel);
            if (this.logSearchQuery) params.set('search', this.logSearchQuery);

            const logs = await fetch(`${BASE}/api/v1/observability/logs?${params}`).then(r => r.json());

            if (!logs.length) {
                container.innerHTML = '<div class="obs-empty-state">No log entries match the current filter.</div>';
                return;
            }

            container.innerHTML = logs.map(e => `
                <div class="obs-log-entry">
                    <span class="obs-log-ts">${this._timeStr(e.timestamp)}</span>
                    <span class="obs-log-lvl ${e.level}">${e.level}</span>
                    <span class="obs-log-src" title="${this._esc(e.logger)}">${this._esc(e.logger)}</span>
                    <span class="obs-log-msg" title="${this._esc(e.message)}">${this._esc(e.message)}</span>
                </div>
            `).join('');

        } catch (ex) {
            container.innerHTML = '<div class="obs-empty-state">Failed to load logs.</div>';
        }
    }

    exportLogs() {
        const container = document.getElementById('obs-logs-container');
        if (!container) return;
        const text = Array.from(container.querySelectorAll('.obs-log-entry')).map(el => {
            return Array.from(el.querySelectorAll('span')).map(s => s.textContent.trim()).join('  |  ');
        }).join('\n');
        const blob = new Blob([text], { type: 'text/plain' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `mcp-nexus-logs-${Date.now()}.txt`;
        a.click();
    }

    // =========================================================================
    // ERRORS TAB
    // =========================================================================

    async loadErrors() {
        const BASE = '';
        const container = document.getElementById('obs-errors-list');
        if (!container) return;

        try {
            const errors = await fetch(`${BASE}/api/v1/observability/errors`).then(r => r.json());

            if (!errors.length) {
                container.innerHTML = '<div class="obs-empty-state">No errors recorded. The system is running clean. ✓</div>';
                return;
            }

            container.innerHTML = errors.map(e => `
                <div class="obs-error-item">
                    <div class="obs-error-header">
                        <span class="obs-error-type">${this._esc(e.error_type)}</span>
                        <span class="obs-error-toggle" onclick="this.parentElement.parentElement.querySelector('.obs-error-tb').classList.toggle('open');this.textContent=this.textContent.includes('▶')?'▼ Hide':'▶ Stack';">▶ Stack</span>
                        <span class="obs-error-time">${this._relTime(e.timestamp)}</span>
                    </div>
                    <div class="obs-error-msg">${this._esc(e.message)}</div>
                    <pre class="obs-error-tb">${this._esc(e.traceback || 'No traceback available.')}</pre>
                </div>
            `).join('');

        } catch (ex) {
            container.innerHTML = '<div class="obs-empty-state">Failed to load errors.</div>';
        }
    }

    // =========================================================================
    // SYSTEM TAB
    // =========================================================================

    async loadSystem() {
        const BASE = '';
        try {
            const data = await fetch(`${BASE}/api/v1/observability/system`).then(r => r.json());
            const latest = data.latest || {};
            const history = data.history || [];

            // Draw gauges
            this._drawGauge('gauge-cpu', latest.cpu_percent, '#34d399', '#1a3028');
            this._setText('gauge-cpu-val', latest.cpu_percent != null ? `${latest.cpu_percent.toFixed(1)}%` : '--%');

            this._drawGauge('gauge-memory', latest.memory_percent, '#818cf8', '#1e1a38');
            this._setText('gauge-memory-val', latest.memory_percent != null ? `${latest.memory_percent.toFixed(1)}%` : '--%');

            this._drawGauge('gauge-disk', latest.disk_percent, '#fbbf24', '#302810');
            this._setText('gauge-disk-val', latest.disk_percent != null ? `${latest.disk_percent.toFixed(1)}%` : '--%');

            this._drawGauge('gauge-process', latest.process_memory_mb != null ? (latest.process_memory_mb / 1024 * 100) : null, '#38bdf8', '#0a2030');
            this._setText('gauge-process-val', latest.process_memory_mb != null ? `${latest.process_memory_mb.toFixed(0)} MB` : '-- MB');

            // History sparklines
            const cpuSamples = history.map(s => ({ t: s.timestamp, v: s.cpu_percent || 0 }));
            const memSamples = history.map(s => ({ t: s.timestamp, v: s.memory_percent || 0 }));
            this._drawSparkline('chart-cpu-history', cpuSamples, '#34d399', 'CPU %');
            this._drawSparkline('chart-mem-history', memSamples, '#818cf8', 'Memory %');

            // System details table
            const set = (id, val) => this._setText(id, val ?? '--');
            set('sys-cpu',      latest.cpu_percent != null ? `${latest.cpu_percent.toFixed(1)}%` : null);
            set('sys-mem-used', latest.memory_used_mb != null ? `${latest.memory_used_mb.toFixed(0)} MB` : null);
            set('sys-mem-total', latest.memory_total_mb != null ? `${(latest.memory_total_mb/1024).toFixed(1)} GB` : null);
            set('sys-disk-used', latest.disk_used_gb != null ? `${latest.disk_used_gb.toFixed(1)} GB` : null);
            set('sys-disk-total', latest.disk_total_gb != null ? `${latest.disk_total_gb.toFixed(1)} GB` : null);
            set('sys-net-sent', latest.network_bytes_sent != null ? this._bytes(latest.network_bytes_sent) : null);
            set('sys-net-recv', latest.network_bytes_recv != null ? this._bytes(latest.network_bytes_recv) : null);
            set('sys-proc-mem', latest.process_memory_mb != null ? `${latest.process_memory_mb.toFixed(1)} MB` : null);

        } catch (e) { console.warn('System load failed:', e); }
    }

    // =========================================================================
    // CANVAS CHARTING — Pure JS, no dependencies
    // =========================================================================

    _drawSparkline(canvasId, samples, color, label) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return;
        const ctx = canvas.getContext('2d');

        const dpr = window.devicePixelRatio || 1;
        const rect = canvas.parentElement.getBoundingClientRect();
        const W = rect.width || 400;
        const H = parseInt(canvas.getAttribute('height')) || 80;

        canvas.width  = W * dpr;
        canvas.height = H * dpr;
        canvas.style.width  = `${W}px`;
        canvas.style.height = `${H}px`;
        ctx.scale(dpr, dpr);

        ctx.clearRect(0, 0, W, H);

        if (!samples || samples.length < 2) {
            ctx.fillStyle = 'rgba(255,255,255,0.1)';
            ctx.font = '11px monospace';
            ctx.textAlign = 'center';
            ctx.fillText('Waiting for data…', W / 2, H / 2);
            return;
        }

        const values = samples.map(s => s.v);
        const min = Math.min(...values);
        const max = Math.max(...values) || 1;
        const padTop = 8, padBot = 16;

        const xStep = W / (samples.length - 1);
        const yMap = v => padTop + (H - padTop - padBot) * (1 - (v - min) / (max - min));

        // Gradient fill
        const grad = ctx.createLinearGradient(0, padTop, 0, H - padBot);
        grad.addColorStop(0, color.replace(')', ', 0.3)').replace('rgb', 'rgba').replace('#', 'rgba('));
        grad.addColorStop(1, 'rgba(0,0,0,0)');

        // Draw fill
        ctx.beginPath();
        ctx.moveTo(0, H - padBot);
        samples.forEach((s, i) => {
            const x = i * xStep;
            const y = yMap(s.v);
            if (i === 0) ctx.lineTo(x, y); else ctx.lineTo(x, y);
        });
        ctx.lineTo((samples.length - 1) * xStep, H - padBot);
        ctx.closePath();
        ctx.fillStyle = this._hexToRgba(color, 0.15);
        ctx.fill();

        // Draw line
        ctx.beginPath();
        samples.forEach((s, i) => {
            const x = i * xStep;
            const y = yMap(s.v);
            if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.lineJoin = 'round';
        ctx.stroke();

        // Last value dot
        const lastX = (samples.length - 1) * xStep;
        const lastY = yMap(values[values.length - 1]);
        ctx.beginPath();
        ctx.arc(lastX, lastY, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();

        // Y-axis labels
        ctx.fillStyle = 'rgba(255,255,255,0.3)';
        ctx.font = `${10 * dpr / dpr}px monospace`;
        ctx.textAlign = 'right';
        ctx.fillText(`${Math.round(max)}`, W - 4, padTop + 10);
        ctx.fillText(`${Math.round(min)}`, W - 4, H - padBot - 2);
    }

    _drawGauge(canvasId, percent, color, bgColor) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const W = canvas.width;
        const H = canvas.height;
        const cx = W / 2, cy = H / 2 + 10;
        const r = Math.min(W, H) / 2 - 12;
        const startAngle = Math.PI * 0.75;
        const endAngle = Math.PI * 2.25;
        const val = Math.min(Math.max(percent || 0, 0), 100);

        ctx.clearRect(0, 0, W, H);

        // Background arc
        ctx.beginPath();
        ctx.arc(cx, cy, r, startAngle, endAngle);
        ctx.strokeStyle = 'rgba(255,255,255,0.06)';
        ctx.lineWidth = 12;
        ctx.lineCap = 'round';
        ctx.stroke();

        // Value arc
        if (val > 0) {
            const progress = startAngle + (endAngle - startAngle) * (val / 100);
            const grd = ctx.createLinearGradient(cx - r, cy, cx + r, cy);
            grd.addColorStop(0, this._hexToRgba(color, 0.5));
            grd.addColorStop(1, color);

            ctx.beginPath();
            ctx.arc(cx, cy, r, startAngle, progress);
            ctx.strokeStyle = grd;
            ctx.lineWidth = 12;
            ctx.lineCap = 'round';
            ctx.shadowColor = color;
            ctx.shadowBlur = 12;
            ctx.stroke();
            ctx.shadowBlur = 0;
        }

        // Center text
        ctx.fillStyle = '#fff';
        ctx.font = `bold ${Math.floor(r * 0.42)}px monospace`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(percent != null ? `${Math.round(val)}` : '--', cx, cy - 4);
        ctx.fillStyle = 'rgba(255,255,255,0.4)';
        ctx.font = `${Math.floor(r * 0.22)}px sans-serif`;
        ctx.fillText('%', cx, cy + Math.floor(r * 0.3));
    }

    _drawPieChart(canvasId, distribution) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const H = parseInt(canvas.getAttribute('height')) || 150;

        const dpr = window.devicePixelRatio || 1;
        const rect = canvas.parentElement.getBoundingClientRect();
        const W = rect.width || 300;

        canvas.width  = W * dpr;
        canvas.height = H * dpr;
        canvas.style.width  = `${W}px`;
        canvas.style.height = `${H}px`;
        ctx.scale(dpr, dpr);
        ctx.clearRect(0, 0, W, H);

        const entries = Object.entries(distribution || {});
        if (!entries.length) {
            ctx.fillStyle = 'rgba(255,255,255,0.15)';
            ctx.font = '11px monospace';
            ctx.textAlign = 'center';
            ctx.fillText('No data yet', W / 2, H / 2);
            return;
        }

        const total = entries.reduce((s, [, v]) => s + v, 0);
        const COLORS = ['#818cf8', '#34d399', '#fbbf24', '#f87171', '#38bdf8', '#a78bfa'];
        const r = Math.min(W / 3, H / 2) - 10;
        const cx = r + 20, cy = H / 2;
        let startAngle = -Math.PI / 2;

        entries.forEach(([label, val], i) => {
            const slice = (val / total) * Math.PI * 2;
            ctx.beginPath();
            ctx.moveTo(cx, cy);
            ctx.arc(cx, cy, r, startAngle, startAngle + slice);
            ctx.fillStyle = COLORS[i % COLORS.length];
            ctx.fill();
            startAngle += slice;
        });

        // Legend
        const legendX = cx + r + 20;
        ctx.font = '11px monospace';
        ctx.textAlign = 'left';
        entries.forEach(([label, val], i) => {
            const y = 20 + i * 22;
            ctx.fillStyle = COLORS[i % COLORS.length];
            ctx.fillRect(legendX, y - 7, 10, 10);
            ctx.fillStyle = 'rgba(255,255,255,0.7)';
            const pct = Math.round(val / total * 100);
            ctx.fillText(`${label} (${pct}%)`, legendX + 14, y + 2);
        });
    }

    // =========================================================================
    // UTILITIES
    // =========================================================================

    _setText(id, text) {
        const el = document.getElementById(id);
        if (el) el.textContent = text ?? '--';
    }

    _esc(str) {
        return String(str || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }

    _fmt(n) {
        if (n == null) return '0';
        if (n >= 1000000) return `${(n/1000000).toFixed(1)}M`;
        if (n >= 1000) return `${(n/1000).toFixed(1)}K`;
        return String(n);
    }

    _ms(ms) {
        if (ms == null) return '--';
        if (ms >= 60000) return `${(ms/60000).toFixed(1)}m`;
        if (ms >= 1000) return `${(ms/1000).toFixed(2)}s`;
        return `${Math.round(ms)}ms`;
    }

    _bytes(n) {
        if (n == null) return '--';
        if (n >= 1e9) return `${(n/1e9).toFixed(2)} GB`;
        if (n >= 1e6) return `${(n/1e6).toFixed(1)} MB`;
        if (n >= 1e3) return `${(n/1e3).toFixed(0)} KB`;
        return `${n} B`;
    }

    _relTime(ts) {
        if (!ts) return '--';
        const diff = Date.now() / 1000 - ts;
        if (diff < 5) return 'just now';
        if (diff < 60) return `${Math.round(diff)}s ago`;
        if (diff < 3600) return `${Math.floor(diff/60)}m ago`;
        return `${Math.floor(diff/3600)}h ago`;
    }

    _timeStr(ts) {
        if (!ts) return '--';
        const d = new Date(ts * 1000);
        return d.toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }

    _hexToRgba(hex, alpha) {
        // Handles both #rrggbb and CSS named-ish color strings
        if (!hex || !hex.startsWith('#')) return `rgba(255,255,255,${alpha})`;
        const bigint = parseInt(hex.slice(1), 16);
        const r = (bigint >> 16) & 255;
        const g = (bigint >> 8)  & 255;
        const b = (bigint)       & 255;
        return `rgba(${r},${g},${b},${alpha})`;
    }
}
