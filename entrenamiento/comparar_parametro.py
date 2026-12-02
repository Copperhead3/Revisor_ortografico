"""Compara métricas TEST del modelo base contra una variante de un hiperparámetro.
Ejemplo: python entrenamiento/comparar_parametro.py --param conf_ocr_min --valor 60
Requiere las dependencias de requirements.txt y Tesseract con idioma spa.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--param', default='conf_ocr_min', choices=['conf_ocr_min', 'razon_tilde', 'umbral_zipf', 'largo_minimo'])
    ap.add_argument('--valor', required=True, type=float)
    args = ap.parse_args()
    base = json.loads((RAIZ / 'modelo' / 'modelo.json').read_text(encoding='utf-8'))
    original = base['params'][args.param]
    with tempfile.TemporaryDirectory(prefix='ep3_experimento_') as td:
        modelo_alt = Path(td) / 'modelo'
        shutil.copytree(RAIZ / 'modelo', modelo_alt)
        base['params'][args.param] = int(args.valor) if args.param == 'largo_minimo' else args.valor
        (modelo_alt / 'modelo.json').write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding='utf-8')
        salida = Path(td) / 'evaluacion_alternativa.json'
        cmd = [sys.executable, str(RAIZ / 'entrenamiento' / 'evaluar.py'), '--datos', str(RAIZ / 'datos'),
               '--modelo', str(modelo_alt), '--particion', 'test', '--salida', str(salida)]
        subprocess.run(cmd, check=True, cwd=RAIZ)
        alt = json.loads(salida.read_text(encoding='utf-8'))['metricas']['todas']
    previo = json.loads((RAIZ / 'resultados' / 'evaluacion.json').read_text(encoding='utf-8'))['metricas']['todas']
    print(f'Parámetro: {args.param} | base={original} | alternativa={args.valor}')
    print('Nivel       accuracy   precision   recall      F1')
    for nivel in ('imagen', 'palabra'):
        b, a = previo[nivel], alt[nivel]
        acc_b = b.get('accuracy', float('nan')); acc_a = a.get('accuracy', float('nan'))
        print(f'{nivel:9} {acc_b:9.4f} {b["precision"]:11.4f} {b["recall"]:10.4f} {b["f1"]:8.4f}')
        print(f'{"alternat.":9} {acc_a:9.4f} {a["precision"]:11.4f} {a["recall"]:10.4f} {a["f1"]:8.4f}')
    print('No adopte la variante solo por mejorar accuracy: priorice recall/F1 y revise falsos positivos/negativos.')


if __name__ == '__main__':
    main()
