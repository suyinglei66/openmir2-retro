"""Windows本地运行适配：复用浏览器客户端准备的数据，使用本机独立MariaDB。"""
import argparse
import configparser
import ctypes
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web-client'
RUNTIME = WEB / '.runtime'
SERVER = RUNTIME / 'server'
DOTNET = ROOT / '.tools/dotnet/dotnet.exe'
DOTNET10 = ROOT / '.tools/dotnet10/dotnet.exe'
MARIA = ROOT / '.tools/mariadb-10.11.15-winx64/bin'
PROCESS_FILE = RUNTIME / 'local-processes.json'
MAPPINGS = [('GameSrv', 'Mir200'), ('DBSrv', 'DBServer'), ('LoginSrv', 'LoginSrv'),
            ('LoginGate', 'LoginGate'), ('SelGate', 'SelGate'), ('GameGate', 'RunGate'),
            ('Storeages/DBSvr.Storage.MySQL', 'DBServer')]


def read_text(path):
    data = path.read_bytes()
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('gb18030')


def write_config(path, updates):
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.optionxform = str
    config.read_string(read_text(path))
    for section, values in updates.items():
        if not config.has_section(section):
            config.add_section(section)
        for key, value in values.items():
            # 上游配置键不区分大小写，清除旧大小写形式以免出现两个值。
            for existing in list(config[section]):
                if existing.casefold() == key.casefold():
                    config.remove_option(section, existing)
            config.set(section, key, str(value))
    with path.open('w', encoding='utf-8-sig') as stream:
        config.write(stream, space_around_delimiters=False)


def prepare():
    password = (RUNTIME / 'db.env').read_text(encoding='utf-8').strip().split('=', 1)[1]
    def connection(database):
        return f'server=127.0.0.1;port=33316;uid=root;pwd={password};database={database};'
    write_config(SERVER / 'Mir200/server.conf', {
        'DataBase': {'ConnctionString': connection('mir2_data')},
        'Server': {'PayMentMode': 1, 'EnableMarket': 'FALSE', 'SaveHumanRcdTime': 60000},
        'Share': {'CastleFile': 'Castle/List.txt'},
    })
    write_config(SERVER / 'DBServer/dbsvr.conf', {
        'DataBase': {'ConnctionString': connection('mir2_db')},
        'Setup': {'MapFile': str(SERVER / 'Mir200/Envir/MapInfo.txt')},
    })
    write_config(SERVER / 'LoginSrv/logsrv.conf', {
        'DataBase': {'ConnctionString': connection('mir2_account')},
    })
    for name in ['LoginGate', 'SelGate']:
        write_config(SERVER / name / 'config.conf', {name: {'GateAddr0': '127.0.0.1'}})
    write_config(SERVER / 'RunGate/config.conf', {'GameGate': {'GateAddress1': '127.0.0.1'}})

    envir = SERVER / 'Mir200/Envir'
    market = envir / 'Market_Def'
    blocked = set()
    import re
    for file in market.rglob('*.txt'):
        if re.search(r'充值|赞助|人民币|会员|WEBBROWSER|GAMEGOLD|GAMEPOINT', read_text(file), re.I):
            blocked.add(file.relative_to(market).as_posix().casefold())
    merchant_path = envir / 'Merchant.txt'
    lines = []
    for line in read_text(merchant_path).splitlines():
        fields = line.split()
        if len(fields) < 2:
            continue
        script = f'{fields[0]}-{fields[1]}.txt'.replace('\\', '/').casefold()
        if script not in blocked and not fields[0].startswith('retro-'):
            lines.append(line)
    # 含商业入口的全局函数不能继续被快捷键或其他脚本调用。
    for name in ['QFunction-0.txt', 'QFunction-0 - 副本.txt', 'QManage.txt']:
        (market / name).write_text('; 本地版本不加载商业全局函数\n', encoding='gb18030')
    for file in (ROOT / 'retro/content/Mir200/Envir/Market_Def').glob('retro-*.txt'):
        shutil.copyfile(file, market / file.name)
        shutil.copyfile(file, market / file.name.replace('-3.txt', '-0.txt'))
    for index, (job, title) in enumerate([('warrior', '战士'), ('wizard', '法师'), ('taoist', '道士')]):
        lines.append(f'retro-{job} 0 {290 + index * 2} 612 {title}合成师 0 5 0')
        lines.append(f'retro-{job} 0 {648 + index * 2} 626 {title}合成师 0 5 0')
        lines.append(f'retro-{job} 3 {330 + index * 2} 330 {title}合成师 0 5 0')
    lines.append('retro-guide 0 286 612 玛法向导 0 5 0')
    lines.append('retro-guide 0 646 626 玛法向导 0 5 0')
    merchant_path.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig')
    for file in (ROOT / 'retro/content/Mir200/Envir/MonItems').glob('*.txt'):
        shutil.copyfile(file, envir / 'MonItems' / file.name)
    report = {'success_percent': 10, 'consume_on_failure': 3,
              'removed_commercial_merchants': sorted(blocked), 'database_port': 33316}
    (RUNTIME / 'reports/local-retro-content.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Local runtime configured; 10% fusion and local-only database installed.')


