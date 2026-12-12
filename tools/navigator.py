"""Validate intent references and emit an offline-safe catalog."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator
if __package__:
    from .registry import unique_keys
else:
    from registry import unique_keys
ROOT = Path(__file__).resolve().parents[1]

def load_intents(services, path=ROOT / 'registry/intents.json'):
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
    schema = json.loads((ROOT / 'schemas/intents.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator.check_schema(schema)
    errors = list(Draft202012Validator(schema).iter_errors(data))
    if errors:
        raise ValueError('; '.join(f'{e.json_path}: {e.message}' for e in errors))
    known = {s['id'] for s in services}
    seen = set()
    for intent in data['intents']:
        key = intent['id']
        if key in seen:
            raise ValueError(f'Duplicate intent ID: {key}')
        seen.add(key)
        primary = set(intent['primaryServices'])
        related = set(intent['relatedServices'])
        if primary & related or not (primary | related) <= known:
            raise ValueError(f'{key}: duplicate or unknown recommended service')
        if not set(intent['workflow']) <= primary | related:
            raise ValueError(f'{key}: invalid workflow reference')
    return data

def write_data(dist, services, locales):
    data = {'services': services, 'locales': locales, **load_intents(services)}
    (dist / 'navigator-data.js').write_text(
        'globalThis.MOIP_NAVIGATOR_DATA = ' + json.dumps(data, ensure_ascii=True) + ';\n',
        encoding='utf-8')
