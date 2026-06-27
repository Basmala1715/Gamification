"""
Real-world content grounding — fetches factual snippets from a curated
list of Alexandria/Egypt websites so trivia questions stay grounded in
real facts rather than LLM invention.

Direct port of notebook cell 8 — no logic changes.
"""
import random

import requests
from bs4 import BeautifulSoup

from app.groq_client import client, selected_model

WEBSITE_URLS_PLACES = [
    "https://www.egypttoursplus.com/visiting-alexandria-egypt/",
    "https://www.bibalex.org/en/default",
    "https://egymonuments.gov.eg/en/archaeological-sites/alexandria",
    "https://egymonuments.gov.eg/en/monuments/the-cemetery-of-shatby",
    "https://egymonuments.gov.eg/en/monuments/qaitbay-fort",
    "https://egymonuments.gov.eg/en/museums/alexandria-national-museum",
    "https://egymonuments.gov.eg/en/collections/alexandria",
    "https://egymonuments.gov.eg/en/museums/graeco-roman-museum",
    "https://egymonuments.gov.eg/en/news/eliyahu-hanavi-synagogue-in-alexandria-reopened",
    "https://egymonuments.gov.eg/en/news/opening-of-the-qaitbay-citadel-visitor-center-in-alexandria",
    "https://egymonuments.gov.eg/en/sunken-monuments/abu-qir-bay",
    "https://egymonuments.gov.eg/en/news/visit-of-the-thai-foreign-minister-to-greco-roman-museum-in-alexandria",
    "https://egymonuments.gov.eg/en/archaeological-sites/kom-el-dikka",
    "https://egymonuments.gov.eg/en/sunken-monuments/shatby",
    "https://egymonuments.gov.eg/en/sunken-monuments/mamoura-bay",
    "https://egymonuments.gov.eg/en/archaeological-sites/abu-mina-1",
    "https://egymonuments.gov.eg/en/discover-egyptian-treasure",
    "https://en.wikipedia.org/wiki/Montaza_Palace",
    "https://en.wikipedia.org/wiki/Citadel_of_Qaitbay",
    "https://en.wikipedia.org/wiki/Ras_El_Tin_Palace",
    "https://www.egypttoursgate.com/blog/egypt-travel-news/alexandria-aquarium-museum",
    "https://en.wikipedia.org/wiki/Mahatet_El_Raml",
    "https://egymonuments.gov.eg/en/museums/royal-jewelry-museum",
    "https://en.wikipedia.org/wiki/Catacombs_of_Kom_El_Shoqafa",
    "https://ar.wikipedia.org/wiki/%D8%B9%D9%85%D9%88%D8%AF_%D8%A7%D9%84%D8%B3%D9%88%D8%A7%D8%B1%D9%8A",
    "https://en.wikipedia.org/wiki/Alexandria_National_Museum",
    "https://www.cairoopera.org/en/theaters/alexandria-opera-house-sayed-darwish-theatre/",
    "https://en.wikipedia.org/wiki/San_Stefano_Grand_Plaza",
    "https://ar.wikipedia.org/wiki/%D8%AC%D8%B1%D9%8A%D9%86_%D8%A8%D9%84%D8%A7%D8%B2%D8%A7",
    "https://en.wikipedia.org/wiki/Alexandria_Corniche",
    "https://ar.wikipedia.org/wiki/%D9%85%D8%B3%D8%AC%D8%AF_%D8%A3%D8%A8%D9%88_%D8%A7%D9%84%D8%B9%D8%A8%D8%A7%D8%B3_%D8%A7%D9%84%D9%85%D8%B1%D8%B3%D9%8A",
    "https://ar.wikipedia.org/wiki/%D9%86%D8%B5%D8%A8_%D8%A7%D9%84%D8%AC%D9%86%D8%AF%D9%8A_%D8%A7%D9%84%D9%85%D8%AC%D9%87%D9%88%D9%84_(%D8%A7%D9%84%D8%A5%D8%B3%D9%83%D9%86%D8%AF%D8%B1%D9%8A%D8%A9)",
    "https://www.bibalex.org/alexmed/gastronomy/Eateries/Details.aspx?id=OWVuuxxm5GiAtDAfe39TOw%3D%3D",
    "https://www.roughguides.com/egypt/alexandria-mediterranean-coast-delta/alexandria/?utm_source=chatgpt.com",
    "https://www.roughguides.com/egypt/alexandria-mediterranean-coast-delta/?utm_source=chatgpt.com",
]


