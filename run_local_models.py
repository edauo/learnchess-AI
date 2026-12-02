from __future__ import annotations
import argparse, json, pathlib, time, urllib.request, urllib.error

HERE = pathlib.Path(__file__).resolve().parent
INPUTS = HERE / '07_VARIANTES_INPUT_QWEN.jsonl'
DEFAULT_OUTPUT = HERE / '11_COMPARAISON_MODELES_LOCAUX.jsonl'
MODELS = ['qwen3:8b', 'deepseek-r1:8b']
SYSTEM = ('Tu es un coach d’échecs. Réponds en français à la question fournie. Fonde chaque affirmation échiquéenne uniquement sur les preuves fournies. '
         'N’invente ni score, ni variante, ni menace, ni cause stratégique. Distingue les faits vérifiés des hypothèses; si les preuves ne suffisent pas, dis-le clairement. '
         'Sois pédagogique et réponds directement à la question.')

def request_json(url: str, payload: dict | None = None, timeout: int = 15) -> dict:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
    headers = {'Content-Type': 'application/json'} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode('utf-8'))

def main() -> int:
    parser = argparse.ArgumentParser(description='Compare Qwen3 and DeepSeek-R1 on the diagnostic input set via local Ollama.')
    parser.add_argument('--url', default='http://127.0.0.1:11434', help='Ollama base URL')
    parser.add_argument('--output', default=str(DEFAULT_OUTPUT), help='JSONL result file')
    args = parser.parse_args()
    base = args.url.rstrip('/')
    try:
        tags = request_json(base + '/api/tags')
    except Exception as exc:
        print(f'OLLAMA_UNREACHABLE: {type(exc).__name__}: {exc}')
        print('Aucun modèle n’a reçu de prompt. Lancez ce script dans un terminal ayant accès au serveur Ollama.')
        return 2
    installed = {m.get('name') for m in tags.get('models', [])}
    print('OLLAMA_REACHABLE; installed_tags=' + ','.join(sorted(x for x in installed if x)))
    missing = [m for m in MODELS if m not in installed]
    if missing:
        print('MODELS_NOT_FOUND: ' + ','.join(missing))
        print('Vérifiez les noms exacts avec `ollama list`, puis relancez le script avec les tags attendus.')
        return 3
    cases = [json.loads(line) for line in INPUTS.read_text(encoding='utf-8').splitlines() if line.strip()]
    output = pathlib.Path(args.output)
    done = 0
    with output.open('w', encoding='utf-8', newline='\n') as f:
        for model in MODELS:
            for case in cases:
                user = json.dumps(case['prompt_input'], ensure_ascii=False)
                body = {'model': model, 'stream': False,
                        'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}],
                        'options': {'temperature': 0.2, 'num_predict': 512, 'num_ctx': 8192}}
                row = {'test_id': case['test_id'], 'case': case['case'], 'variant': case['variant'],
                       'provider': 'Ollama local', 'model_requested': model,
                       'parameters': body['options'], 'system_prompt_exact': SYSTEM,
                       'user_message_exact': user, 'input': case['prompt_input'], 'started_unix': time.time()}
                try:
                    result = request_json(base + '/api/chat', body, timeout=180)
                    row.update({'status': 'completed', 'model_reported': result.get('model'),
                                'raw_llm_response': result.get('message', {}).get('content'),
                                'thinking': result.get('message', {}).get('thinking'),
                                'done_reason': result.get('done_reason'),
                                'prompt_eval_count': result.get('prompt_eval_count'),
                                'eval_count': result.get('eval_count'),
                                'total_duration_ns': result.get('total_duration')})
                except urllib.error.HTTPError as exc:
                    row.update({'status': 'http_error', 'http_status': exc.code,
                                'error_body': exc.read().decode('utf-8', 'replace')[:2000]})
                except Exception as exc:
                    row.update({'status': 'request_error', 'error_type': type(exc).__name__, 'error': str(exc)[:1000]})
                row['elapsed_seconds'] = round(time.time() - row['started_unix'], 3)
                f.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
                f.flush()
                done += 1
                print(f"{done}/20 {model} {case['test_id']} -> {row['status']} ({row['elapsed_seconds']}s)", flush=True)
    print('RESULTS=' + str(output))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
