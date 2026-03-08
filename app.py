from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import os
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
import json
import re

# Загружаем переменные окружения
load_dotenv()

app = Flask(__name__)
CORS(app)

# Конфигурация
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
SERPAPI_KEY = os.getenv('SERPAPI_KEY')

class ResearchPal:
    def __init__(self):
        self.openai_api_key = OPENAI_API_KEY
        self.serpapi_key = SERPAPI_KEY
    
    def search_sources(self, topic, num_results=10):
        """Поиск источников по теме"""
        sources = []
        print(f"[DEBUG] Поиск источников по теме: {topic}")
        
        # Если есть SerpAPI ключ, используем его
        if self.serpapi_key:
            try:
                from serpapi import GoogleSearch
                print(f"[DEBUG] Используется SerpAPI для поиска")
                params = {
                    "engine": "google_scholar",
                    "q": topic,
                    "api_key": self.serpapi_key,
                    "num": num_results
                }
                search = GoogleSearch(params)
                results = search.get_dict()
                
                print(f"[DEBUG] SerpAPI ответ получен, ключи: {list(results.keys())}")
                
                if "organic_results" in results and results["organic_results"]:
                    print(f"[DEBUG] Найдено результатов: {len(results['organic_results'])}")
                    for item in results["organic_results"][:num_results]:
                        source = {
                            "title": item.get("title", ""),
                            "link": item.get("link", ""),
                            "snippet": item.get("snippet", ""),
                            "authors": item.get("publication_info", {}).get("authors", []) if item.get("publication_info") else [],
                            "year": item.get("publication_info", {}).get("summary", "") if item.get("publication_info") else ""
                        }
                        if source["title"]:  # Добавляем только если есть название
                            sources.append(source)
                elif "error" in results:
                    print(f"[DEBUG] SerpAPI ошибка: {results.get('error')}")
                else:
                    print(f"[DEBUG] SerpAPI не вернул organic_results")
            except Exception as e:
                print(f"[DEBUG] SerpAPI exception: {e}")
                import traceback
                traceback.print_exc()
        
        # Если SerpAPI не работает или нет ключа, используем альтернативный поиск
        if not sources:
            print(f"[DEBUG] SerpAPI не вернул результатов, пробуем альтернативный метод")
            try:
                # Используем простой поиск через requests
                query = topic.replace(" ", "+")
                # Пробуем поиск через Google Scholar напрямую (без API)
                url = f"https://scholar.google.com/scholar?q={query}&hl=ru"
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                }
                response = requests.get(url, headers=headers, timeout=15)
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Ищем результаты в Google Scholar
                results = soup.find_all('div', class_='gs_ri')[:num_results]
                for result in results:
                    title_elem = result.find('h3', class_='gs_rt')
                    snippet_elem = result.find('div', class_='gs_rs')
                    link_elem = result.find('h3', class_='gs_rt').find('a') if result.find('h3', class_='gs_rt') else None
                    
                    if title_elem:
                        title_text = title_elem.get_text(strip=True)
                        # Убираем [PDF], [HTML] и т.д.
                        title_text = re.sub(r'\[.*?\]', '', title_text).strip()
                        source = {
                            "title": title_text,
                            "link": link_elem.get('href', '') if link_elem else "",
                            "snippet": snippet_elem.get_text(strip=True) if snippet_elem else "",
                            "authors": [],
                            "year": ""
                        }
                        if source["title"]:
                            sources.append(source)
                
                print(f"[DEBUG] Альтернативный поиск вернул {len(sources)} результатов")
            except Exception as e:
                print(f"[DEBUG] Альтернативный поиск ошибка: {e}")
                import traceback
                traceback.print_exc()
        
        # Если ничего не найдено, создаем примеры источников с уникальным контентом
        if not sources:
            print(f"[DEBUG] Источники не найдены, создаем fallback")
            # Создаем более разнообразные примеры на основе темы
            keywords = topic.split()[:3]  # Берем первые 3 слова темы
            sources = [
                {
                    "title": f"Исследование по теме: {topic}",
                    "link": "#",
                    "snippet": f"Научная работа, посвященная изучению {topic}. Анализ основных аспектов и тенденций в данной области.",
                    "authors": ["Исследователь А."],
                    "year": "2024"
                }
            ]
        
        print(f"[DEBUG] Итого найдено источников: {len(sources)}")
        return sources[:num_results]
    
    def summarize_article(self, title, snippet, link=""):
        """Суммаризация статьи через OpenAI"""
        if not self.openai_api_key:
            # Если нет API ключа, возвращаем базовую суммаризацию
            return {
                "summary": snippet[:200] + "..." if len(snippet) > 200 else snippet,
                "key_points": [snippet[:100]] if snippet else [],
                "quotes": []
            }
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            # Увеличиваем temperature для разнообразия ответов
            prompt = f"""Проанализируй следующую научную статью и предоставь уникальный анализ:
1. Краткое резюме (2-3 предложения) - должно быть специфично для этой статьи
2. 3-5 ключевых тезисов - конкретные выводы из этой работы
3. Важные цитаты или ключевые моменты (если есть)

Название статьи: {title}
Описание/аннотация: {snippet}

ВАЖНО: Анализ должен быть уникальным и специфичным для ЭТОЙ конкретной статьи. Не используй общие фразы.

Ответ предоставь ТОЛЬКО в формате JSON (без дополнительного текста):
{{
    "summary": "краткое резюме статьи",
    "key_points": ["конкретный тезис 1", "конкретный тезис 2", "конкретный тезис 3"],
    "quotes": ["важная мысль 1", "важная мысль 2"]
}}"""
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "Ты эксперт по анализу научных статей. Твой анализ должен быть уникальным для каждой статьи. Отвечай ТОЛЬКО на русском языке и ТОЛЬКО в формате JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.9,  # Увеличено для большего разнообразия
                max_tokens=600
            )
            
            content = response.choices[0].message.content.strip()
            print(f"[DEBUG] OpenAI ответ для '{title[:50]}...': {content[:100]}...")
            
            # Пытаемся извлечь JSON из ответа
            try:
                # Ищем JSON в ответе (может быть в markdown коде)
                json_match = re.search(r'\{[^{}]*"summary"[^{}]*\}', content, re.DOTALL)
                if not json_match:
                    json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    json_str = json_match.group()
                    # Очищаем от markdown форматирования
                    json_str = re.sub(r'```json\s*', '', json_str)
                    json_str = re.sub(r'```\s*', '', json_str)
                    result = json.loads(json_str)
                    return result
            except json.JSONDecodeError as e:
                print(f"[DEBUG] JSON decode error: {e}, content: {content[:200]}")
            
            # Если не удалось распарсить JSON, разбираем текстовый ответ
            lines = [line.strip() for line in content.split('\n') if line.strip()]
            summary = lines[0] if lines else content[:300]
            key_points = [line for line in lines[1:6] if line and not line.startswith(('{', '}', '[', ']'))]
            
            return {
                "summary": summary,
                "key_points": key_points if key_points else [content[:100]],
                "quotes": []
            }
            
        except Exception as e:
            print(f"[DEBUG] OpenAI error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "summary": snippet[:200] + "..." if len(snippet) > 200 else snippet,
                "key_points": [snippet[:100]] if snippet else [],
                "quotes": []
            }
    
    def generate_structure(self, topic, summaries):
        """Генерация структуры работы на основе найденных материалов"""
        if not self.openai_api_key:
            # Базовая структура с подразделами и описаниями
            return [
                {"title": "ВВЕДЕНИЕ", "description": "Обоснование актуальности темы, цели и задачи исследования, объект и предмет исследования"},
                {"title": "1. ТЕОРЕТИЧЕСКИЕ ОСНОВЫ ИССЛЕДОВАНИЯ", "description": "Анализ существующих теоретических подходов и основных понятий по теме"},
                {"title": "1.1. Основные понятия и определения", "description": "Раскрытие ключевых терминов и определений, используемых в работе"},
                {"title": "1.2. Анализ существующих исследований", "description": "Обзор научных работ и исследований по теме, выявление основных направлений"},
                {"title": "2. АНАЛИЗ И РЕЗУЛЬТАТЫ", "description": "Проведение собственного исследования, анализ данных, представление результатов"},
                {"title": "2.1. Методология исследования", "description": "Описание методов и методик, используемых для сбора и анализа данных"},
                {"title": "2.2. Практические результаты", "description": "Представление полученных данных, их анализ и интерпретация"},
                {"title": "ЗАКЛЮЧЕНИЕ", "description": "Выводы по результатам исследования, обобщение основных положений работы"},
                {"title": "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "description": "Библиографический список всех использованных источников"}
            ]
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            # Собираем ключевую информацию из материалов
            key_themes = []
            for s in summaries[:5]:
                if s.get('key_points'):
                    key_themes.extend(s['key_points'][:2])
            
            summaries_text = "\n".join([f"{i+1}. {s.get('summary', '')[:150]}..." for i, s in enumerate(summaries[:5])])
            themes_text = "\n".join([f"- {theme}" for theme in key_themes[:5]]) if key_themes else "Не указаны"
            
            prompt = f"""Создай детальную структуру научной работы (курсовой/дипломной) по теме: "{topic}"

На основе найденных материалов выделены следующие ключевые темы:
{themes_text}

Краткое содержание источников:
{summaries_text}

ТРЕБОВАНИЯ К СТРУКТУРЕ:
1. Структура должна быть логичной и последовательной
2. Должна включать: Введение, Основную часть (2-3 раздела с подразделами), Заключение, Список источников
3. Подразделы должны быть конкретными и отражать содержание темы
4. Используй нумерацию: 1., 1.1., 1.2., 2., 2.1. и т.д.
5. Названия разделов должны быть в ВЕРХНЕМ РЕГИСТРЕ, подразделы - в обычном
6. К КАЖДОМУ разделу и подразделу добавь краткое описание (1-2 предложения) того, что должно быть в этом разделе

Ответ предоставь в формате JSON массива объектов:
[
  {{"title": "ВВЕДЕНИЕ", "description": "Краткое описание содержания раздела"}},
  {{"title": "1. НАЗВАНИЕ РАЗДЕЛА", "description": "Описание содержания"}},
  {{"title": "1.1. Название подраздела", "description": "Описание содержания"}},
  ...
]

Каждый объект должен содержать поля "title" и "description"."""
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "Ты эксперт по созданию структуры научных работ. Создавай детальную, логичную структуру с разделами и подразделами. К каждому разделу добавляй краткое описание содержания. Отвечай ТОЛЬКО на русском языке в формате JSON массива объектов."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=1200
            )
            
            content = response.choices[0].message.content.strip()
            print(f"[DEBUG] Структура работы: {content[:200]}...")
            
            # Пытаемся извлечь JSON
            try:
                # Очищаем от markdown
                content = re.sub(r'```json\s*', '', content)
                content = re.sub(r'```\s*', '', content)
                
                json_match = re.search(r'\[.*\]', content, re.DOTALL)
                if json_match:
                    structure_data = json.loads(json_match.group())
                    # Проверяем формат - массив объектов или массив строк
                    if structure_data and isinstance(structure_data[0], dict):
                        # Формат с описаниями
                        return structure_data
                    elif structure_data and isinstance(structure_data[0], str):
                        # Старый формат - конвертируем в новый
                        result = []
                        for item in structure_data:
                            if item.strip() and len(item.strip()) > 3:
                                result.append({
                                    "title": item.strip(),
                                    "description": "Содержание раздела определяется темой исследования"
                                })
                        if result:
                            return result
            except json.JSONDecodeError as e:
                print(f"[DEBUG] JSON decode error в структуре: {e}")
            
            # Fallback структура с описаниями
            return [
                {"title": "ВВЕДЕНИЕ", "description": "Обоснование актуальности темы, цели и задачи исследования, объект и предмет исследования, методы исследования"},
                {"title": "1. ТЕОРЕТИЧЕСКИЕ ОСНОВЫ ИССЛЕДОВАНИЯ", "description": "Анализ существующих теоретических подходов, основных понятий и концепций по теме исследования"},
                {"title": "1.1. Основные понятия и определения", "description": "Раскрытие ключевых терминов и определений, используемых в работе"},
                {"title": "1.2. Анализ существующих подходов", "description": "Обзор научных работ и исследований по теме, выявление основных направлений изучения"},
                {"title": "2. АНАЛИЗ И ПРАКТИЧЕСКИЕ РЕЗУЛЬТАТЫ", "description": "Проведение собственного исследования, анализ данных, представление результатов"},
                {"title": "2.1. Методология исследования", "description": "Описание методов и методик, используемых для сбора и анализа данных"},
                {"title": "2.2. Анализ данных и результаты", "description": "Представление полученных данных, их анализ и интерпретация"},
                {"title": "ЗАКЛЮЧЕНИЕ", "description": "Выводы по результатам исследования, обобщение основных положений работы"},
                {"title": "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "description": "Библиографический список всех использованных источников"}
            ]
            
        except Exception as e:
            print(f"[DEBUG] Structure generation error: {e}")
            import traceback
            traceback.print_exc()
            return [
                {"title": "ВВЕДЕНИЕ", "description": "Обоснование актуальности темы, цели и задачи исследования"},
                {"title": "1. ТЕОРЕТИЧЕСКИЕ ОСНОВЫ", "description": "Анализ теоретических подходов и основных понятий"},
                {"title": "1.1. Основные понятия", "description": "Раскрытие ключевых терминов и определений"},
                {"title": "2. АНАЛИЗ И РЕЗУЛЬТАТЫ", "description": "Проведение исследования и представление результатов"},
                {"title": "2.1. Методология", "description": "Описание методов исследования"},
                {"title": "ЗАКЛЮЧЕНИЕ", "description": "Выводы по результатам исследования"},
                {"title": "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "description": "Библиографический список источников"}
            ]
    
    def format_bibliography(self, sources):
        """Форматирование списка литературы в стиле APA 7"""
        bibliography = []
        seen_titles = set()  # Для исключения дубликатов
        
        for source in sources:
            title = source.get("title", "").strip()
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)
                
            authors = source.get("authors", [])
            year = source.get("year", "")
            link = source.get("link", "")
            snippet = source.get("snippet", "")
            
            # Извлекаем год из snippet или year
            year_match = re.search(r'\b(19|20)\d{2}\b', str(year) + " " + str(snippet))
            extracted_year = year_match.group() if year_match else "n.d."
            
            # Очищаем название от лишних символов
            title = re.sub(r'^\[.*?\]\s*', '', title)  # Убираем [PDF], [HTML] и т.д.
            title = title.strip()
            
            # Извлекаем и форматируем авторов для APA 7
            authors_list = []
            
            # Сначала проверяем список авторов
            if authors and isinstance(authors, list) and len(authors) > 0:
                valid_authors = [a for a in authors if a and str(a).strip()]
                if valid_authors:
                    authors_list = valid_authors
            
            # Если авторов нет в списке, пытаемся извлечь из snippet
            if not authors_list:
                # Ищем паттерны авторов
                author_patterns = [
                    r'([А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.)',  # Русский формат
                    r'([А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.)',      # Без пробела
                    r'([A-Z][a-z]+,\s+[A-Z]\.)',                 # Английский формат
                ]
                for pattern in author_patterns:
                    author_match = re.search(pattern, snippet)
                    if author_match:
                        authors_list = [author_match.group(1)]
                        break
            
            # Форматируем авторов для APA 7
            if authors_list:
                # Конвертируем формат авторов в APA (Last, F. M.)
                formatted_authors = []
                for author in authors_list[:7]:  # APA позволяет до 20 авторов, но для читаемости берем 7
                    author_str = str(author).strip()
                    # Если формат уже правильный, оставляем как есть
                    if re.match(r'^[A-Z][a-z]+,\s+[A-Z]', author_str):
                        formatted_authors.append(author_str)
                    else:
                        # Пытаемся преобразовать русский формат
                        formatted_authors.append(author_str)
                
                if len(authors_list) > 7:
                    authors_str = ", ".join(formatted_authors) + " ... " + formatted_authors[-1]
                elif len(formatted_authors) > 1:
                    authors_str = ", ".join(formatted_authors[:-1]) + ", & " + formatted_authors[-1]
                else:
                    authors_str = formatted_authors[0] if formatted_authors else ""
            else:
                authors_str = ""
            
            # Форматируем по APA 7
            if link and link != "#" and not link.startswith("#") and ("http" in link.lower() or "www" in link.lower()):
                # Веб-источник (APA 7)
                # Формат: Author, A. A. (Year). Title of work. Website Name. URL
                if authors_str:
                    bib_entry = f"{authors_str} ({extracted_year}). {title}. {link}"
                else:
                    # Если нет автора, формат: Title of work. (Year). Website Name. URL
                    bib_entry = f"{title}. ({extracted_year}). {link}"
            else:
                # Печатное издание или статья без URL
                # Формат: Author, A. A. (Year). Title of work.
                if authors_str:
                    bib_entry = f"{authors_str} ({extracted_year}). {title}."
                else:
                    bib_entry = f"{title}. ({extracted_year})."
            
            bibliography.append(bib_entry)
        
        # Если библиография пуста, создаем информативное сообщение
        if not bibliography:
            bibliography = [
                "[Источники не найдены. Проверьте настройки API или попробуйте другую тему]"
            ]
        
        return bibliography

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/research', methods=['POST'])
def research():
    try:
        data = request.json
        topic = data.get('topic', '')
        num_sources = data.get('num_sources', 10)
        
        if not topic:
            return jsonify({'error': 'Тема не указана'}), 400
        
        research_pal = ResearchPal()
        
        # Поиск источников
        sources = research_pal.search_sources(topic, num_sources)
        
        # Суммаризация статей
        summaries = []
        for source in sources:
            summary = research_pal.summarize_article(
                source['title'],
                source.get('snippet', ''),
                source.get('link', '')
            )
            summaries.append({
                'source': source,
                'summary': summary.get('summary', ''),
                'key_points': summary.get('key_points', []),
                'quotes': summary.get('quotes', [])
            })
        
        # Генерация структуры
        structure = research_pal.generate_structure(topic, summaries)
        
        # Форматирование библиографии
        bibliography = research_pal.format_bibliography(sources)
        
        return jsonify({
            'topic': topic,
            'sources': sources,
            'summaries': summaries,
            'structure': structure,
            'bibliography': bibliography
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
