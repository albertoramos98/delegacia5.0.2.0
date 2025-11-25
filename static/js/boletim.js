/* boletim.js — REWORK completo */
let mediaRecorder;
let audioChunks = [];
let lastBoletimId = null;
let recStartTS = null;
let recTimerInterval = null;

// ELEMENTOS
const btnStart = document.getElementById("btnStart");
const btnStop = document.getElementById("btnStop");
const statusEl = document.getElementById("status");
const recTimer = document.getElementById("recTimer");

const transcricaoEl = document.getElementById("transcricao");
const relatorioEl = document.getElementById("relatorio");

const canvas = document.getElementById("sigCanvas");
const ctx = canvas.getContext("2d");
let desenho = false;

const btnClear = document.getElementById("btnClear");
const btnSign = document.getElementById("btnSign");
const listaBoletins = document.getElementById("listaBoletins");

const modal = document.getElementById("modal");
const modalContent = document.getElementById("modalContent");

const themeToggle = document.getElementById("themeToggle");

// UTIL helpers
function setStatus(msg) { statusEl.innerText = msg; }
function formatTime(ms) {
    const s = Math.floor(ms/1000);
    const mm = String(Math.floor(s/60)).padStart(2,'0');
    const ss = String(s%60).padStart(2,'0');
    return `${mm}:${ss}`;
}

// THEME (persist)
function applyThemeFromStorage(){
    const t = localStorage.getItem('dc_theme') || 'light';
    if(t === 'dark') document.body.classList.add('dark');
    else document.body.classList.remove('dark');
}
applyThemeFromStorage();
themeToggle?.addEventListener('click', () => {
    document.body.classList.toggle('dark');
    localStorage.setItem('dc_theme', document.body.classList.contains('dark') ? 'dark' : 'light');
});

// GRAVAÇÃO
btnStart.onclick = async () => {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream, {
            mimeType: "audio/webm;codecs=opus",
            audioBitsPerSecond: 128000
        });

        audioChunks = [];
        mediaRecorder.ondataavailable = e => { if(e.data.size>0) audioChunks.push(e.data); };

        mediaRecorder.onstop = onMediaStop;
        mediaRecorder.start(200);

        recStartTS = Date.now();
        recTimerInterval = setInterval(()=> {
            recTimer.innerText = formatTime(Date.now() - recStartTS);
        }, 250);

        setStatus("Gravando...");
        btnStart.disabled = true;
        btnStop.disabled = false;
    } catch (err) {
        console.error(err);
        alert("Erro ao acessar microfone.");
    }
};

btnStop.onclick = () => {
    if(mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }
    btnStop.disabled = true;
    btnStart.disabled = false;
    clearInterval(recTimerInterval);
    recTimer.innerText = "00:00";
    setStatus("Enviando áudio...");
};

// chamada quando gravação para
async function onMediaStop(){
    const blob = new Blob(audioChunks, { type: "audio/webm" });
    const form = new FormData();
    form.append("audio", blob, "gravacao.webm");

    try {
        const resp = await fetch("/api/boletim/upload_audio", { method:"POST", body: form });
        if(!resp.ok) throw new Error("Resposta do servidor não OK");
        const data = await resp.json();

        if(!data || !data.id) throw new Error("Resposta inválida do servidor");

        lastBoletimId = data.id;
        transcricaoEl.innerText = data.transcricao || "(sem transcrição)";
        relatorioEl.innerText = data.relatorio || "(sem relatório)";

        setStatus("Pronto");
        await carregarBoletins();
    } catch (err) {
        console.error(err);
        alert("Erro ao enviar áudio. Veja o console.");
        setStatus("Erro no envio");
    }
}

// ASSINATURA
canvas.addEventListener("mousedown", () => desenho = true);
canvas.addEventListener("mouseup", () => desenho = false);
canvas.addEventListener("mousemove", desenhar);
canvas.addEventListener("mouseleave", () => desenho = false);

function desenhar(e){
    if(!desenho) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    ctx.fillStyle = "#111";
    ctx.beginPath();
    ctx.arc(x,y,2,0,Math.PI*2);
    ctx.fill();
}
btnClear.onclick = () => {
    ctx.clearRect(0,0,canvas.width,canvas.height);
    // draw subtle guide lines (paper look)
    drawGuideLines();
};