def build():
    environment = os.environ.copy()
    environment['DOTNET_ROOT'] = str(DOTNET.parent)
    environment['DOTNET_CLI_TELEMETRY_OPTOUT'] = '1'
    for project, destination in MAPPINGS:
        name = project.split('/')[-1]
        logfile = ROOT / 'downloads' / f'publish-{name}.log'
        with logfile.open('wb') as output:
            result = subprocess.run([str(DOTNET), 'publish',
                str(ROOT / 'src' / project / f'{name}.csproj'), '-c', 'Release',
                '--nologo', '-v', 'quiet', '-p:PublishTrimmed=false',
                '-p:PublishSingleFile=false', '-p:PublishAot=false',
                '-o', str(SERVER / destination)], env=environment,
                stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise RuntimeError(f'Build failed: {name}; see {logfile.name}')
        print('Built', name, flush=True)


def listener_pid(port):
    # 读取Windows监听表，不通过建立连接探测。旧引擎会把探测连接也注册成游戏网关。
    size = ctypes.c_ulong()
    api = ctypes.windll.iphlpapi.GetExtendedTcpTable
    api(None, ctypes.byref(size), False, socket.AF_INET, 3, 0)
    table = ctypes.create_string_buffer(size.value)
    if api(table, ctypes.byref(size), False, socket.AF_INET, 3, 0) != 0:
        raise RuntimeError('Cannot inspect local TCP listeners')
    count = struct.unpack_from('<I', table.raw)[0]
    for index in range(count):
        offset = 4 + index * 24
        if socket.ntohs(struct.unpack_from('<I', table.raw, offset + 8)[0] & 0xffff) == port:
            return struct.unpack_from('<I', table.raw, offset + 20)[0]
    return None


def listening(port):
    return listener_pid(port) is not None


def command_line(pid):
    result = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
        f'(Get-CimInstance Win32_Process -Filter "ProcessId = {int(pid)}").CommandLine'],
        capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return result.stdout.strip().casefold()


def owned(pid, token):
    command = command_line(pid)
    roots = [str(ROOT).casefold()]
    return token.casefold() in command and any(path in command for path in roots)


def launch(name, argv, cwd, port, environment):
    previous = json.loads(PROCESS_FILE.read_text()) if PROCESS_FILE.exists() else {}
    token = Path(argv[1] if name != 'MariaDB' else argv[0]).name
    existing = listener_pid(port)
    if existing:
        if not owned(existing, token):
            raise RuntimeError(f'Port {port} occupied by another application')
        previous[name] = {'pid': existing, 'port': port}
        PROCESS_FILE.write_text(json.dumps(previous, indent=2), encoding='utf-8')
        return
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (RUNTIME / 'logs' / f'{name}.log').open('ab') as log:
        process = subprocess.Popen([str(arg) for arg in argv], cwd=cwd, env=environment,
            stdout=log, stderr=log, startupinfo=startup,
            creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP)
    previous[name] = {'pid': process.pid, 'port': port}
    PROCESS_FILE.write_text(json.dumps(previous, indent=2), encoding='utf-8')
    for _ in range(50):
        if process.poll() is not None:
            raise RuntimeError(f'{name} exited; inspect .runtime/logs/{name}.log')
        if listener_pid(port) == process.pid:
            print('Ready', name, port, flush=True)
            return
        time.sleep(1)
    raise RuntimeError(f'{name} port not ready; inspect its local log')


