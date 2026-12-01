"""Single-process, single-port launcher. Never installs or downloads anything."""
import argparse
import importlib.util
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('offline', 'local', 'api', 'free-api'), default='offline')
    parser.add_argument('--data-dir', type=Path, help='Use a separate portable SQLite data directory')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8004)
    parser.add_argument('--local-model', help='Name of an already installed local model; never pulls weights')
    parser.add_argument('--local-base-url', help='Loopback compatibility URL, e.g. http://127.0.0.1:11434/v1')
    parser.add_argument('--env-file', type=Path, help='Private environment file; never changed by this launcher')
    parser.add_argument('--free-api-provider', choices=('modelscope', 'openrouter'))
    parser.add_argument('--free-api-model', help='Model ID in the selected free API catalog')
    parser.add_argument('--check', action='store_true', help='Check dependencies without importing the app or changing data')
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    if sys.version_info < (3, 10):
        parser.error('Python 3.10+ is required')
    needed = {'fastapi': 'fastapi', 'uvicorn': 'uvicorn', 'sqlalchemy': 'SQLAlchemy',
              'multipart': 'python-multipart', 'httpx': 'httpx', 'numpy': 'numpy',
              'pptx': 'python-pptx', 'docx': 'python-docx', 'PyPDF2': 'PyPDF2',
              'PIL': 'Pillow', 'dotenv': 'python-dotenv', 'jwt': 'PyJWT', 'requests': 'requests'}
    missing = [package for module, package in needed.items() if importlib.util.find_spec(module) is None]
    if missing:
        parser.error('Missing dependencies: ' + ', '.join(missing) + '. Run setup.bat or pip install -r requirements.txt')
    from app.services.local_model import validate_local_endpoint, validate_local_model
    try:
        if args.local_model:
            os.environ['LOCAL_LLM_MODEL'] = validate_local_model(args.local_model)
        if args.local_base_url:
            os.environ['LOCAL_LLM_BASE_URL'] = validate_local_endpoint(args.local_base_url)
    except ValueError as exc:
        parser.error(str(exc))
    if not (ROOT / 'frontend/dist/index.html').is_file():
        parser.error('Frontend is not built. Run setup.bat or npm ci && npm run build in frontend/')
    if args.check:
        print('Dependencies and frontend build are available; no application data was opened.')
        return
    os.environ['LLM_MODE'] = 'api' if args.mode == 'free-api' else args.mode
    os.environ['API_PROFILE'] = 'free' if args.mode == 'free-api' else 'legacy'
    if args.env_file:
        private_env = args.env_file.expanduser().resolve()
        if not private_env.is_file():
            parser.error('Private environment file does not exist; create it from .env.free-api.example first')
        os.environ['APP_ENV_FILE'] = str(private_env)
        os.environ['APP_BASE_ENV_FILE'] = str(ROOT / '.env')
    if args.free_api_provider:
        os.environ['FREE_API_PROVIDER'] = args.free_api_provider
    if args.free_api_model:
        os.environ['FREE_API_MODEL'] = args.free_api_model
    os.environ.setdefault('APP_ENV', 'demo')
    if args.data_dir:
        target = args.data_dir.expanduser().resolve()
        os.environ['APP_DATA_DIR'] = str(target)
        os.environ['DATABASE_URL'] = 'sqlite:///' + (target / 'database/test.db').as_posix()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    print(f'Model mode: {args.mode}; open http://{args.host}:{args.port}')
    if args.mode == 'api':
        print('Online API mode explicitly enabled: requests may incur provider charges.')
    elif args.mode == 'free-api':
        print('Free API profile enabled. Quota/availability is set by the provider; no paid-model fallback.')
    import uvicorn
    uvicorn.run('app.main:app', host=args.host, port=args.port, workers=1, access_log=False)


if __name__ == '__main__':
    main()
