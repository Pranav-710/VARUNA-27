"""Check source, package identity and installed command targets without ROS."""

import ast
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'src'
manifests = sorted(source.rglob('package.xml'))
python_files = sorted(source.rglob('*.py'))
if not manifests:
    raise SystemExit('No ROS package manifests found.')

names = set()
for manifest in manifests:
    package = ElementTree.parse(manifest).getroot()
    name = package.findtext('name')
    if package.tag != 'package' or not name or name in names:
        raise SystemExit(f'Missing or duplicate package name in {manifest}')
    if manifest.parent != source / name:
        raise SystemExit(f'Expected a single top-level package at src/{name}')
    names.add(name)

parsed = {}
for file in python_files:
    parsed[file] = ast.parse(file.read_bytes(), filename=str(file.relative_to(ROOT)))

setup = parsed[source / 'py_pubsub/setup.py']
commands = next(ast.literal_eval(stmt.value) for stmt in setup.body
                if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)
                and stmt.targets[0].id == 'commands')
for command, module in commands.items():
    path = source / 'py_pubsub/py_pubsub' / (module + '.py')
    if path not in parsed or not any(isinstance(item, ast.FunctionDef) and item.name == 'main'
                                     for item in parsed[path].body):
        raise SystemExit(f'{command} needs a main() in {path}')

for file, module in parsed.items():
    if file.name.endswith('.launch.py') and not any(
            isinstance(item, ast.FunctionDef) and item.name == 'generate_launch_description'
            for item in module.body):
        raise SystemExit(f'Missing launch description in {file}')

for file in (source / 'cpp_pubsub/src').glob('*.[ch]pp'):
    if 'ldlidar_node/scan' in file.read_text():
        raise SystemExit(f'Stale LD19 topic in {file}')

print(f'Checked {len(names)} manifests, {len(python_files)} Python sources '
      f'and {len(commands)} Python commands.')
