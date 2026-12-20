"""Validate source syntax and ROS package manifests without importing ROS nodes."""

import ast
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "src"
manifests = sorted(source.rglob("package.xml"))
python_files = sorted(source.rglob("*.py"))
if not manifests:
    raise SystemExit("No ROS package manifests found.")

names = set()
for manifest in manifests:
    package = ElementTree.parse(manifest).getroot()
    name = package.findtext("name")
    if package.tag != "package" or not name or name in names:
        raise SystemExit(f"Missing or duplicate package name: {manifest}")
    names.add(name)

for file in python_files:
    ast.parse(file.read_bytes(), filename=str(file.relative_to(ROOT)))

print(f"Validated {len(manifests)} ROS manifests and {len(python_files)} Python files.")
