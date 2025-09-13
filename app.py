from flask import Flask, request, render_template_string, send_file, abort
import requests, csv, io, re, html, time, os
from bs4 import BeautifulSoup

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36")
HEADERS = {"User-Agent": UA}
try:
    import lxml  # 선택 사용
    SOUP_PARSER = "lxml"
except Exception:
    SOUP_PARSER = "html.parser"

def clean(s): return re.sub(r"\s+"," ", html.unescape(s or "")).strip()
def fetch(url):
    r = requests.get(url, headers=HEADERS, timeout=25, allow_redirects=True)
    r.raise_for_status(); return r.text

def extract_links(list_url):
    soup = BeautifulSoup(fetch(list_url), SOUP_PARSER)
    links, sels = [], ["ul.basic1 li dt a","ul.basic1 li a._searchListTitleAnchor","ul.basic1 li a"]
    for sel in sels:
        for a in soup.select(sel):
            if a.get("href"): links.append((a["href"], clean(a.get_text())))
        if links: break
    seen, uniq = set(), []
    for href, title in links:
        if href not in seen: uniq.append((href,title)); seen.add(href)
    return uniq

def has_answer_by(html_text, target_id):
    soup = BeautifulSoup(html_text, SOUP_PARSER)
    blocks = soup.select('[class*="answer"], [id*="answer"], .answer_area, .answerContent, .answer_wrap')
    t = target_id.lower()
    for b in blocks:
        if t in b.get_text(" ", strip=True).lower(): return True
        for a in b.select("a[href]"):
            if t in (a.get("href") or "").lower(): return True
    if t in html_text.lower(): return bool(blocks)
    return False

def crawl_page(list_url, target_id, sleep=1.0):
    rows = []
    for href, title in extract_links(list_url):
        try:
            qhtml = fetch(href)
        except Exception:
            time.sleep(sleep); continue
        if not has_answer_by(qhtml, target_id):
            soup = BeautifulSoup(qhtml, SOUP_PARSER)
            desc_el = soup.select_one('[class*="question"] [class*="content"], .questionContent, .c-heading__content')
            desc = clean(desc_el.get_text()) if desc_el else ""
            rows.append({"title": clean(title), "url": href, "summary": desc[:200]})
        time.sleep(sleep)
    return rows

HTML = """
<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/water.css@2/out/water.css">
<h2>지식iN 필터 (특정 아이디가 답변하지 않은 글만)</h2>
<form method="post" action="/crawl">
  <label>지식iN 검색 리스트 URL</label>
  <input name="url" type="url" size="80" required
    value="https://kin.naver.com/search/list.naver?query=%EB%B0%9C%ED%86%B5%EC%A6%9D&page=3">
  <label>제외할 답변자 ID</label>
  <input name="target_id" value="pogni510" required>
  <button type="submit">실행 → CSV 다운로드</button>
</form>
<p style="color:#666">공개 페이지만 대상. 요청은 1초 간격으로 처리합니다.</p>
"""

app = Flask(__name__)

@app.get("/")
def index(): return render_template_string(HTML)

@app.post("/crawl")
def run():
    url = request.form.get("url","").strip()
    tid = request.form.get("target_id","").strip()
    if not (url and tid): abort(400)
    rows = crawl_page(url, tid, sleep=1.0)
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=["title","url","summary"])
    w.writeheader(); w.writerows(rows); buf.seek(0)
    return send_file(io.BytesIO(buf.getvalue().encode("utf-8-sig")),
        mimetype="text/csv", as_attachment=True, download_name=f"kin_no_{tid}.csv")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT","5000")))
