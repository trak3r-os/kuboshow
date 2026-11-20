import os
import re
from typing import List, Dict, Optional

def scan(dir: str) -> List[Dict]:
    entries = []
    for file in os.listdir(dir):
        if not file.endswith('.glsl'):
            continue
        path = os.path.join(dir, file)
        with open(path, 'r') as f:
            content = f.read()
        id = os.path.splitext(file)[0]
        title = id.replace('_', ' ').title()
        author, url = None, None
        for line in content.split('\n'):
            m = re.search(r'https?://[^\s]+', line)
            if m and 'Copied from' in line:
                url = m.group()
            elif m and 'Created by' in line:
                author = m.group()
        uses_channels = 'iChannel' in content
        loops = len(re.findall(r'\b(?:for|while)\s*\(', content))
        lines = len(content.split('\n'))
        lims = [int(n) for n in re.findall(r'<=?\s*(\d+)\b', content)]
        cost = 'high' if loops > 4 or lines > 400 or (lims and max(lims) > 64) else 'medium' if loops > 2 or lines > 200 else 'low'
        entries.append({
            'id': id,
            'file': file,
            'title': title,
            'author': author,
            'url': url,
            'license_note': 'Shadertoy license (CC-BY-NC-SA 3.0)',
            'uses_channels': uses_channels,
            'loops': loops,
            'lines': lines,
            'cost': cost
        })
    return entries

def runnable(entry: Dict) -> bool:
    return not entry['uses_channels']

def load_source(dir: str, id: str) -> str:
    if not re.fullmatch(r'[a-z0-9_]+', id):
        raise ValueError('Invalid ID')
    path = os.path.join(dir, f'{id}.glsl')
    if not os.path.exists(path):
        raise FileNotFoundError(f'Shader {id} not found')
    with open(path, 'r') as f:
        return f.read()

if __name__ == '__main__':
    import sys
    if len(sys.argv) != 2:
        print('Usage: python3 catalog.py <shaders_dir>')
        sys.exit(1)
    entries = scan(sys.argv[1])
    print(f"{'ID':<15} {'Title':<20} {'Author':<20} {'Cost':<8} {'Runnable':<8}")
    print('-' * 70)
    for e in entries:
        print(f"{e['id']:<15} {e['title'][:18]:<20} {e['author'][:18] if e['author'] else '':<20} {e['cost']:<8} {runnable(e):<8}")