btnSign.onclick = async () => {
    if(!lastBoletimId) { alert("Nenhum boletim para assinar."); return; }
    const signature = canvas.toDataURL();
    try {
        const res = await fetch("/api/boletim/sign", {
            method:"POST",
            headers:{"Content-Type":"application/json"},
            body: JSON.stringify({ id: lastBoletimId, signature })
        });
        const j = await res.json();
        if(j.ok){ alert("Assinatura registrada."); carregarBoletins(); }
        else alert("Erro ao assinar.");
    } catch (err) {
        console.error(err);
        alert("Erro de rede ao assinar.");
    }
};

// guia linhas no canvas (aparência papel)
function drawGuideLines(){
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0,0,w,h);
    ctx.fillStyle = "#fbfbfb";
    ctx.fillRect(0,0,w,h);
    ctx.strokeStyle = "rgba(0,0,0,0.06)";
    ctx.lineWidth = 1;
    for(let y=20;y<h;y+=20){
        ctx.beginPath();
        ctx.moveTo(0,y);
        ctx.lineTo(w,y);
        ctx.stroke();
    }
}
drawGuideLines();

// LISTA / TABELA de boletins
async function carregarBoletins(){
    try {
        const res = await fetch("/api/boletim/listar");
        if(!res.ok) throw new Error("Falha ao carregar");
        const lista = await res.json();

        const rows = lista.map(b => {
            // b.audio pode ser undefined — tratamos
            const audioPath = b.audio ? `/api/boletim/audio/${b.audio}` : null;
            return `
            <tr>
                <td>${b.datahora || "-"}</td>
                <td>${b.local || "-"}</td>
                <td style="max-width:320px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${(b.transcricao||"").replace(/\n/g," ")}</td>
                <td>${b.assinado ? "Sim" : "Não"}</td>
                <td class="action-buttons">
                    ${ audioPath ? `<button class="small-btn small-play" data-audio="${audioPath}" onclick="playAudio(this)">▶︎</button>` : '' }
                    ${ audioPath ? `<a class="small-btn small-download" href="${audioPath}" download>↓</a>` : '' }
                    <button class="small-btn small-details" onclick="abrirDetalhes('${b.id}')">Detalhes</button>
                </td>
            </tr>
            `;
        }).join("");

        listaBoletins.innerHTML = rows || '<tr><td colspan="5">Nenhum boletim registrado.</td></tr>';
    } catch (err) {
        console.error(err);
        listaBoletins.innerHTML = '<tr><td colspan="5">Erro ao carregar boletins.</td></tr>';
    }
}
window.carregarBoletins = carregarBoletins; // exposicao global para HTML onclick

// reproduzir audio por botão
function playAudio(btn){
    const src = btn.getAttribute('data-audio');
    if(!src) return;
    // se já existe um player modal, reuse
    const audio = new Audio(src);
    audio.play().catch(e => console.error(e));
}

// MODAL DETALHES
async function abrirDetalhes(id){
    try {
        const res = await fetch("/api/boletim/get/" + id);
        if(!res.ok) throw new Error("Falha ao obter detalhes");
        const b = await res.json();

        modalContent.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <h3>Boletim: ${id}</h3>
                <button style="background:#cfd8dc;border:none;padding:6px 10px;border-radius:6px;cursor:pointer" onclick="fecharModal()">Fechar</button>
            </div>
            <p><strong>Data/Hora:</strong> ${b.datahora||"-"}</p>
            <p><strong>Local:</strong> ${b.local||"-"}</p>
            <hr>
            <p><strong>Transcrição:</strong></p>
            <pre style="white-space:pre-wrap; background:#f6f8fa; padding:12px; border-radius:6px;">${b.transcricao||''}</pre>
            <p><strong>Relatório:</strong></p>
            <pre style="white-space:pre-wrap; background:#f6f8fa; padding:12px; border-radius:6px;">${b.relatorio||''}</pre>
            <p><strong>Assinado:</strong> ${b.assinado ? "Sim":"Não"}</p>
            ${ b.audio ? `<audio controls src="/api/boletim/audio/${b.audio}" style="width:100%;margin-top:12px"></audio>` : '' }
        `;

        modal.style.display = 'flex';
        modal.setAttribute('aria-hidden','false');
    } catch (err) {
        console.error(err);
        alert("Erro ao abrir detalhes.");
    }
}
window.abrirDetalhes = abrirDetalhes;

function fecharModal(){ modal.style.display='none'; modal.setAttribute('aria-hidden','true'); }
modal.addEventListener('click', (e)=> { if(e.target===modal) fecharModal(); });

// INIT
carregarBoletins();
