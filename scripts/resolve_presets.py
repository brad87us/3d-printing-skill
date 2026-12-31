"""Resolve actual installed Bambu vendor preset inheritance into explicit CLI configs."""
import argparse
import json
from pathlib import Path


def resolve(directory, name, seen=()):
    """Load a named preset and merge parent values before child overrides."""
    if name in seen:
        raise ValueError(f'Circular inheritance: {seen+(name,)}')
    # A preset name is not a path supplied by the caller.
    if Path(name).name != name or '/' in name or chr(92) in name:
        raise ValueError('Invalid preset name')

    preset_path = directory / (name + '.json')
    if not preset_path.is_file():
        raise ValueError(f'Preset not available: {name}')
    config = json.loads(preset_path.read_text())
    parent = config.pop('inherits', None)

    if config.get('name') != name:
        raise ValueError(f'Name mismatch: {preset_path.name}')

    resolved = resolve(directory, parent, seen + (name,)) if parent else {}
    resolved.update(config)
    return resolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('vendor_root', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--machine', required=True)
    parser.add_argument('--process', required=True)
    parser.add_argument('--filament', required=True, action='append')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # The slicer expects distinct machine, process and ordered filament configs.
    selected = [
        ('machine', args.machine, 'printer_settings_id', 'machine.json'),
        ('process', args.process, 'print_settings_id', 'process.json'),
    ]
    selected.extend(
        ('filament', name, 'filament_settings_id', f'filament_{index}.json')
        for index, name in enumerate(args.filament, 1)
    )

    # Resolve all requested presets before writing any of the output files.
    resolved = []
    for kind, name, key, filename in selected:
        data = resolve(args.vendor_root / kind, name)
        data[key] = [name] if kind == 'filament' else name
        resolved.append((filename, data))

    for filename, data in resolved:
        (args.output / filename).write_text(json.dumps(data, indent=2))
        print(filename, data['name'])


if __name__ == '__main__':
    main()
