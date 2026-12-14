# The check before the code (plan, Order of work, step 1)

Run on 2026-12-14 on a MacBook Pro (Apple silicon, macOS, Docker Desktop 29.10.1 with the containerd image store:
`Storage Driver: overlayfs`, `driver-type: io.containerd.snapshotter.v1`, 12 CPUs and 7.7 GiB given to Docker),
with kind v0.33.0, kubectl v1.36.1 and uv 0.13.9. Every item passed.

| # | The plan asks | Measured | Result |
|---|---|---|---|
| 1 | fastembed's small model embeds the six files on this Mac in seconds | `BAAI/bge-small-en-v1.5` (fastembed 0.10.0, 384 dimensions): downloaded once in 7.8 s (64 MB in `models/`); loaded in 0.08 s; the 18 chunks of the six files embedded in 0.08 s on the CPU | pass |
| 2 | the image stays under about 1 GB | `rag:0.1` is 725 MB (`docker image ls`), with the code, the six documents and the model; it loads the model with the network off (`docker run --network none`) | pass |
| 3 | `kind load docker-image` works with this Docker's image store, or the archive route does | `kind load docker-image rag:0.1 --name rag` loaded the image onto all three nodes in 10 s, with the containerd image store on; the archive route was not needed | pass |
| 4 | a three-node kind cluster starts | `kind create cluster --config kind.yaml` (node image `kindest/node:v1.37.0`, pinned by digest) returned in 72 s; the three nodes were Ready about 20 s later | pass |
| 5 | the mapped port answers | with the chatbot's NodePort Service on 30080, `curl localhost:8080/healthz` on the Mac returned `{"status":"ok"}` | pass |
| 6 | the `standard` StorageClass keeps Qdrant's data across a Pod delete | Qdrant v1.20.3 as a StatefulSet with a 1 Gi claim on `standard` (`rancher.io/local-path`); after the ingest Job, `./ask.sh` answered; `kubectl delete pod qdrant-0`; the new Pod bound the same claim and `./ask.sh` answered the same, with no second ingest | pass |
| 7 | metrics-server reports | metrics-server v0.9.1 with `--kubelet-insecure-tls`: `kubectl top nodes` and `kubectl top pods` reported about 45 s after its rollout | pass |

## Found on the way

- **Port 6333 was taken on this Mac during the check** by another project's Qdrant container, so the check published
  Qdrant on port 6335. The code and the book use Qdrant's standard port, 6333, on the laptop and in the cluster.
- **The embedding model must be loaded before the first request.** With the model loaded lazily inside the request,
  eight parallel requests each started their own load in a new Pod and the container was OOMKilled at 512 Mi, four
  times in two minutes. `app.py` now loads the model once at startup (FastAPI's `lifespan`); the same load then ran
  with no restart, the chatbot's Pods at about 270 Mi each.
- **The autoscaler:** with requests of 250m CPU and a 50% target, `./load.sh 90` (eight loops on `/search`) took the
  Deployment from 2 replicas to 5 in about 45 s, and the 60-second scale-down window brought it back to 2 about 75 s
  after the load ended.
- **The rolling update:** a loop on `/healthz` five times a second through the NodePort lost 2 of 202 requests
  during a rollout without a `preStop` sleep, and 1 of 197 and then 0 of about 190 in two rollouts with
  `preStop: sleep 5`. For a few seconds after `kubectl rollout status` returns, a request can still reach a Pod of
  the old version.
- **A cluster is needed for `kubectl apply --dry-run=client`:** kubectl asks the API server which kinds exist. The
  dry run is done with the kind cluster up, and the GitHub Actions workflow starts a kind cluster for it.
- One `/ask` costs about $0.00007 with `claude-haiku-5-5` (304 input tokens, about 80 output tokens).
