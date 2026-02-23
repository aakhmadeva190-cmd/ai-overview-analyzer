import sqlite3
import httpx
import os
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="AI Overview Analyzer")

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "YOUR_N8N_WEBHOOK_URL_HERE")
DB_PATH = "results.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                query     TEXT NOT NULL,
                url       TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                ai_overview_text TEXT,
                entities  TEXT,
                gaps      TEXT,
                recommendations TEXT,
                status    TEXT DEFAULT 'ok'
            )
        """)
init_db()


def save_result(data: dict) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("""
            INSERT INTO analyses
              (query, url, timestamp, ai_overview_text, entities, gaps, recommendations, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("query"),
            data.get("url"),
            datetime.utcnow().isoformat(),
            data.get("ai_overview_text", ""),
            data.get("entities", ""),
            data.get("gaps", ""),
            data.get("recommendations", ""),
            data.get("status", "ok"),
        ))
        return cur.lastrowid


class AnalyzeRequest(BaseModel):
    query: str
    url: str


@app.post("/analyze")
async def analyze(req: AnalyzeRequest):
    if not req.query.strip() or not req.url.strip():
        raise HTTPException(400, "query and url are required")

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(N8N_WEBHOOK_URL, json={
                "query": req.query,
                "url": req.url,
            })
            r.raise_for_status()
            result = r.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "n8n timeout")
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"n8n error: {e.response.status_code}")
    except Exception as e:
        raise HTTPException(500, f"Error: {str(e)}")

    result["query"] = req.query
    result["url"] = req.url
    row_id = save_result(result)
    result["id"] = row_id
    return result


@app.get("/history")
def history(limit: int = 20):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>AI Overview Analyzer</title>
<style>
* { box-sizing: border-box; }
body { font-family: system-ui, sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; background: #f8f9fa; }
h1 { color: #1a1a2e; }
label { font-weight: 600; display: block; margin-top: 16px; }
input { width: 100%; padding: 10px; border: 1px solid #ccc; border-radius: 6px; font-size: 15px; margin-top: 4px; }
button { margin-top: 20px; padding: 12px 28px; background: #4f46e5; color: white; border: none; border-radius: 6px; font-size: 16px; cursor: pointer; }
button:hover { background: #3730a3; }
#result { margin-top: 30px; background: white; border-radius: 8px; padding: 24px; box-shadow: 0 1px 4px rgba(0,0,0,.1); display: none; }
.loading { color: #6b7280; font-style: italic; }
.section { margin-bottom: 20px; }
.section h3 { font-size: 14px; text-transform: uppercase; color: #6b7280; margin-bottom: 6px; }
.tag { display: inline-block; background: #e0e7ff; color: #3730a3; border-radius: 4px; padding: 2px 8px; margin: 2px; font-size: 13px; }
.gap { background: #fef3c7; border-left: 3px solid #f59e0b; padding: 8px 12px; margin: 6px 0; border-radius: 4px; }
.rec { background: #d1fae5; border-left: 3px solid #10b981; padding: 8px 12px; margin: 6px 0; border-radius: 4px; }
.no-ai { background: #fee2e2; border-left: 3px solid #ef4444; padding: 8px 12px; border-radius: 4px; }
.error { color: red; }
</style>
</head>
<body>
<h1>AI Overview Analyzer</h1>
<p>Enter a search query and page URL to get analysis and recommendations.</p>

<label>Search query</label>
<input id="query" placeholder="best crm for small business" />

<label>Page URL</label>
<input id="url" placeholder="https://example.com/page" />

<button id="btn" onclick="runAnalyze()">Analyze</button>

<div id="result"></div>

<script>
function runAnalyze() {
  var query = document.getElementById('query').value.trim();
  var url = document.getElementById('url').value.trim();
  var out = document.getElementById('result');

  if (!query || !url) {
    alert('Please fill in both fields');
    return;
  }

  out.style.display = 'block';
  out.innerHTML = '<p class="loading">Analyzing... (may take 20-40 seconds)</p>';
  document.getElementById('btn').disabled = true;

  var xhr = new XMLHttpRequest();
  xhr.open('POST', '/analyze', true);
  xhr.setRequestHeader('Content-Type', 'application/json');
  xhr.timeout = 90000;

  xhr.onload = function() {
    document.getElementById('btn').disabled = false;
    var data;
    try { data = JSON.parse(xhr.responseText); } catch(e) { out.innerHTML = '<p class="error">Parse error</p>'; return; }

    if (xhr.status !== 200) {
      out.innerHTML = '<p class="error">Error: ' + (data.detail || xhr.status) + '</p>';
      return;
    }

    var html = '<h2>Analysis result #' + data.id + '</h2>';

    if (data.status === 'no_ai_overview') {
      html += '<div class="no-ai">AI Overview not found for this query.</div>';
    } else {
      html += '<div class="section"><h3>AI Overview</h3><p>' + (data.ai_overview_text || '-') + '</p></div>';
    }

    if (data.entities) {
      var tags = data.entities.split(',').map(function(e) {
        return '<span class="tag">' + e.trim() + '</span>';
      }).join('');
      html += '<div class="section"><h3>Key entities</h3>' + tags + '</div>';
    }

    if (data.gaps) {
      var gaps = data.gaps.split('\\n').filter(Boolean).map(function(g) {
        return '<div class="gap">' + g + '</div>';
      }).join('');
      html += '<div class="section"><h3>Gaps</h3>' + gaps + '</div>';
    }

    if (data.recommendations) {
      var recs = data.recommendations.split('\\n').filter(Boolean).map(function(r) {
        return '<div class="rec">' + r + '</div>';
      }).join('');
      html += '<div class="section"><h3>Recommendations</h3>' + recs + '</div>';
    }

    out.innerHTML = html;
  };

  xhr.onerror = function() {
    document.getElementById('btn').disabled = false;
    out.innerHTML = '<p class="error">Network error</p>';
  };

  xhr.ontimeout = function() {
    document.getElementById('btn').disabled = false;
    out.innerHTML = '<p class="error">Timeout - try again</p>';
  };

  xhr.send(JSON.stringify({query: query, url: url}));
}
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def ui():
    return HTML
