document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('researchForm');
    const loading = document.getElementById('loading');
    const results = document.getElementById('results');
    const error = document.getElementById('error');
    const searchBtn = document.getElementById('searchBtn');

    // Обработка отправки формы
    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const topic = document.getElementById('topic').value;
        const numSources = parseInt(document.getElementById('numSources').value);
        
        if (!topic.trim()) {
            showError('Пожалуйста, введите тему исследования');
            return;
        }
        
        // Показываем загрузку, скрываем результаты и ошибки
        loading.classList.remove('hidden');
        results.classList.add('hidden');
        error.classList.add('hidden');
        searchBtn.disabled = true;
        searchBtn.textContent = '⏳ Обработка...';
        
        try {
            const response = await fetch('/api/research', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    topic: topic,
                    num_sources: numSources
                })
            });
            
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Произошла ошибка при обработке запроса');
            }
            
            displayResults(data);
            
        } catch (err) {
            showError('Ошибка: ' + err.message);
        } finally {
            loading.classList.add('hidden');
            searchBtn.disabled = false;
            searchBtn.textContent = '🔍 Найти материалы';
        }
    });
    
    // Переключение вкладок
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(btn => {
        btn.addEventListener('click', function() {
            const targetTab = this.getAttribute('data-tab');
            
            // Убираем активный класс со всех кнопок и контента
            tabButtons.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            // Добавляем активный класс к выбранным
            this.classList.add('active');
            document.getElementById(targetTab + 'Tab').classList.add('active');
        });
    });
    
    function displayResults(data) {
        // Отображаем тему
        document.getElementById('topicDisplay').textContent = `Тема: "${data.topic}"`;
        
        // Отображаем суммаризации
        displaySummaries(data.summaries);
        
        // Отображаем структуру
        displayStructure(data.structure);
        
        // Отображаем библиографию
        displayBibliography(data.bibliography);
        
        // Показываем результаты
        results.classList.remove('hidden');
        
        // Прокручиваем к результатам
        results.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    
    function displaySummaries(summaries) {
        const container = document.getElementById('summariesContent');
        container.innerHTML = '';
        
        if (!summaries || summaries.length === 0) {
            container.innerHTML = '<p>Источники не найдены</p>';
            return;
        }
        
        summaries.forEach((item, index) => {
            const card = document.createElement('div');
            card.className = 'summary-card';
            
            const source = item.source;
            const summary = item.summary || 'Резюме недоступно';
            const keyPoints = item.key_points || [];
            const quotes = item.quotes || [];
            
            let html = `
                <h3>${index + 1}. ${source.title || 'Без названия'}</h3>
            `;
            
            if (source.link && source.link !== '#') {
                html += `<a href="${source.link}" target="_blank" rel="noopener noreferrer">🔗 Открыть источник</a>`;
            }
            
            html += `
                <div class="summary-text">
                    <strong>Резюме:</strong> ${summary}
                </div>
            `;
            
            if (keyPoints.length > 0) {
                html += `
                    <div class="key-points">
                        <h4>Ключевые тезисы:</h4>
                        <ul>
                            ${keyPoints.map(point => `<li>${point}</li>`).join('')}
                        </ul>
                    </div>
                `;
            }
            
            if (quotes.length > 0) {
                html += `
                    <div class="quotes">
                        <h4>Важные цитаты:</h4>
                        ${quotes.map(quote => `<blockquote>${quote}</blockquote>`).join('')}
                    </div>
                `;
            }
            
            card.innerHTML = html;
            container.appendChild(card);
        });
    }
    
    function displayStructure(structure) {
        const list = document.getElementById('structureList');
        list.innerHTML = '';
        
        if (!structure || structure.length === 0) {
            list.innerHTML = '<li>Структура не сгенерирована</li>';
            return;
        }
        
        structure.forEach(item => {
            // Поддерживаем как старый формат (строки), так и новый (объекты)
            let title, description;
            if (typeof item === 'object' && item.title) {
                title = item.title;
                description = item.description || '';
            } else {
                title = item;
                description = '';
            }
            
            const li = document.createElement('li');
            li.className = 'structure-item';
            
            // Определяем уровень вложенности по нумерации для отступов
            const match = title.match(/^(\d+\.?\d*\.?\d*)/);
            let level = 0;
            if (match) {
                level = (match[1].match(/\./g) || []).length;
            }
            
            // Применяем единый стиль через классы
            if (level === 0) {
                li.classList.add('structure-level-0');
            } else if (level === 1) {
                li.classList.add('structure-level-1');
            } else {
                li.classList.add('structure-level-2');
            }
            
            // Создаем HTML с названием и описанием
            if (description) {
                li.innerHTML = `
                    <div class="structure-title">${escapeHtml(title)}</div>
                    <div class="structure-description">${escapeHtml(description)}</div>
                `;
            } else {
                li.innerHTML = `<div class="structure-title">${escapeHtml(title)}</div>`;
            }
            
            list.appendChild(li);
        });
    }
    
    function displayBibliography(bibliography) {
        const list = document.getElementById('bibliographyList');
        list.innerHTML = '';
        
        if (!bibliography || bibliography.length === 0) {
            list.innerHTML = '<li>Библиография пуста</li>';
            return;
        }
        
        bibliography.forEach((item, index) => {
            const li = document.createElement('li');
            li.className = 'bibliography-item';
            
            // Извлекаем URL из текста для создания ссылки (APA 7 формат)
            // Ищем URL в конце строки или после точки
            const urlMatch = item.match(/(https?:\/\/[^\s]+)/);
            if (urlMatch) {
                const url = urlMatch[1];
                const textBeforeUrl = item.substring(0, item.indexOf(url));
                
                li.innerHTML = `
                    <span>${escapeHtml(textBeforeUrl.trim())}</span>
                    <a href="${url}" target="_blank" rel="noopener noreferrer" class="bib-link">${url}</a>
                `;
            } else {
                li.textContent = item;
            }
            
            list.appendChild(li);
        });
    }
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    function showError(message) {
        error.textContent = message;
        error.classList.remove('hidden');
        error.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
});
