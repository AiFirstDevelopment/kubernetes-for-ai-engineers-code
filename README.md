# Kubernetes for AI Engineers: the code

The code for the book *Kubernetes for AI Engineers*: a small RAG chatbot, its image, and every Kubernetes manifest
that deploys it, with its vector database and its ingestion, on a cluster that runs on your own machine. The cluster
is free: no cloud account and no card.

The chatbot answers questions about the staff handbook of a bike-rental shop, six short files in [docs/](docs/).
`ingest.py` embeds them into Qdrant; `app.py` finds the passages nearest to a question and has Claude answer from them.

## What you need

- A Mac with [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) installed and running
  (`brew install --cask docker-desktop`).
- `kind`, `kubectl` and `uv`:

  ```
  brew install kind kubectl uv
  ```

- An Anthropic API key, in a file named `.env` in this folder, one line: `ANTHROPIC_API_KEY=` and then your key. Git
  ignores the file. Each question costs about $0.0001.

Written and tested on a Mac with Apple silicon.

## Run it yourself

From a clean clone to the chatbot answering in the cluster, about two minutes once Docker has the base images; the
first build and the first cluster download about 1.5 GB and take longer. What each step printed when the book was
written is in `runs/ch09-1-build.txt` to `runs/ch09-7-delete.txt`.

```
git clone https://github.com/AiFirstDevelopment/kubernetes-for-ai-engineers-code.git
cd kubernetes-for-ai-engineers-code
```

Create `.env` with your key (above). Build the image, create the cluster and put the image on its nodes:

```
docker build -t rag:0.1 .
kind create cluster --config kind.yaml
kind load docker-image rag:0.1 --name rag
```

The namespace, the settings and the key:

```
kubectl apply -f k8s/namespace.yaml
kubectl config set-context --current --namespace=rag
kubectl apply -f k8s/config.yaml
kubectl create secret generic chatbot-secret --from-env-file=.env
```

Qdrant, then the Job that fills it (`kubectl wait` gives up after 30 seconds; on a slow first run, add
`--timeout=120s`):

```
kubectl apply -f k8s/qdrant.yaml
kubectl rollout status statefulset/qdrant
kubectl apply -f k8s/ingest-job.yaml
kubectl wait --for=condition=complete job/ingest
```

The chatbot, its Service, metrics-server and the autoscaler:

```
kubectl apply -f k8s/metrics-server.yaml
kubectl apply -f k8s/chatbot.yaml -f k8s/chatbot-service.yaml -f k8s/chatbot-hpa.yaml
kubectl rollout status deployment/chatbot
```

Ask:

```
./ask.sh "How many days does a customer have to return a bike for a refund?"
```

```
A customer has 4 days from the day of pickup to return a bike for a full refund of the rental fee.
source: refunds.md
version: 0.1
```

Delete the cluster, with everything in it, and the images:

```
kind delete cluster --name rag
docker image rm rag:0.1
```

## One chapter at a time

Each chapter of the book has a git tag, and each section below runs at its chapter's tag: `git checkout ch03` gives
chapter 3's working state (and that tag's README), `git checkout main` comes back. The sections follow each other on
one cluster, from chapter 2's to chapter 9's `kind delete cluster`. What every command
printed when the book was written is in [runs/](runs/), one file per screen in the book, and the cost of the calls to
Claude is in [runs/ledger.json](runs/ledger.json).

`uv run pytest` runs the tests. They call no model, download nothing and need no Qdrant server.

## Chapter 1: the chatbot and its image

Start Qdrant on its standard port, 6333, download the embedding model (64 MB, once) and ingest the six files. If
another program already holds port 6333, stop it first: `ingest.py` and `app.py` look for Qdrant at
`http://localhost:6333`.

```
docker run -d --name rag-qdrant -p 6333:6333 qdrant/qdrant:v1.20.3
uv run fetch_model.py
uv run ingest.py
```

Start the chatbot. It keeps this terminal:

```
uv run --env-file .env uvicorn app:app --port 8000
```

Ask, from a second terminal in the same folder; then stop the chatbot with Control-C in the first:

```
PORT=8000 ./ask.sh "How many days does a customer have to return a bike for a refund?"
```

Build the image, run the chatbot from it, ask again, and remove both containers:

```
docker build -t rag:0.1 .
docker run -d --name rag-chatbot -p 8000:8000 --env-file .env -e QDRANT_URL=http://host.docker.internal:6333 rag:0.1
PORT=8000 ./ask.sh "How many days does a customer have to return a bike for a refund?"
docker rm -f rag-chatbot rag-qdrant
```

## Chapter 2: a cluster

