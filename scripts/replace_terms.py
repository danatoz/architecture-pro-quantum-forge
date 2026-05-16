import json
import os
import re

TERMS_MAP_PATH = "scripts/terms_map.json"
RAW_DIR = "raw_docs"
OUTPUT_DIR = "knowledge_base"

def load_terms_map(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def build_replacement_map(terms_map):
    replacements = {}
    for category, mappings in terms_map.items():
        for original, replacement in mappings.items():
            replacements[original] = replacement
    sorted_keys = sorted(replacements.keys(), key=len, reverse=True)
    return sorted_keys, replacements

def replace_terms(text, sorted_keys, replacements):
    result = text
    for key in sorted_keys:
        result = result.replace(key, replacements[key])
    return result

def main():
    terms_map = load_terms_map(TERMS_MAP_PATH)
    sorted_keys, replacements = build_replacement_map(terms_map)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if not os.path.exists(RAW_DIR):
        print(f"Error: '{RAW_DIR}' not found. Run fetch_knowledge.py first.")
        return
    files = [f for f in os.listdir(RAW_DIR) if f.endswith((".md", ".txt"))]
    print(f"Processing {len(files)} files from {RAW_DIR}/...")
    for filename in sorted(files):
        src_path = os.path.join(RAW_DIR, filename)
        dst_path = os.path.join(OUTPUT_DIR, filename)
        with open(src_path, "r", encoding="utf-8") as f:
            text = f.read()
        original_prefix = text.split("\n")[0] if text else ""
        new_text = replace_terms(text, sorted_keys, replacements)
        with open(dst_path, "w", encoding="utf-8") as f:
            f.write(new_text)
        replaced_count = sum(
            1 for key in sorted_keys if key in text
        )
        print(f"  {filename}: {replaced_count} terms replaced")
    print(f"\nDone. Saved {len(files)} files to {OUTPUT_DIR}/")
    print(f"Replacement map has {len(replacements)} entries.")

if __name__ == "__main__":
    main()
