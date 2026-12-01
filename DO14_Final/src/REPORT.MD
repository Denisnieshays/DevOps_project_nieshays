# DO14 - Final

<!-- TOC -->
* [DO14 - Final](#do14---final)
  * [Part 1. Настройка CI/CD](#part-1-настройка-cicd)
    * [п.1 Open-source проект](#п1-open-source-проект)
    * [п.2 Dockerfile](#п2-dockerfile)
    * [п.3 Модульные тесты](#п3-модульные-тесты)
    * [п.4 Helm-чарт](#п4-helm-чарт)
    * [п.5 GitLab Runner в Kubernetes](#п5-gitlab-runner-в-kubernetes)
    * [п.6 Пайплайн](#п6-пайплайн)
<!-- TOC -->

## Part 1. Настройка CI/CD

### п.1 Open-source проект

Взят [example-voting-app](https://github.com/dockersamples/example-voting-app) - учебная лаба
от Docker:

<img src="architecture.excalidraw.png" width="400">

- `vote` (Python/Flask) - веб-фронтенд голосования, кладёт голос в Redis
- `worker` (.NET/C#) - забирает голоса из Redis, пишет в Postgres
- `result` (Node.js/Express + Socket.IO) - веб-интерфейс с результатами в реальном времени
- `db` - PostgreSQL
- `redis` - очередь между `vote` и `worker`

3 микросервиса + БД + фронтенд (`vote`/`result`)

Из **open-source проекта** в `src/` перенесены только: [vote](vote), [worker](worker), [result](result),
[seed-data](seed-data), [healthchecks](healthchecks), [k8s-specifications](k8s-specifications),
[docker-compose.yml](docker-compose.yml), [LICENSE](LICENSE), [architecture.excalidraw.png](architecture.excalidraw.png)
и [UPSTREAM_README.md](UPSTREAM_README.md) (бывш. `README.md`)

### п.2 Dockerfile

У всех трёх сервисов Dockerfile'ы уже есть:

- [vote/Dockerfile](vote/Dockerfile)
- [worker/Dockerfile](worker/Dockerfile)
- [result/Dockerfile](result/Dockerfile)

_В начальном проекте был найден баг: в `result/server.js` был хендлер `app.get('/')` с `path.resolve(...)`,
при этом `path` нигде не импортирован. Не падал только потому, что `express.static`
зарегистрирован раньше и сам отдаёт `index.html` на `GET /` - до хендлера запрос не доходит. Мёртвый код, удалён_

### п.3 Модульные тесты

Написаны модульные тесты для всех трёх сервисов:

- `vote`: pytest, [test_app.py](vote/test_app.py)
- `result`: Jest, [votes.test.js](result/votes.test.js)
- `worker`: xUnit, [VotePayloadTests.cs](worker/Worker.Tests/VotePayloadTests.cs)

Будут запускаться в стадии `test` пайплайна

### п.4 Helm-чарт

Кластер тот же, что в **DO11-DO13** (3 узла Vagrant + k3s), kubeconfig скопирован под своё имя:

```bash
cp ~/.kube/do13-config ~/.kube/do14-config
```

```bash
export KUBECONFIG=~/.kube/do14-config
```

```bash
kubectl get nodes
```

>
> ![screen_1_01.png](screen/screen_1_01.png)
>

Все три ноды `Ready`

---

Чарт - зонтичный [voting-chart](voting-chart), по подчарту на компонент:

```
voting-chart/
├── Chart.yaml                 # dependencies на 5 подчартов
├── values.yaml                # global: registry, imageTag
├── templates/tests/           # helm test: psql, redis-cli ping, curl vote/result
└── charts/
    ├── vote/                  # Deployment + Service (LoadBalancer)
    ├── result/                # Deployment + Service (LoadBalancer)
    ├── worker/                # Deployment
    ├── redis/                 # Deployment + Service
    └── db/                    # Deployment + Service + PVC
```

```bash
# из src/voting-chart
helm dependency build
```

```bash
helm lint .
```

```bash
helm template test . --set global.imageTag=latest
```

>
> ![screen_1_02.png](screen/screen_1_02.png)
>

Рендерятся все 5 компонентов

### п.5 GitLab Runner в Kubernetes

Раннер ставится так же, как в **DO13**: Helm-чарт `gitlab/gitlab-runner` в namespace `gitlab-runner`,
Kubernetes executor, job'ы ходят в кластер через in-cluster `ServiceAccount` `ci-deployer`

[gitlab-runner-values.yaml](gitlab-runner-values.yaml) и [ci-deployer-rbac.yaml](ci-deployer-rbac.yaml)
перенесены из DO13. Values подходят без изменений, к конкретному проекту раннер привязывает токен
регистрации, а не values

В `ci-deployer-role` добавлены `persistentvolumeclaims`: у Postgres в чарте
PVC, без этого права `helm install` из пайплайна не создаст том

```bash
kubectl apply -f ci-deployer-rbac.yaml
```

```bash
kubectl create secret generic gitlab-runner-secret \
  --namespace gitlab-runner \
  --from-literal=runner-registration-token="<TOKEN>" \
  --from-literal=runner-token=""
```

>
> ![screen_1_03.png](screen/screen_1_03.png)
>

```bash
helm install gitlab-runner --namespace gitlab-runner -f gitlab-runner-values.yaml gitlab/gitlab-runner
```

```bash
kubectl get pods -n gitlab-runner
```

```bash
kubectl exec -n gitlab-runner deploy/gitlab-runner -- gitlab-runner verify
```

>
> ![screen_1_04.png](screen/screen_1_04.png)
>

Под `Running` (раннер зарегистрирован)

### п.6 Пайплайн

[.gitlab-ci.yml](../.gitlab-ci.yml) - 4 стадии:

- `build` - на любой ветке и на теге. В dind собираются `do14-vote`, `do14-worker`, `do14-result`
  и пушатся в registry кластера `192.168.10.100:30500`. Тег образа - короткий SHA коммита
- `test` - 4 параллельные джобы:
  - `unit-test-vote` - pytest
  - `unit-test-result` - Jest
  - `unit-test-worker` - `dotnet test`
  - `helm-test` - чарт ставится во временный namespace `test-<IID пайплайна>` с только что
    собранными образами, затем `helm test`, а после namespace удаляется
- `staging` - на теге, автоматически, namespace `staging`
- `prod` - на теге, вручную, namespace `prod`

`vote` и `result` - LoadBalancer, у каждого окружения свои порты, иначе ServiceLB не пробросит
второй сервис на тот же порт ноды:

| Окружение | vote | result |
|-----------|------|--------|
| prod      | 8080 | 8081   |
| staging   | 9080 | 9081   |
| test      | ClusterIP | ClusterIP |

Чтобы `helm install --wait` ждал реальной готовности приложения, а не только старта контейнера,
всем компонентам добавлены `readinessProbe`

---

>
> Первый запуск:
>
> ![screen_1_05.png](screen/screen_1_05.png)
>
> ![screen_1_06.png](screen/screen_1_06.png)
>

>
> `build` и модульные тесты прошли, упал `helm-test`:
>
> ![screen_1_07.png](screen/screen_1_07.png)
>

Все 4 теста `Succeeded`, но `helm test --logs` не нашёл под `test-release-test-db`: у тестовых подов
стояла `hook-delete-policy: hook-succeeded`, Helm удалял их сразу после успеха

Политика заменена на `before-hook-creation`: под живёт до следующего `helm test`, а в CI удаляется вместе с namespace

>
> Повторный запуск:
>
> ![screen_1_08.png](screen/screen_1_08.png)
>
> ![screen_1_09.png](screen/screen_1_09.png)
>

Все джобы `build` и `test` прошли

---

`staging` и `prod` запускаются только по тегу

Выпускаем релиз `v1.0.0`:

```bash
git tag v1.0.0
```

```bash
git push origin v1.0.0
```

>
> ![screen_1_10.png](screen/screen_1_10.png)
>

На теге идут `build` -> `staging` -> `prod`, модульные тесты и `helm-test` уже прошли на ветке.
`staging` выкатывается автоматически, `prod` ждёт ручного запуска:

>
> ![screen_1_11.png](screen/screen_1_11.png)
>
> ![screen_1_12.png](screen/screen_1_12.png)
>

`staging` - предрелизное окружение: тот же чарт и тот же образ `v1.0.0`, что пойдут в прод, но в
отдельном namespace со своей БД. Релиз проверяется на нём, после чего `prod` запускается вручную:

>
> ![screen_1_13.png](screen/screen_1_13.png)
>
> ![screen_1_14.png](screen/screen_1_14.png)
>

Все 3 джобы прошли

---

```bash
kubectl get pods,svc -n staging
```

```bash
kubectl get pods,svc -n prod
```

>
> ![screen_1_15.png](screen/screen_1_15.png)
>

В обоих namespace по 5 подов `Running`, `vote` и `result` - LoadBalancer со своими портами

Проверка prod, голосование на `8080`, результат на `8081`:

>
> ![screen_1_16.png](screen/screen_1_16.png)
>
> ![screen_1_17.png](screen/screen_1_17.png)
>
> ![screen_1_18.png](screen/screen_1_18.png)
>

Проверка staging, `9080` / `9081`:

>
> ![screen_1_19.png](screen/screen_1_19.png)
>
> ![screen_1_20.png](screen/screen_1_20.png)
>
> ![screen_1_21.png](screen/screen_1_21.png)
>

Голос проходит всю цепочку `vote` -> **Redis** -> `worker` -> **Postgres** -> `result`.

В prod голос за CATS, в staging за DOGS: у окружений отдельные БД, данные не пересекаются

---