Create the cluster, three nodes that are three Docker containers, and wait until `kubectl get nodes` shows all three
`Ready` (about 20 seconds):

```
kind create cluster --config kind.yaml
kubectl get nodes
```

Put the image built in chapter 1 on the nodes (`docker build -t rag:0.1 .` if it is not in Docker), create the `rag` namespace, and make it the namespace of every later command:

```
kind load docker-image rag:0.1 --name rag
kubectl apply -f k8s/namespace.yaml
kubectl config set-context --current --namespace=rag
```

## Chapter 3: Pods and Deployments

Deploy the chatbot, two replicas:

```
kubectl apply -f k8s/chatbot.yaml
kubectl get pods
```

At this tag the Pods crash, on purpose: nothing has given them the API key. `STATUS` shows `Error`, then
`CrashLoopBackOff`. The reason is in the log:

```
kubectl logs deployment/chatbot
kubectl describe pods -l app=chatbot
```

## Chapter 4: configuration and Secrets

Give the Pods their settings, a ConfigMap, and the API key, a Secret made from `.env`; then apply the Deployment
again, which now reads both:

```
kubectl apply -f k8s/config.yaml
kubectl create secret generic chatbot-secret --from-env-file=.env
kubectl apply -f k8s/chatbot.yaml
kubectl rollout status deployment/chatbot
kubectl get pods
```

Both Pods are `Running`.

## Chapter 5: Services

Give the chatbot an address, a Service, and ask for its health from the laptop:

```
kubectl apply -f k8s/chatbot-service.yaml
curl localhost:8080/healthz
```

`{"status":"ok"}` comes back through port 8080 of the laptop, which `kind.yaml` maps to the Service's port on a node.

## Chapter 6: the vector database, its disk and ingestion

Run Qdrant in the cluster, with a disk of its own, and wait for it:

```
kubectl apply -f k8s/qdrant.yaml
kubectl rollout status statefulset/qdrant
```

Fill it: a Job runs `ingest.py` from the chatbot's image, once.

```
kubectl apply -f k8s/ingest-job.yaml
kubectl wait --for=condition=complete job/ingest
kubectl logs job/ingest
```

Ask the chatbot in the cluster:

```
./ask.sh "How many days does a customer have to return a bike for a refund?"
```

To ingest again, delete the Job and apply it again: `kubectl delete job ingest`.

## Chapter 7: health and scale

Install metrics-server, which reports each Pod's CPU and memory, and wait about a minute for the first numbers:

```
kubectl apply -f k8s/metrics-server.yaml
kubectl -n kube-system rollout status deployment/metrics-server
kubectl top pods
```

If `kubectl top pods` says the metrics are not available yet, run it again a minute later.

Apply the Deployment again, now with probes, requests and limits, and the autoscaler that owns its replica count:

```
kubectl apply -f k8s/chatbot.yaml -f k8s/chatbot-hpa.yaml
kubectl rollout status deployment/chatbot
kubectl get hpa
```

Put a load on `/search` for 90 seconds and watch the replicas go from 2 to 5 and back to 2 (the watch stops by itself
after 4 minutes; if it stops before the count is back at 2, `kubectl get hpa` a minute later shows 2):

```
./load.sh 90 &
kubectl get hpa chatbot --watch --request-timeout=240s
```

## Chapter 8: rolling out a change

Apply the Deployment again: each container now waits 5 seconds before stopping (`preStop`), so the container goes on answering
while the cluster stops sending it requests.

```
kubectl apply -f k8s/chatbot.yaml
kubectl rollout status deployment/chatbot
```

Build version 0.2 of the image and put it on the nodes:

```
docker build -q -t rag:0.2 --build-arg VERSION=0.2 .
kind load docker-image rag:0.2 --name rag
```

Roll it out while a loop asks `/healthz` about five times a second for a minute; `wait` returns when the loop has counted
its answers. Then ask: the reply's `version` is 0.2.

```
./healthz-loop.sh 60 &
kubectl set image deployment/chatbot chatbot=rag:0.2
kubectl rollout status deployment/chatbot
wait
./ask.sh "How many days does a customer have to return a bike for a refund?"
```

Go back to 0.1 (kubectl warns that the Deployment was managed with `kubectl apply`; the rollback still runs):

```
kubectl rollout undo deployment/chatbot
kubectl rollout status deployment/chatbot
```

## Chapter 9: run it yourself

The commands under "Run it yourself" above, in order, from a clean clone; then delete the cluster and the images:

```
kind delete cluster --name rag
docker image rm rag:0.1
```

After chapter 8, `docker image rm rag:0.2` removes the second version too.

`runs/ch09-*.txt` is that run, from the image build to the deleted cluster.
