# Kafka - Kubernetes LAB8

## Infrastructure

- Image: apache/kafka:4.4.0
- Mode: KRaft
- Deployment: kafka-deployment
- Service: kafka
- Broker port: 9092
- Controller port: 9093
- PVC: kafka-pvc
- Storage: 2Gi
- Replicas: 1

## Deployment

Run from the repository root.

```powershell
kubectl apply -f kubernetes/kafka/kafka-pvc.yaml
kubectl apply -f kubernetes/kafka/kafka-service.yaml
kubectl apply -f kubernetes/kafka/kafka-deployment.yaml

kubectl rollout status deployment/kafka-deployment --timeout=300s
```

## Create topics

```powershell
kubectl exec deployment/kafka-deployment -- /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic auth-events --partitions 1 --replication-factor 1 --config retention.ms=604800000

kubectl exec deployment/kafka-deployment -- /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic shipping-events --partitions 1 --replication-factor 1 --config retention.ms=604800000
```

## Verification

```powershell
kubectl get pods -l app=kafka

kubectl get pvc kafka-pvc

kubectl exec deployment/kafka-deployment -- /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list
```

## Consume events

```powershell
kubectl exec deployment/kafka-deployment -- /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic auth-events --from-beginning --timeout-ms 10000
```

```powershell
kubectl exec deployment/kafka-deployment -- /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic shipping-events --from-beginning --timeout-ms 10000
```

The console consumer exits after the configured
inactivity timeout.

## Persistence

Kafka data is stored in /var/lib/kafka/data.

Persistence was verified after replacement of the
Kafka pod.

The four previously published business events
remained accessible.

## Limitations

- Single broker and controller.
- Replication factor: 1.
- No high availability.
- PLAINTEXT communication inside the local cluster.
- Manual topic creation.
- Retention: seven days for business topics.

This configuration is intended for the local LAB8
Kubernetes environment, not production.
