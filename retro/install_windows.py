"""Install this source checkout on Windows x64 without importing personal saves."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import windows_runtime as runtime

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web-client'
RUNTIME = WEB / '.runtime'
CACHE = ROOT / 'downloads'
TOOLS = ROOT / '.tools'
DEPENDENCIES = [
    ('dotnet8.zip', 'dotnet', 'dotnet.exe',
     'https://dotnetcli.blob.core.windows.net/dotnet/Sdk/8.0.428/dotnet-sdk-8.0.428-win-x64.zip',
     '3528049a139fa0e336e340c82c1266532f497a4ba439747eca647078691c49c5'),
    ('dotnet10.zip', 'dotnet10', 'dotnet.exe',
     'https://dotnetcli.blob.core.windows.net/dotnet/Sdk/10.0.404/dotnet-sdk-10.0.404-win-x64.zip',
     'f94f02eb8451605a893164bbd9c14e7f00ac8914c370c322822e6ac91b106bcc'),
    ('mariadb.zip', '.', 'mariadb-10.11.15-winx64/bin/mariadbd.exe',
     'https://archive.mariadb.org/mariadb-10.11.15/winx64-packages/mariadb-10.11.15-winx64.zip',
     '857224ef39f6c52a14073578b30416784434208e18e26e2a72797acc3d7f3965'),
]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(url, target, expected):
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or digest(target) != expected:
        print('Downloading', target.name, flush=True)
        partial = target.with_suffix('.partial')
        subprocess.run(['curl.exe', '--fail', '--location', '--retry', '4', '--connect-timeout', '30',
                        '--output', str(partial), url], check=True)
        if digest(partial) != expected:
            raise RuntimeError(f'Checksum mismatch: {target.name}')
        partial.replace(target)
    return target


def extract(archive, destination):
    destination = destination.resolve()
    with zipfile.ZipFile(archive) as source:
        for item in source.infolist():
            target = (destination / item.filename).resolve()
            if not target.is_relative_to(destination):
                raise RuntimeError('Archive contains a path outside its destination')
        source.extractall(destination)


def install_dependencies():
    TOOLS.mkdir(exist_ok=True)
    for name, folder, executable, url, expected in DEPENDENCIES:
        if not (TOOLS / folder / executable).exists():
            extract(download(url, CACHE / name, expected), TOOLS / folder)


def check_node():
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Install Node.js 22.12+ (or Node.js 24 LTS) and retry')
    version = subprocess.check_output([node, '--version'], text=True).strip().lstrip('v')
    numbers = tuple(int(part) for part in version.split('.')[:2])
    if not (numbers >= (22, 12) or (numbers[0] == 20 and numbers >= (20, 19))):
        raise RuntimeError(f'Node.js {version} is too old; use 22.12+ or 24 LTS')
    return node


def initialize_database(port=33316):
    marker = RUNTIME / 'db-schema-imported.json'
    if marker.exists():
        print('Database already initialized; saves preserved')
        return
    if runtime.listening(port):
        raise RuntimeError(f'Port {port} is occupied; no database was modified')
    data = RUNTIME / 'mariadb'
    if data.exists():
        raise RuntimeError('An unmarked database exists; back it up and inspect it before retrying')
    subprocess.run([str(runtime.MARIA / 'mariadb-install-db.exe'), f'--datadir={data}',
                    f'--port={port}'], check=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    config = RUNTIME / 'mariadb-local.ini'
    config.write_text('[mysqld]\n'
        f'basedir={runtime.MARIA.parent.as_posix()}\ndatadir={data.as_posix()}\n'
        f'port={port}\nbind-address=127.0.0.1\ncharacter-set-server=utf8mb4\n'
        'collation-server=utf8mb4_general_ci\nmax_allowed_packet=64M\n', encoding='utf-8')
    (RUNTIME / 'logs').mkdir(exist_ok=True)
    runtime.launch('MariaDB', [runtime.MARIA / 'mariadbd.exe', f'--defaults-file={config}',
                   f'--pid-file={RUNTIME / "mariadb.pid"}'], ROOT, port, os.environ.copy())
    password = (RUNTIME / 'db.env').read_text(encoding='utf-8').strip().split('=', 1)[1]
    if not password.isalnum():
        raise RuntimeError('Expected an automatically generated alphanumeric database password')
    command = [str(runtime.MARIA / 'mariadb.exe'), '--no-defaults', '--host=127.0.0.1',
               f'--port={port}', '--user=root', '--default-character-set=utf8mb4']
    # First local initialization only. SQL goes through stdin, never password arguments.
    subprocess.run(command, input=f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{password}';".encode(),
                   check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    client = RUNTIME / 'db-client.ini'
    client.write_text(f'[client]\nhost=127.0.0.1\nport={port}\nuser=root\npassword={password}\n'
                      'default-character-set=utf8mb4\n', encoding='utf-8')
    command = [str(runtime.MARIA / 'mariadb.exe'), f'--defaults-extra-file={client}']
    for file in sorted((RUNTIME / 'sql').glob('*.sql')):
        payload = b'SET autocommit=0;\n' + file.read_bytes() + b'\nCOMMIT;\n'
        subprocess.run(command, input=payload, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    payload = b'USE mir2_data;\nSET autocommit=0;\n' + (ROOT / 'retro/content/sql/retro-items.sql').read_bytes() + b'\nCOMMIT;\n'
    subprocess.run(command, input=payload, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    marker.write_text(json.dumps({'newEmptyAccounts': True, 'fusionSuccessPercent': 10}), encoding='utf-8')
    print('Fresh database initialized; create your own account in the game')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resources', type=Path, help='Previously downloaded Release ZIP')
    parser.add_argument('--prepare-only', action='store_true', help='Prepare files without building or starting a database')
    args = parser.parse_args()
    if os.name != 'nt' or sys.maxsize <= 2**32:
        raise RuntimeError('Use Windows x64 and Python 3.11+')
    os.environ['PYTHONUTF8'] = '1'
    CACHE.mkdir(exist_ok=True)
    manifest = json.loads((ROOT / 'retro/resources.json').read_text(encoding='utf-8'))
    archive = args.resources or download(manifest['url'], CACHE / manifest['archive'], manifest['sha256'])
    if digest(archive) != manifest['sha256']:
        raise RuntimeError('Resource archive checksum mismatch')
    extract(archive, ROOT)
    bridge = WEB / 'vendor/openmir2'
    bridge.mkdir(parents=True, exist_ok=True)
    if not (bridge / 'src').exists():
        subprocess.run(['cmd.exe', '/c', 'mklink', '/J', str(bridge / 'src'), str(ROOT / 'src')], check=True)
    # Root SQL is the only source; a junction keeps upstream tools compatible.
    if not (bridge / 'sql').exists():
        subprocess.run(['cmd.exe', '/c', 'mklink', '/J', str(bridge / 'sql'), str(ROOT / 'sql')], check=True)
    subprocess.run([sys.executable, str(ROOT / 'retro/generate_content.py')], cwd=ROOT, check=True)
    prepare = [sys.executable, 'scripts/prepare-runtime.py']
    if not (RUNTIME / 'p0-world.json').exists():
        prepare.append('--refresh-classic-route')
    subprocess.run(prepare, cwd=WEB, check=True)
    runtime.prepare()
    if args.prepare_only:
        print('Files prepared; database was not started')
        return
    node = check_node()
    install_dependencies()
    runtime.build()
    environment = os.environ.copy()
    environment['DOTNET_ROOT'] = str(runtime.DOTNET10.parent)
    subprocess.run([str(runtime.DOTNET10), 'publish', 'services/web-gateway/WebGateway.csproj',
                    '-c', 'Release', '--nologo', '-o', str(RUNTIME / 'web-gateway')], cwd=WEB,
                   env=environment, check=True)
    npm = Path(node).parent / 'node_modules/npm/bin/npm-cli.js'
    if not npm.exists():
        raise RuntimeError('Node.js installation must include npm')
    subprocess.run([node, str(npm), 'ci'], cwd=WEB, check=True)
    subprocess.run([node, str(npm), 'run', 'build'], cwd=WEB, check=True)
    initialize_database()
    print('Installed. Double-click the startup CMD in the repository root.')


if __name__ == '__main__':
    main()