def _looks_arabic(text: str) -> bool:
    """Rough check: does this text contain a meaningful amount of Arabic script?"""
    arabic_chars = sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")
    return arabic_chars > 30  # a handful of Arabic words' worth


def _extract_main_text(html: str, max_chars: int = 1200) -> str:
    """
    Pulls readable factual text out of a real-world HTML page, dropping nav/
    header/footer/form/script noise. Prefers the meta description (usually a
    clean, pre-written summary) when present, falling back to the longest
    paragraph-like text blocks in the body otherwise.
    """
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "nav", "header", "footer", "form", "noscript"]):
        tag.decompose()

    meta = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )
    if meta and meta.get("content") and len(meta["content"].strip()) > 60:
        text = meta["content"].strip()
    else:
        # Only <p> and <li> — NOT <div>, since a div's get_text() also
        # includes all its nested <p> text, which would double-count it.
        candidates = soup.find_all(["p", "li"])
        chunks = [c.get_text(" ", strip=True) for c in candidates]
        chunks = [c for c in chunks if len(c) > 80]  # drop short nav/label junk
        text = " ".join(chunks)

    text = " ".join(text.split())  # collapse whitespace
    return text[:max_chars]


def _fetch_one_pass(urls: list, timeout: int = 8) -> list:
    """Fetches the given URLs once each, returns whatever snippets succeed."""
    snippets = []
    for url in urls:
        try:
            resp = requests.get(
                url,
                timeout=timeout,
                headers={"User-Agent": "Mozilla/5.0 (AlexandriaTriviaBot/1.0)"},
            )
            resp.raise_for_status()

            soup_title = BeautifulSoup(resp.text, "html.parser").find("title")
            title = soup_title.get_text(strip=True) if soup_title else url

            text = _extract_main_text(resp.text)

            if len(text) < 80:
                print(f"  ⚠️  Skipped (too little usable text): {url}")
                continue

            if _looks_arabic(text):
                text = _translate_to_english(text)
                if text is None:
                    print(f"  ⚠️  Skipped (Arabic translation failed): {url}")
                    continue
                translated_title = _translate_to_english(title)
                title = translated_title or title

            snippets.append({"topic": title, "summary": text, "url": url})
            print(f"  ✅ Fetched: {title}")

        except Exception as e:
            print(f"  ⚠️  Skipped ({type(e).__name__}: {e}): {url}")
            continue

    return snippets


def fetch_website_snippets(n_sources: int = 6, timeout: int = 8, min_required: int = 2):
    """
    Picks n_sources random URLs from WEBSITE_URLS_PLACES, fetches each,
    extracts a clean factual snippet, and returns a list of
    {"topic": <page title>, "summary": <text>, "url": <url>} dicts.

    If fewer than min_required snippets succeed, retries once with a fresh
    sample drawn from the URLs not already tried.
    """
    pool = list(WEBSITE_URLS_PLACES)
    chosen = random.sample(pool, min(n_sources, len(pool)))
    snippets = _fetch_one_pass(chosen, timeout=timeout)

    if len(snippets) < min_required:
        remaining = [u for u in pool if u not in chosen]
        if remaining:
            print(f"\n  Only {len(snippets)} snippet(s) succeeded — retrying with a fresh sample...\n")
            retry_n = min(n_sources, len(remaining))
            retry_urls = random.sample(remaining, retry_n)
            snippets += _fetch_one_pass(retry_urls, timeout=timeout)

    return snippets


def _translate_to_english(arabic_text: str, model: str = None) -> str:
    """
    Translates an Arabic factual snippet to English using Groq, so trivia
    questions stay in a single language. Returns None if translation fails
    (caller should skip that source rather than feed broken text to the game).
    """
    if model is None:
        model = selected_model

    try:
        response = client.chat.completions.create(
            model=model,
            max_tokens=400,
            temperature=0.2,
            messages=[
                {
                    "role": "system",
                    "content": "Translate the given Arabic text to clear, natural English. "
                    "Return ONLY the translation, no commentary, no notes.",
                },
                {"role": "user", "content": arabic_text},
            ],
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return None
