# LAB9 - HPA Validation - Auth and Shipping

## Configuration

- Kubernetes: Minikube
- Metrics Server: enabled
- CPU request: 200m per pod
- CPU limit: 500m per pod
- Target CPU utilization: 70%
- Minimum replicas: 1
- Maximum replicas: 6
- Load testing tool: Fortio 1.77.0

## Theoretical results

Initial replicas: 3

Normal traffic:
- CPU: 40m
- Utilization: 20%
- Desired replicas: ceil(3 * 20 / 70) = 1

Flash Sale:
- CPU: 180m
- Utilization: 90%
- Desired replicas: ceil(3 * 90 / 70) = 4

## Experimental results

| Metric | Auth | Shipping |
|---|---|---|
| Normal traffic | 5 req/s | 5 req/s |
| Normal CPU | approximately 36m | 40m |
| Normal HTTP 200 | 1200/1200 | 1200/1200 |
| Normal latency | 13.540 ms | 13.425 ms |
| Flash Sale traffic | 25 req/s | 19 req/s |
| Flash Sale CPU before scaling | approximately 242m | 174m |
| Flash Sale HTTP 200 | 6000/6000 | 4560/4560 |
| Flash Sale latency | 28.200 ms | 26.839 ms |
| Automatic scale-up | 1 to 2 | 1 to 2 |
| Automatic scale-down | 2 to 1 | 2 to 1 |

## Authentication

Auth load tests used a valid JWT on /api/auth/me/.
All measured requests in the final authenticated tests
returned HTTP 200.

## Infrastructure adaptation

NGINX now routes requests through Kubernetes Services
instead of fixed pod IP addresses.

This supports dynamic replica creation and removal.

## Limitations

- Experimental tests started with one replica instead of three.
- Auth Flash Sale reached 242m instead of the target of 180m.
- Auth normal CPU was estimated from the final HPA reading.
- The previous NGINX weighted distribution was replaced.
- Historical Metrics Server warnings were observed after restart.
- These warnings did not prevent successful final scaling tests.

## Final validation

Both Auth and Shipping automatically scaled from one
to two replicas and returned to one replica.

All deployments were ready after the tests.

The HPA functional validation is complete.
