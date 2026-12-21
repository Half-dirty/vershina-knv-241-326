import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP_VALUES = {
    ':"app_user"': '"app_role"',
    ":'app_password'": "'example'",
    ':"db_name"': '"application_db"',
}
GENERATED_CHECKS = {
    "PS001: Unqualified operator: '>=' in ended_at >= started_at",
    "PS001: Unqualified operator: '>=' in height >= 1",
    "PS001: Unqualified operator: '<=' in height <= 10000",
    "PS001: Unqualified operator: '>=' in action_flag >= 0",
}
SCHEMA_SNAPSHOTS = {'0001.sql', '0002.sql', 'current.sql'}


def main():
    sql_files = sorted(ROOT.glob('*.sql')) + sorted((ROOT / 'schema').rglob('*.sql'))
    if not sql_files or not (ROOT / 'schema' / 'current.sql').is_file():
        raise SystemExit('Missing database schema snapshot')
    with tempfile.TemporaryDirectory() as work:
        for path in sql_files:
            print(f'pgspot: {path.relative_to(ROOT).as_posix()}', flush=True)
            script = path
            if path.name == 'docker-init.sql':
                bootstrap = path.read_text(encoding='utf-8')
                bootstrap = re.sub(r'^\\getenv\s+\w+\s+\w+\s*$', '', bootstrap, flags=re.MULTILINE)
                for variable, value in BOOTSTRAP_VALUES.items():
                    bootstrap = bootstrap.replace(variable, value)
                script = Path(work) / path.name
                script.write_text(bootstrap, encoding='utf-8')
            result = subprocess.run(
                [sys.executable, '-m', 'pgspot', str(script)], capture_output=True, text=True,
                encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
            )
            print(result.stdout.strip(), flush=True)
            if result.returncode == 0:
                continue
            lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
            known_checks = {re.sub(r' at line \d+$', '', line) for line in lines[:-1]}
            if (
                path.parent == ROOT / 'schema' and path.name in SCHEMA_SNAPSHOTS
                and len(lines) == 5 and lines[-1] == 'Errors: 0 Warnings: 4 Unknown: 0'
                and known_checks == GENERATED_CHECKS and not result.stderr.strip()
            ):
                print('Accepted four PostgreSQL warnings from existing generated table CHECK constraints.')
                continue
            sys.stderr.write(result.stderr)
            raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
