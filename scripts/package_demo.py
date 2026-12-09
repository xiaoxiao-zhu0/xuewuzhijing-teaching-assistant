"""Create a shareable source/build archive using an allowlist, without user data."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ('app', 'frontend/src', 'frontend/public', 'frontend/dist', 'scripts', 'tests', 'examples')
FILES = ('README.md', 'QUICKSTART.md', '.env.example', '.env.free-api.example', '.gitignore', 'start.bat', 'setup.bat',
         'requirements.txt', 'requirements-dev.txt', 'requirements-local-models.txt', 'pytest.ini',
         'frontend/index.html', 'frontend/package.json', 'frontend/package-lock.json', 'frontend/vite.config.js',
         'docs/LOCAL_DEMO.md', 'docs/FREE_API.md', 'docs/FREE_LOCAL_MODELS.md', 'README_QWEN.md', 'docs/OPTIMIZATION_NOTES.md', 'docs/rag-regression-2026-10-19.json',
         'docs/images/ai-dialogue-demo.png',
         'docs/FIXES_AND_USAGE_2026-10-19.md', 'docs/FOLLOWUP_FIX_EVIDENCE_2026-10-19.json',
         'docs/FOLLOWUP_FIX_UI_EVIDENCE_2026-10-19.json',
         'docs/TEACHER_INTERVIEW_PLAYBOOK_2026-10-19.md')


def package(output):
    if output.exists():
        raise ValueError('Choose a new output filename')
    candidates = [ROOT/name for name in FILES]
    for directory in DIRECTORIES:
        candidates.extend(path for path in (ROOT/directory).rglob('*') if path.is_file())
    selected = []
    for path in candidates:
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            continue
        rel = path.relative_to(ROOT)
        if any(part.startswith('.') and part not in {'.env.example', '.env.free-api.example', '.gitignore'} for part in rel.parts):
            continue
        if '__pycache__' in rel.parts or path.suffix.lower() in {'.pyc', '.log', '.pem', '.key', '.db', '.sqlite', '.sqlite3', '.map'}:
            continue
        selected.append(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(selected)):
            archive.write(path, path.relative_to(ROOT).as_posix())
    return len(selected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(f'Packaged {package(args.output.resolve())} files. Private data and environment configuration excluded.')
