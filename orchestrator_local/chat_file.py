"""One trusted user mention per isolated MCP process. Never authorize a model-supplied path."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .core import UserError, _parse_document, equal, sha


def _read_file(path):
    if not path.is_absolute() or path.suffix.lower() not in {'.csv', '.json'}:
        raise UserError('添付はローカルのCSV・JSONだけを指定してください')
    if path.drive.startswith('\\\\') or ':' in path.name or not path.is_file():
        raise UserError('添付はローカルの通常ファイルだけを指定してください')
    with path.open('rb') as handle:
        raw = handle.read(1024 * 1024 + 1)
    if not raw or len(raw) > 1024 * 1024:
        raise UserError('添付は空でない1MiB以下のファイルにしてください')
    return raw


def mention_args(user_content, submission_id):
    """Host API. Call only with a trusted picker event, never with assistant/tool text.
    Persist the returned args with this submission for reconnects, never in global config.
    """
    item, = [v for v in user_content if v.get('type') == 'mention']
    p = Path(item['path'])
    if p.name != item['name'] or not submission_id:
        raise UserError('添付名または送信IDが不正です')
    return ['--chat-file', str(p), hashlib.sha256(_read_file(p)).hexdigest(), sha(submission_id)]


@dataclass(frozen=True)
class ChatFile:
    path: Path
    digest: str
    submission: str

    @classmethod
    def from_args(cls, args):
        path, digest, submission = args
        if not all(re.fullmatch('[0-9a-f]{64}', x) for x in [digest, submission]):
            raise UserError('添付の識別情報が不正です')
        return cls(Path(path), digest, submission)

    def snapshot(self, name):
        if name != self.path.name:
            raise UserError('この送信で許可された添付名と一致しません')
        raw = _read_file(self.path)
        if hashlib.sha256(raw).hexdigest() != self.digest:
            raise UserError('送信後に添付が変わりました。新しい依頼で添付し直してください')
        doc = _parse_document(name, raw)
        if self.path.suffix.lower() == '.csv' and doc['data']:
            doc['columns'] = list(doc['data'][0])
        return {**doc, 'source': 'chat_file'}


def review_source(doc):
    """Recover every field from the job snapshot without repeating per-row keys."""
    columns = doc.get('columns')
    if columns:
        return {'columns': columns, 'rows': [[row[k] for k in columns] for row in doc['data']]}
    return doc['data']



def copied_review_source(data, files, schema):
    """Protect the host's review field. Do not remove or infer any user fields."""
    key = 'review_source'
    if not isinstance(data, dict) or key not in data:
        return False
    if isinstance(schema, dict) and (key in schema.get('properties', {}) or key in schema.get('required', [])):
        return False
    for doc in files:
        if doc.get('source') == 'chat_file' and (equal(data[key], doc['data']) or equal(data[key], review_source(doc))):
            return True
    return False
