"""Validate the service registry and render the site and reference catalog."""
import json
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'registry/services.json'
SCHEMA = ROOT / 'schemas/services.schema.json'
SERVICE_DOC = ROOT / 'resources/SERVICES.md'
STAGE = {'live': ('운영 중', 'Live'), 'beta': ('베타', 'Beta'), 'unspecified': ('미기재', 'Unspecified')}
ACCESS = {'public': '공개', 'restricted': '제한', 'unspecified': '미기재'}
CATEGORIES = {
    'hub': '허브', 'operations': '운영', 'daily': '일상 업무', 'diagnosis': '진단 지원',
    'model': '오픈 모델', 'research': '연구', 'resources': '자료', 'partners': '파트너',
}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def load_registry(site, path=REGISTRY):
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda error: error.json_path)
    if errors:
        raise ValueError('\n'.join(f'{error.json_path}: {error.message}' for error in errors))

    ids = set()
    urls = set()
    for service in data['services']:
        service_id = service['id']
        if service_id in ids:
            raise ValueError(f'Duplicate service ID: {service_id}')
        ids.add(service_id)
        url = urlsplit(service['url'])
        if url.scheme:
            forbidden = set('<>"') | {chr(92)}
            if (not url.hostname or url.username is not None or url.password is not None
                    or forbidden.intersection(service['url'])):
                raise ValueError(f'{service_id}: invalid HTTPS service URL')
            port = url.port if url.port is not None else 443
            key = (url.hostname.lower(), port, url.path.rstrip('/'), url.query, url.fragment)
        else:
            target = site / url.path.lstrip('/')
            if target.is_dir():
                target /= 'index.html'
            if not target.resolve().is_relative_to(site.resolve()) or not target.is_file():
                raise ValueError(f'{service_id}: missing local service route {url.path}')
            key = target.resolve()
        if key in urls:
            raise ValueError(f'Duplicate service URL: {service["url"]}')
        urls.add(key)
        if image := service.get('image'):
            target = site / image
            if not target.resolve().is_relative_to(site.resolve()) or not target.is_file():
                raise ValueError(f'{service_id}: missing service image {image}')
    return data


def render_markdown(services):
    lines = [
        '# 서비스 디렉터리', '',
        '<!-- Generated from registry/services.json by python tools/build.py --update-service-docs -->', '',
        '운영 단계와 접근 범위는 카탈로그에 등록된 값입니다. 실시간 가용성은 별도로 확인해야 합니다.', '',
        '| 구분 | 서비스 | 운영 단계 | 접근 범위 | 연결 | GitHub |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for service in services:
        title = escape(service['title']['ko']).replace('|', '&#124;')
        url = service['url']
        if url.startswith('/'):
            url = 'https://moip.ai.kr' + url
        repo = '—'
        if 'repository' in service:
            repo = f'<{service["repository"]}>'
        lines.append(f'| {CATEGORIES[service["category"]]} | {title} | {STAGE[service["stage"]][0]} | '
                     f'{ACCESS[service["access"]]} | <{url.replace("|", "%7C")}> | {repo} |')
    return '\n'.join(lines) + '\n'
