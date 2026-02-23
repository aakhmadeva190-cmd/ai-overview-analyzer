# AI Overview Analyzer

Веб-сервис получает AI Overview из Google по поисковому запросу, извлекает ключевые сущности и факты, сравнивает их с содержимым указанной страницы, определяет gaps и формирует рекомендации для улучшения цитируемости в AI Overview. Пайплайн: FastAPI принимает `query + url` → вызывает n8n webhook → SerpAPI возвращает AI Overview → Jina.ai извлекает текст страницы → DeepSeek проводит gap-анализ → результат сохраняется в SQLite и возвращается пользователю.

**Способ получения AI Overview:** SerpAPI — возвращает структурированное поле `ai_overview` напрямую, без парсинга HTML. **Ограничения:** AI Overview показывается только для informational-запросов на английском Google, поэтому запросы и результаты анализа на английском языке — это техническое ограничение SerpAPI и Google, а не недоработка сервиса. Бесплатный план: 100 запросов в месяц.

## Запуск

```bash
git clone https://github.com/aakhmadeva190-cmd/ai-overview-analyzer
cd ai-overview-analyzer
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
N8N_WEBHOOK_URL="https://your.app.n8n.cloud/webhook/ai-overview-analyze" uvicorn main:app --reload
```

Открой **http://localhost:8000**. Для настройки n8n: импортируй `n8n_workflow.json`, вставь ключи SerpAPI и DeepSeek в соответствующие ноды, активируй workflow.

## Пример 1: best crm for small business → monday.com/crm

**AI Overview:** Zoho CRM (best overall), HubSpot (best free plan), Pipedrive (best for sales) — tools offer automation, contact management, and sales tracking.

**Key entities:** Zoho CRM, HubSpot, Pipedrive, automation, contact management, sales tracking

**Gaps:**
- monday.com is not mentioned in the AI Overview
- Page is promotional, lacks neutral comparison with competitors
- No "best for" category positioning for monday.com

**Recommendations:**
- Add a neutral comparison section with Zoho CRM, HubSpot, Pipedrive
- Position monday.com clearly: "best for visual project management"
- Add real small business use cases and success stories
- Expand integrations and automation section with specifics
- Add a pricing comparison table with competitors

## Пример 2: what is content marketing → contentmarketinginstitute.com

**AI Overview:** Content marketing is a strategic approach focused on creating valuable, relevant content to attract and retain a clearly defined audience, building brand authority rather than direct selling.

**Key entities:** content marketing, brand authority, audience retention, blogs, videos, social media

**Gaps:**
- Page lacks specific ROI metrics and measurement frameworks
- No examples of content marketing results from real brands
- B2B content marketing angle is underdeveloped

**Recommendations:**
- Add a section with content marketing KPIs: reach, engagement, conversion
- Include 2-3 real brand case studies with measurable results
- Add a dedicated B2B content marketing block
- Create a content format comparison (blog vs video vs podcast)
- Add a content strategy launch checklist

## Устойчивость

- Таймаут запроса к n8n: 60 секунд
- Если AI Overview отсутствует — возвращается `"status": "no_ai_overview"`
- Try/catch при парсинге ответа LLM
- HTTP коды ошибок: 400, 502, 504, 500
