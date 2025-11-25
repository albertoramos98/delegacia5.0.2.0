document.addEventListener("DOMContentLoaded", () => {

    const chatBox = document.getElementById("chatBox");
    const input = document.getElementById("userMessage");
    const sendBtn = document.getElementById("sendBtn");
    const typingIndicator = document.getElementById("typingIndicator");

    // ----------- Função para adicionar mensagens -----------
    function appendMessage(sender, text, isBot = false) {
        const msgDiv = document.createElement("div");
        msgDiv.className = `msg ${isBot ? "bot-msg" : "user-msg"}`;

        msgDiv.innerHTML = `
            <div class="sender">${sender}</div>
            <div class="text" style="white-space: pre-line;">${text}</div>
        `;

        chatBox.appendChild(msgDiv);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    // ----------- Indicador de digitando… -----------
    function showTyping() {
        typingIndicator.style.display = "flex";
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    function hideTyping() {
        typingIndicator.style.display = "none";
    }

    // ----------- Enviar mensagem -----------
    async function sendMessage() {
        const message = input.value.trim();
        if (!message) return;

        appendMessage("Você", message, false);
        input.value = "";

        showTyping();

        try {
            const response = await fetch("/api/chatbot", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: message,
                    request_chart: true // permite gráfico quando INTENT pedir
                })
            });

            const data = await response.json();
            hideTyping();

            const botReply = data.reply || "Não consegui obter resposta.";
            appendMessage("Agente IA", botReply, true);

            // Se tiver gráfico, exibir
            if (data.chart) {
                const imgDiv = document.createElement("div");
                imgDiv.className = "msg bot-msg";
                imgDiv.innerHTML = `
                    <div class="sender">Agente IA</div>
                    <img src="${data.chart.path}" alt="Gráfico" style="max-width:100%; border-radius: 8px; margin-top: 10px;">
                    <div class="text">${data.chart.caption}</div>
                `;
                chatBox.appendChild(imgDiv);
                chatBox.scrollTop = chatBox.scrollHeight;
            }

        } catch (err) {
            hideTyping();
            appendMessage("Agente IA", "Erro ao se conectar ao servidor.", true);
        }
    }

    // ----------- Eventos -----------
    sendBtn.addEventListener("click", sendMessage);
    input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") sendMessage();
    });
});