def start(open_browser=True):
    (RUNTIME / 'logs').mkdir(exist_ok=True)
    sequence = [('DBSrv', 'DBServer', 6000), ('LoginSrv', 'LoginSrv', 5500),
                ('GameSrv', 'Mir200', 5000), ('GameGate', 'RunGate', 7200),
                ('SelGate', 'SelGate', 7100), ('LoginGate', 'LoginGate', 7000)]
    environment = os.environ.copy()
    environment['DOTNET_ROOT'] = str(DOTNET.parent)
    environment['DOTNET_CLI_TELEMETRY_OPTOUT'] = '1'
    environment.pop('MIR2_PROTOCOL_TRACE', None)
    launch('MariaDB', [MARIA / 'mariadbd.exe', f'--defaults-file={RUNTIME / "mariadb-local.ini"}',
        f'--pid-file={RUNTIME / "mariadb.pid"}'], ROOT, 33316, environment)
    for name, directory, port in sequence:
        folder = SERVER / directory
        launch(name, [DOTNET, folder / f'{name}.dll'], folder, port, environment)
    environment.update({'DOTNET_ROOT': str(DOTNET10.parent),
        'ASPNETCORE_URLS': 'http://127.0.0.1:18800', 'MIR2_ENGINE_HOST': '127.0.0.1',
        'MIR2_WEB_ORIGINS': 'http://127.0.0.1:18800',
        'MIR2_WEB_ROOT': str(WEB / 'dist/web'), 'MIR2_ASSET_ROOT': str(WEB / 'assets/web')})
    gateway = RUNTIME / 'web-gateway'
    launch('WebGateway', [DOTNET10, gateway / 'WebGateway.dll'], gateway, 18800, environment)
    with urllib.request.urlopen('http://127.0.0.1:18800/health', timeout=10) as response:
        if response.status != 200:
            raise RuntimeError('Browser gateway health check failed')
    print('Game ready: http://127.0.0.1:18800/play.html')
    if open_browser:
        webbrowser.open('http://127.0.0.1:18800/play.html')


def signal_console(pid):
    # 子进程附着目标控制台，避免改变启动器自己的控制台或向无关进程发信号。
    code = ('import ctypes,sys; k=ctypes.windll.kernel32; k.FreeConsole(); '
            'ok=k.AttachConsole(int(sys.argv[1])); k.SetConsoleCtrlHandler(None,True); '
            'sys.exit(0 if ok and k.GenerateConsoleCtrlEvent(1,0) else 1)')
    return subprocess.run([sys.executable, '-c', code, str(pid)],
        creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0


def stop():
    state = json.loads(PROCESS_FILE.read_text()) if PROCESS_FILE.exists() else {}
    for name in ['WebGateway', 'GameSrv', 'GameGate', 'SelGate', 'LoginGate', 'LoginSrv', 'DBSrv', 'MariaDB']:
        record = state.get(name)
        if not record:
            continue
        pid = record['pid']
        token = 'mariadbd.exe' if name == 'MariaDB' else f'{name}.dll'
        if not owned(pid, token):
            if listener_pid(record['port']) == pid:
                raise RuntimeError(f'{name} process identity changed; refusing to stop it')
            continue
        if name == 'MariaDB':
            subprocess.run([str(MARIA / 'mariadb-admin.exe'),
                f'--defaults-extra-file={RUNTIME / "db-client.ini"}', 'shutdown'], check=True,
                creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            signal_console(pid)
        for _ in range(30 if name == 'GameSrv' else 12):
            if not command_line(pid):
                break
            time.sleep(1)
        else:
            if name in ['GameSrv', 'DBSrv', 'MariaDB']:
                raise RuntimeError(f'{name} still saving; database left running, inspect its log')
            if owned(pid, token):
                subprocess.run(['taskkill.exe', '/PID', str(pid), '/F'], check=True,
                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        print('Stopped', name, flush=True)
        state.pop(name, None)
        PROCESS_FILE.write_text(json.dumps(state, indent=2), encoding='utf-8')
        if name == 'WebGateway':
            # 先断开客户端，给引擎与DBSrv时间完成角色保存。
            time.sleep(5)


def status():
    for name, _, port in [('MariaDB', '', 33316), ('DBSrv', '', 6000), ('LoginSrv', '', 5500), ('GameSrv', '', 5000),
                          ('GameGate', '', 7200), ('SelGate', '', 7100), ('LoginGate', '', 7000), ('WebGateway', '', 18800)]:
        print(name, 'ready' if listening(port) else 'not running')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'build', 'start', 'stop', 'status'])
    parser.add_argument('--no-browser', action='store_true')
    arguments = parser.parse_args()
    try:
        if arguments.action == 'start':
            start(open_browser=not arguments.no_browser)
        else:
            {'prepare': prepare, 'build': build, 'stop': stop, 'status': status}[arguments.action]()
    except Exception as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)
