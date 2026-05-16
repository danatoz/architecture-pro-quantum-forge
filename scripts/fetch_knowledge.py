import requests
import json
import os
import re
import time
from bs4 import BeautifulSoup

API_URL = "https://starwars.fandom.com/api.php"

PAGES = [
    "Luke Skywalker", "Darth Vader", "Leia Organa", "Han Solo",
    "Palpatine", "Obi-Wan Kenobi", "Yoda", "Chewbacca",
    "R2-D2", "C-3PO", "Anakin Skywalker", "Padmé Amidala",
    "Kylo Ren", "Poe Dameron", "Lando Calrissian", "Boba Fett",
    "Mace Windu", "Darth Maul", "Qui-Gon Jinn", "Rey",
    "Tatooine", "Alderaan", "Coruscant", "Endor",
    "Hoth", "Dagobah", "Naboo", "Mustafar",
    "Kashyyyk", "Bespin", "Jakku", "Yavin IV",
    "Death Star", "Millennium Falcon", "Lightsaber",
    "TIE fighter", "Star Destroyer", "Blaster",
    "Stormtrooper", "Droid", "Hyperdrive",
    "Finn", "Dooku", "General Grievous", "Jabba the Hutt",
]

OUTPUT_DIR = "raw_docs"

def strip_html(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(["script", "style", "table", "figure", "aside", "nav"]):
        tag.decompose()
    for tag in soup.find_all(["span", "div"]):
        tag.unwrap()
    text = soup.get_text(separator="\n")
    text = re.sub(r'\[\d+\]', '', text)
    text = re.sub(r'\n[ \t]+', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join(lines)

def fetch_page(title):
    params = {
        "action": "parse",
        "format": "json",
        "page": title,
        "prop": "text",
    }
    headers = {"User-Agent": "QuantumForge-KB-Builder/1.0"}
    try:
        resp = requests.get(API_URL, params=params, headers=headers, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        if "parse" in data and "text" in data["parse"]:
            html = data["parse"]["text"]["*"]
            text = strip_html(html)
            if len(text) > 200:
                return text
            else:
                print(f"  Too short ({len(text)} chars) for '{title}'")
                return None
        print(f"  No parse data for '{title}'")
        return None
    except Exception as e:
        print(f"  Error fetching '{title}': {e}")
        return None

def sanitize_filename(title):
    safe = re.sub(r'[<>:"/\\|?*(),]', '', title)
    safe = safe.replace(' ', '_').replace('__', '_')
    return safe.lower().strip('_')[:60]

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    success = 0
    failed = []
    for page_title in PAGES:
        print(f"Fetching: {page_title}")
        text = fetch_page(page_title)
        if text:
            filename = sanitize_filename(page_title) + ".md"
            filepath = os.path.join(OUTPUT_DIR, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"# {page_title}\n\n{text}\n")
            print(f"  -> {filename} ({len(text)} chars)")
            success += 1
        else:
            failed.append(page_title)
        time.sleep(1)
    print(f"\nDone. Fetched {success}/{len(PAGES)} pages.")
    if failed:
        print(f"Failed ({len(failed)}): {failed}")

if __name__ == "__main__":
    main()
