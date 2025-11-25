// forense.js — frontend do módulo forense
const imgInput = document.getElementById('imgInput');
const dropArea = document.getElementById('dropArea');
const previewImg = document.getElementById('previewImg');
const overlayCanvas = document.getElementById('overlayCanvas');
const analyzeBtn = document.getElementById('analyzeBtn');
const clearBtn = document.getElementById('clearBtn');
const evidenceList = document.getElementById('evidenceList');
const reportBox = document.getElementById('reportBox');
const historyList = document.getElementById('historyList');
const downloadReport = document.getElementById('downloadReport');
const downloadAnnotated = document.getElementById('downloadAnnotated');

let currentFile = null;
let lastAnalysis = null;

// helper to resize canvas to image
function syncCanvas() {
    overlayCanvas.width = previewImg.clientWidth;
    overlayCanvas.height = previewImg.clientHeight;
    overlayCanvas.style.width = previewImg.clientWidth + 'px';
    overlayCanvas.style.height = previewImg.clientHeight + 'px';
}
function clearOverlay() {
    const ctx = overlayCanvas.getContext('2d');
    ctx.clearRect(0,0,overlayCanvas.width, overlayCanvas.height);
}

// drag & drop
dropArea.addEventListener('click', ()=> imgInput.click());
dropArea.addEventListener('dragover', (e)=> { e.preventDefault(); dropArea.classList.add('drag-over'); });
dropArea.addEventListener('dragleave', ()=> { dropArea.classList.remove('drag-over'); });
dropArea.addEventListener('drop', (e)=> {
    e.preventDefault(); dropArea.classList.remove('drag-over');
    const f = e.dataTransfer.files[0]; handleFile(f);
});
imgInput.addEventListener('change', (e)=> handleFile(e.target.files[0]));

function handleFile(file){
    if(!file) return;
    if(!file.type.startsWith('image/')) { alert('Envie um arquivo de imagem.'); return; }
    currentFile = file;
    const reader = new FileReader();
    reader.onload = ()=> {
        previewImg.src = reader.result;
        previewImg.style.display = 'block';
        setTimeout(()=> { syncCanvas(); }, 100);
        analyzeBtn.disabled = false;
    };
    reader.readAsDataURL(file);
    reportBox.innerText = '';
    evidenceList.innerHTML = '';
    downloadReport.disabled = true;
    downloadAnnotated.disabled = true;
}

// clear
clearBtn.onclick = ()=> {
    previewImg.src = ''; previewImg.style.display='none'; analyzeBtn.disabled=true;
    reportBox.innerText=''; evidenceList.innerHTML=''; clearOverlay(); currentFile=null;
}

// analyze
analyzeBtn.onclick = async ()=> {
    if(!currentFile) return alert('Selecione uma imagem primeiro.');
    analyzeBtn.disabled = true; analyzeBtn.innerText = 'Analisando…';

    const form = new FormData();
    form.append('image', currentFile);

    try {
        const res = await fetch('/forense/upload', { method:'POST', body: form });
        if(!res.ok) throw new Error('Falha no servidor');
        const j = await res.json();

        // resposta esperada:
        // { id, report_text, boxes: [{label, score, x,y,w,h}], filename, timestamp }
        lastAnalysis = j;
        renderAnalysis(j);
        addHistoryItem(j);
        downloadReport.disabled = false;
        downloadAnnotated.disabled = false;
    } catch (err) {
        console.error(err); alert('Erro ao analisar: ' + err.message);
    } finally {
        analyzeBtn.disabled = false; analyzeBtn.innerText = '🔎 Analisar imagem';
    }
};

function renderAnalysis(obj) {
    // report
    reportBox.innerText = obj.report_text || 'Nenhum texto gerado.';

    // evidences
    evidenceList.innerHTML = '';
    const boxes = obj.boxes || [];
    boxes.forEach((b, i)=> {
        const el = document.createElement('div');
        el.className = 'evidence-item';
        el.innerHTML = `<div class="evidence-label">${b.label} ${b.score?('· '+(Math.round(b.score*100))+'%'):''}</div>
                        <div>Coordenadas: ${b.x.toFixed(2)}, ${b.y.toFixed(2)} — ${b.w.toFixed(2)}x${b.h.toFixed(2)}</div>`;
        evidenceList.appendChild(el);
    });

    // draw boxes
    drawBoxesOnCanvas(boxes);
}

function drawBoxesOnCanvas(boxes) {
    clearOverlay();
    if(!previewImg || previewImg.style.display === 'none') return;
    const ctx = overlayCanvas.getContext('2d');
    const imgW = previewImg.naturalWidth, imgH = previewImg.naturalHeight;
    const dispW = previewImg.clientWidth, dispH = previewImg.clientHeight;
    const scaleX = dispW / imgW, scaleY = dispH / imgH;

    boxes.forEach(b => {
        const x = b.x * scaleX, y = b.y * scaleY, w = b.w * scaleX, h = b.h * scaleY;
        ctx.strokeStyle = 'rgba(255,165,0,0.95)';
        ctx.lineWidth = 2;
        ctx.strokeRect(x, y, w, h);
        ctx.fillStyle = 'rgba(255,165,0,0.95)';
        ctx.font = '12px Arial';
        ctx.fillText(`${b.label} ${b.score?('('+Math.round(b.score*100)+'%)'):''}`, x+6, y+14);
    });
}

// history
function addHistoryItem(obj) {
    const li = document.createElement('li');
    li.innerHTML = `<strong>${new Date(obj.timestamp).toLocaleString()}</strong> — ${obj.filename}
                    <div><button class="btn btn-sm btn-outline-primary" onclick="viewAnalysis('${obj.id}')">Ver</button></div>`;
    historyList.prepend(li);
}

// view analysis
window.viewAnalysis = async (id) => {
    try {
        const res = await fetch('/forense/analyze/' + id);
        const j = await res.json();
        previewImg.src = '/forense/image/' + j.filename;
        previewImg.style.display = 'block';
        setTimeout(()=> syncCanvas(), 150);
        renderAnalysis(j);
    } catch (err) { console.error(err); alert('Erro ao buscar análise.'); }
};

// downloads
downloadReport.onclick = ()=> {
    if(!lastAnalysis) return;
    const blob = new Blob([lastAnalysis.report_text || ''], {type:'text/plain;charset=utf-8'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${lastAnalysis.id}_relatorio.txt`;
    a.click();
};
downloadAnnotated.onclick = async ()=> {
    if(!lastAnalysis) return alert('Nenhuma análise disponível');
    // request annotated image from server
    const res = await fetch('/forense/annotated/' + lastAnalysis.id);
    if(!res.ok) return alert('Erro ao baixar imagem anotada');
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${lastAnalysis.id}_annotated.png`;
    a.click();
};

// init resize on image load
previewImg.addEventListener('load', ()=> {
    syncCanvas();
});
