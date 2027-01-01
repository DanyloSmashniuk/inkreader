import importlib.util
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'changelog.py')

spec = importlib.util.spec_from_file_location('changelog', SCRIPT)
assert spec is not None and spec.loader is not None
changelog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(changelog)

TEXT = """# Що нового

## Не випущено

- нове

## 0.2.1 (2026-12-30)

- друге
- третє

## 0.2.0

- перше
"""


def test_section_with_date():
    assert changelog.section(TEXT, '0.2.1') == '- друге\n- третє'


def test_section_without_date_last():
    assert changelog.section(TEXT, '0.2.0') == '- перше'


def test_unreleased_not_matched_by_version():
    assert changelog.section(TEXT, '0.3.0') == ''


def test_prefix_of_version_not_matched():
    assert changelog.section(TEXT, '0.2') == ''


def _run(tmp_path, text, *args):
    p = tmp_path / 'CHANGELOG.md'
    p.write_text(text, encoding='utf-8')
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True,
                          env={**os.environ, 'CHANGELOG': str(p)})


def test_cli_prints_and_check(tmp_path):
    r = _run(tmp_path, TEXT, '0.2.1')
    assert r.returncode == 0 and '- друге' in r.stdout
    r = _run(tmp_path, TEXT, '0.2.1', '--check')
    assert r.returncode == 0 and r.stdout == ''


def test_cli_missing_and_empty(tmp_path):
    assert _run(tmp_path, TEXT, '9.9.9', '--check').returncode == 1
    assert _run(tmp_path, '## 1.0\n\n## 0.9\n- x\n', '1.0', '--check').returncode == 1


def test_real_changelog_has_unreleased_and_current():
    with open(os.path.join(ROOT, 'CHANGELOG.md'), encoding='utf-8') as f:
        text = f.read()
    assert changelog.section(text, '0.2.1')
