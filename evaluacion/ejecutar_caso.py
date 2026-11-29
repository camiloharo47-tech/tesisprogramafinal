"""Ejecuta un caso con las condiciones fijadas para la evaluación auxiliar."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('caso', help='Por ejemplo SALON-02 o ESQUI-01')
    parser.add_argument('--carpeta', type=Path, default=Path.home() / 'Desktop' / 'RF')
    parser.add_argument('--validar', action='store_true')
    parser.add_argument('--contexto', type=int, default=32768,
                        help='Ventana de contexto de Ollama; por defecto 32768 tokens')
    args = parser.parse_args()
    if args.contexto < 10000:
        parser.error('--contexto debe ser al menos 10000 para la reserva del evaluador.')
    import re
    if not re.fullmatch(r'(SALON|ESQUI)-\d{2}', args.caso):
        parser.error('Usa un código como SALON-02 o ESQUI-01.')
    paths = [args.carpeta / f'{prefix}{args.caso}.txt' for prefix in ('', 'M.', 'A.')]
    for path in paths:
        if not path.is_file() or not path.read_text(encoding='utf-8-sig').strip():
            parser.error(f'Falta el archivo o está vacío: {path}')
    command = [sys.executable, '-X', 'utf8', str(Path(__file__).with_name('evaluar.py')),
               *map(str, paths), '--caso', args.caso,
               '--fase', 'piloto' if args.caso == 'SALON-01' else 'evaluacion',
               '--modelo', 'gemma3:12b', '--repeticiones', '1', '--contexto', str(args.contexto)]
    if args.validar:
        command.append('--validar')
    return subprocess.call(command)


if __name__ == '__main__':
    raise SystemExit(main())
