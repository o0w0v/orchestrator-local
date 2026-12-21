"""Post-save encoding checks for saved artifacts. No hidden model calls."""
from __future__ import annotations
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .core import UserError

_LOSS = re.compile(r'\?{4,}|\ufffd|\x00')
_MOJIBAKE = re.compile(r'[縺繧繝譁莨蜿螟隕螳蜊譌邱隱驥]|[ÃÂãæçèï][\x80-\xbf]')
_JAPANESE = re.compile(r'[ぁ-んァ-ン一-龯]')


def _text(body, suffix):
    if suffix == '.json':
        try:
            return json.dumps(json.loads(body), ensure_ascii=False)
        except ValueError:
            return None
    return body


@dataclass(frozen=True)
class Inspection:
    status: str
    replacement: bytes | None = None


def inspect_bytes(raw, suffix):
    """Never infer replacements for lost characters. Only invert reversible errors."""
    suffix = suffix.lower()
    if suffix not in ('.csv', '.json', '.md', '.txt') or not raw:
        return Inspection('unreadable')
    try:
        body = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        # Only accept a legacy encoding when declared by a BOM. Unknown bytes
        # may have multiple plausible interpretations.
        if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
            try:
                decoded = raw.decode('utf-16')
                if inspect_bytes(decoded.encode('utf-8'), suffix).status == 'ok':
                    return Inspection('utf16', decoded.encode('utf-8'))
            except UnicodeError:
                pass
        return Inspection('invalid_encoding')
    text = _text(body, suffix)
    if text is None or not text.strip():
        return Inspection('unreadable')
    if _LOSS.search(text):
        return Inspection('lost_characters')
    if len(_MOJIBAKE.findall(text)) < 2:
        return Inspection('ok')
    choices = set()
    for codec in ('latin1', 'cp932'):
        try:
            original = body.encode(codec)
            restored = original.decode('utf-8')
            check = _text(restored, suffix)
            if (check and original.decode(codec) == body and _JAPANESE.search(check)
                    and not _LOSS.search(check) and not _MOJIBAKE.search(check)):
                choices.add(original)
        except UnicodeError:
            continue
    if len(choices) == 1:
        return Inspection('reversible', choices.pop())
    return Inspection('suspect')


def check_outputs(paths, allowed_dirs, recovery_dir):
    """Inspect only trusted per-job files. Return new copies without replacing evidence.

    The caller supplies the job's exact output directories and a private empty
    directory outside the model workspace. It must use the returned paths and
    block automatic delivery if any entry still needs attention.
    """
    roots = [Path(d).resolve(strict=True) for d in allowed_dirs]
    repaired = Path(recovery_dir)
    result = []
    for name in paths:
        p = Path(name).resolve(strict=True)
        if not any(p.is_relative_to(d) for d in roots) or not p.is_file():
            raise UserError('保存先がこの作業の範囲外です')
        with p.open('rb') as handle:
            raw = handle.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise UserError('文字の検査対象が大きすぎます')
        finding = inspect_bytes(raw, p.suffix)
        delivered = p
        if finding.replacement is not None:
            repaired.mkdir(parents=True, exist_ok=True)
            delivered = repaired / (str(len(result)) + '-' + p.name)
            with delivered.open('xb') as dest:
                dest.write(finding.replacement)
            saved = delivered.read_bytes()
            if saved != finding.replacement or inspect_bytes(saved, p.suffix).status != 'ok':
                raise UserError('修復後の保存確認に失敗しました')
        else:
            saved = raw
        result.append(dict(path=str(p), delivered=str(delivered), status=finding.status,
                           before=hashlib.sha256(raw).hexdigest(),
                           after=hashlib.sha256(saved).hexdigest(),
                           unresolved=finding.status != 'ok' and delivered == p))
    return result


def repair_request(checks):
    """Request one targeted same-session repair. Never include document contents."""
    suffixes = sorted({Path(x['path']).suffix.lower() for x in checks if x['unresolved']})
    if not suffixes:
        return None
    if any(s not in ('.txt','.md','.csv','.json') for s in suffixes):
        raise UserError('未知の形式のため保存結果を確認してください')
    return ('保存後の検査で次の形式に文字化けまたは読込不能の疑いがあります（'
            + '、'.join(suffixes) + '）。該当ファイルだけを確認し、必要なら元依頼と資料に基づき'
            '内容を保ちUTF-8の別ファイルに修復してください。日本語をPowerShellからパイプで渡さず、'
            '保存した実ファイルを読み直してください。他の成果はそのままで、最終ファイル全てのリンクを返してください。'
            '直せない場合はその旨を伝えてください。')

def recover_report(artifact):
    """Only auto-recover a reversible text report. Never guess IDs or cell values."""
    report = artifact['report_md'].encode('utf-8')
    finding = inspect_bytes(report, '.md')
    if finding.status != 'reversible':
        return artifact, None
    replacement = finding.replacement
    return dict(artifact, report_md=replacement.decode('utf8')), {
        'field': '/report_md', 'status': 'reversible',
        'before_sha256': hashlib.sha256(report).hexdigest(),
        'after_sha256': hashlib.sha256(replacement).hexdigest(),
    }


def verify_export(folder, exports):
    """Read the rendered files before committing the new revision."""
    names = ['report.md', 'data.json', 'artifact.json'] + [s['name'] for s in exports]
    for name in names:
        path = folder / name
        finding = inspect_bytes(path.read_bytes(), path.suffix)
        if finding.status != 'ok':
            field = '/report_md' if name == 'report.md' else '/data'
            raise UserError(f'{name} に文字化けの疑いがあります（{finding.status}）。'
                            f'保存は未完了です。元資料と {field} を照合し、'
                            '該当箇所だけを修復して再度保存してください。欠落した文字は推測しないでください。')
