import json

try:
    with open('config.json', 'r', encoding='utf-8') as f:
        content = f.read()
        print(f"Character at position 1442: {repr(content[1440:1450])}")
        config = json.loads(content)
    print("JSON is valid!")
except json.JSONDecodeError as e:
    print(f"Error: {e}")
    with open('config.json', 'r', encoding='utf-8') as f:
        content = f.read()
        start = max(0, e.pos - 50)
        end = min(len(content), e.pos + 50)
        print(f"\nContext around error:\n{repr(content[start:end])}")
