// Delegacia 5.0 - Prediction & Charts JavaScript

let chartProbabilidade = null;
let chartRisco = null;

// Submissão do formulário
document.getElementById('predictionForm').addEventListener('submit', function(e) {
    e.preventDefault();
    
    // Obter valores do formulário
    const cidade = document.getElementById('cidade').value;
    const bairro = document.getElementById('bairro').value;
    const data = document.getElementById('data').value;
    const dia_semana = document.getElementById('dia_semana').value;
    const hora = document.getElementById('hora').value;
    
    // Obter crimes selecionados (multi-select)
    const crimesSelect = document.getElementById('crimes');
    const crimes = Array.from(crimesSelect.selectedOptions).map(option => option.value);
    
    // Validação
    if (!cidade) {
        showNotification('Por favor, selecione uma cidade!', 'warning');
        return;
    }
    
    // Preparar dados para envio
    const requestData = {
        cidade: cidade,
        bairro: bairro || null,
        crimes: crimes.length > 0 ? crimes : [],
        data: data || null,
        dia_semana: dia_semana || null,
        hora: hora ? parseInt(hora) : null
    };
    
    // Mostrar loading
    document.getElementById('loadingSpinner').style.display = 'block';
    document.getElementById('resultsArea').style.display = 'none';
    
    // Fazer requisição
    fetch('/api/predict', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(requestData)
    })
    .then(response => response.json())
    .then(data => {
        // Esconder loading
        document.getElementById('loadingSpinner').style.display = 'none';
        
        if (data.success) {
            // Exibir resultados
            displayResults(data);
            
            // Scroll suave para resultados
            document.getElementById('resultsArea').scrollIntoView({ 
                behavior: 'smooth', 
                block: 'start' 
            });
        } else {
            showNotification('Erro ao processar predição: ' + data.error, 'danger');
        }
    })
    .catch(error => {
        document.getElementById('loadingSpinner').style.display = 'none';
        console.error('Erro:', error);
        showNotification('Erro ao conectar com o servidor!', 'danger');
    });
});

// Função para exibir resultados
function displayResults(data) {
    const resultsArea = document.getElementById('resultsArea');
    resultsArea.style.display = 'block';
    resultsArea.classList.add('fade-in');
    
    // Exibir filtros aplicados
    displayFiltros(data.filtros);
    
    // Exibir tabela de resultados
    displayTable(data.resultados);
    
    // Criar gráficos
    createCharts(data.resultados);
}

// Exibir filtros aplicados
function displayFiltros(filtros) {
    const filtrosDiv = document.getElementById('filtrosAplicados');
    filtrosDiv.innerHTML = `
        <div class="col-md-3">
            <strong>Cidade:</strong><br>
            <span class="text-primary">${filtros.cidade}</span>
        </div>
        <div class="col-md-3">
            <strong>Bairro:</strong><br>
            <span class="text-primary">${filtros.bairro || 'Todos'}</span>
        </div>
        <div class="col-md-3">
            <strong>Dia da Semana:</strong><br>
            <span class="text-primary">${filtros.dia_semana || 'Não especificado'}</span>
        </div>
        <div class="col-md-3">
            <strong>Hora:</strong><br>
            <span class="text-primary">${filtros.hora}h</span>
        </div>
    `;
}

// Exibir tabela de resultados
function displayTable(resultados) {
    const tbody = document.getElementById('resultsTableBody');
    tbody.innerHTML = '';
    
    resultados.forEach((item, index) => {
        const row = document.createElement('tr');
        
        // Determinar cor da linha baseado no risco
        let rowClass = '';
        if (item.risco === 'Alto') {
            rowClass = 'table-danger';
        } else if (item.risco === 'Médio') {
            rowClass = 'table-warning';
        } else {
            rowClass = 'table-success';
        }
        
        row.className = rowClass;
        row.innerHTML = `
            <td><strong>${index + 1}</strong></td>
            <td><strong>${item.crime}</strong></td>
            <td>
                <span class="${getRiscoBadgeClass(item.risco)}">
                    ${item.risco}
                </span>
            </td>
            <td>
                <div class="progress" style="height: 25px;">
                    <div class="progress-bar ${getProgressBarClass(item.probabilidade)}" 
                         role="progressbar" 
                         style="width: ${item.probabilidade}%"
                         aria-valuenow="${item.probabilidade}" 
                         aria-valuemin="0" 
                         aria-valuemax="100">
                        ${item.probabilidade}%
                    </div>
                </div>
            </td>
            <td>${item.quantidade_estimada.toFixed(1)}</td>
        `;
        
        tbody.appendChild(row);
    });
}

// Função para obter classe da barra de progresso
function getProgressBarClass(probabilidade) {
    if (probabilidade >= 70) return 'bg-danger';
    if (probabilidade >= 40) return 'bg-warning';
    return 'bg-success';
}

// Criar gráficos
function createCharts(resultados) {
    // Preparar dados
    const labels = resultados.map(r => r.crime);
    const probabilidades = resultados.map(r => r.probabilidade);
    const riscos = resultados.map(r => r.risco);
    
    // Contar riscos
    const riscoCount = {
        'Baixo': riscos.filter(r => r === 'Baixo').length,
        'Médio': riscos.filter(r => r === 'Médio').length,
        'Alto': riscos.filter(r => r === 'Alto').length
    };
    
    // Gráfico de Barras - Probabilidade
    const ctxBar = document.getElementById('chartProbabilidade').getContext('2d');
    
    // Destruir gráfico anterior se existir
    if (chartProbabilidade) {
        chartProbabilidade.destroy();
    }
    
    chartProbabilidade = new Chart(ctxBar, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Probabilidade (%)',
                data: probabilidades,
                backgroundColor: probabilidades.map(p => {
                    if (p >= 70) return 'rgba(220, 53, 69, 0.7)';
                    if (p >= 40) return 'rgba(255, 193, 7, 0.7)';
                    return 'rgba(25, 135, 84, 0.7)';
                }),
                borderColor: probabilidades.map(p => {
                    if (p >= 70) return 'rgba(220, 53, 69, 1)';
                    if (p >= 40) return 'rgba(255, 193, 7, 1)';
                    return 'rgba(25, 135, 84, 1)';
                }),
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    display: false
                },
                title: {
                    display: true,
                    text: 'Probabilidade de Ocorrência por Tipo de Crime',
                    font: {
                        size: 14,
                        weight: 'bold'
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: function(value) {
                            return value + '%';
                        }
                    }
                }
            }
        }
    });
    
    // Gráfico de Pizza - Distribuição de Risco
    const ctxPie = document.getElementById('chartRisco').getContext('2d');
    
    // Destruir gráfico anterior se existir
    if (chartRisco) {
        chartRisco.destroy();
    }
    
    chartRisco = new Chart(ctxPie, {
        type: 'pie',
        data: {
            labels: ['Baixo Risco', 'Médio Risco', 'Alto Risco'],
            datasets: [{
                data: [riscoCount['Baixo'], riscoCount['Médio'], riscoCount['Alto']],
                backgroundColor: [
                    'rgba(25, 135, 84, 0.7)',
                    'rgba(255, 193, 7, 0.7)',
                    'rgba(220, 53, 69, 0.7)'
                ],
                borderColor: [
                    'rgba(25, 135, 84, 1)',
                    'rgba(255, 193, 7, 1)',
                    'rgba(220, 53, 69, 1)'
                ],
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'bottom'
                },
                title: {
                    display: true,
                    text: 'Distribuição de Níveis de Risco',
                    font: {
                        size: 14,
                        weight: 'bold'
                    }
                }
            }
        }
    });
}
