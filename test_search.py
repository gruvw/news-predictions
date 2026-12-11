from impresso import connect
client = connect()

# 1. Search items that have OCR/ASR text in the corpus
results = client.search.find(term="moon landing", with_text_contents=True, limit=100)

# Save results (full table) to a JSON file
import json
with open("search_results.json", "w", encoding="utf-8") as f:
    json.dump(results.raw, f, ensure_ascii=False, indent=4)
