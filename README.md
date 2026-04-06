## Структура

```text
aiops-quality-project/
├── app/main.py
├── model/train.py
├── helm/
├── argocd/application.yaml
├── grafana/dashboards.json
├── loki/promtail-config.yaml
├── prometheus/additionalScrapeConfigs.yaml
├── .gitlab-ci.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## Як запустити локально

```bash
pip install -r requirements.txt
python model/train.py
uvicorn app.main:app --reload
```

API буде доступний на `http://127.0.0.1:8000`.

## Як протестувати запит

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"features":[0.2,0.3,0.4]}'
```

Очікувана відповідь:

```json
{"prediction":0.38,"drift_detected":false,"model_version":"0.1.0"}
```

## Як перевірити логування

- Локально: дивитись stdout процесу `uvicorn`.
- У Kubernetes: `kubectl logs deployment/aiops-quality-project -n aiops-quality`.
- Promtail/Loki мають збирати stdout контейнера через `loki/promtail-config.yaml`, тому логи inference та drift будуть доступні і в Grafana Explore.

## Як перевірити спрацювання детектора

Відправте запит з feature, що перевищує поріг `DRIFT_THRESHOLD`:

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"features":[1.5,0.2,0.1]}'
```

Після цього:

- у відповіді буде `"drift_detected": true`
- в логах з'явиться `Drift detected`
- метрика `drift_detected_total` збільшиться

## Як розгорнути в кластер

1. Зібрати та запушити Docker image.
2. Оновити `helm/values.yaml` тегом образу.
3. Застосувати ArgoCD application:

```bash
kubectl apply -f argocd/application.yaml
```

4. Перевірити доступ:

```bash
kubectl port-forward svc/aiops-quality-project 8000:8000 -n aiops-quality
```

## Як перевірити моніторинг

- Метрики API доступні на `/metrics`.
- Prometheus має scrape job з `prometheus/additionalScrapeConfigs.yaml`.
- У Grafana імпортуйте `grafana/dashboards.json`.
- Перевірте графіки:
  - requests per minute
  - latency p95
  - drift alerts

## Як перевірити, що retrain pipeline працює

- У GitLab запустіть job `retrain-model` вручну або через webhook.
- Job виконає `python model/train.py`, збере новий `model.pkl`, потім `build-image` збере image.
- `update-helm-chart` оновить `helm/values.yaml`, після чого ArgoCD зможе підтягнути нову версію.

## Як оновити модель

1. Змінити логіку у `model/train.py`.
2. Перезапустити `retrain-model` у GitLab CI.
3. Дочекатися build нового image.
4. Переконатися, що Helm values оновлено новим тегом.
5. Перевірити, що ArgoCD синхронізував новий деплой.

## Перевірка вимог

- `kubectl port-forward` показує працюючий API через `/health` та `/predict`
- відповіді містять прогноз і логуються у stdout
- drift-події видно через `kubectl logs`
- Grafana може показувати трафік через метрики Prometheus
- GitLab CI містить job для retrain
- ArgoCD налаштований на auto-sync Helm-чарту

## Результати локальної перевірки

Сервіс було перевірено локально через `uvicorn app.main:app --reload`.

Перевірка збірки Docker-образу:

```bash
docker build -t aiops-quality-project:local .
```

Результат: Docker image був успішно зібраний локально без помилок.

Перевірка Python-коду:

```bash
python -m py_compile app/main.py model/train.py
```

Команда виконалась успішно без помилок.

Перевірка health endpoint:

```bash
curl http://127.0.0.1:8000/health
```

Результат:

```json
{"status":"ok","model_version":"0.1.0"}
```

Звичайний inference-запит:

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"features":[0.2,0.3,0.4]}'
```

Результат:

```json
{"prediction":0.44,"drift_detected":false,"model_version":"0.1.0"}
```

Запит, який викликає drift detection:

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"features":[1.5,0.2,0.1]}'
```

Результат:

```json
{"prediction":1.06,"drift_detected":true,"model_version":"0.1.0"}
```

Перевірка Prometheus metrics endpoint:

```bash
curl http://127.0.0.1:8000/metrics
```

Серед отриманих метрик підтверджено:

```text
inference_requests_total 3.0
drift_detected_total 2.0
inference_latency_seconds_count 3.0
```
