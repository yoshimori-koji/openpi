# OpenPI Inference Server Helm Chart

このHelmチャートは、ファインチューニング済みのOpenPIモデルを使用した推論サーバーをKubernetesにシンプルにデプロイします。

## 前提条件

- Kubernetes 1.20以上
- Helm 3.0以上
- NVIDIA GPU搭載ノード（GPU Operatorインストール済み）
- Docker（イメージビルド用）

## GKE での推論サーバーのセットアップ

GKE で推論サーバーをデプロイする場合、詳細なガイドは [deploy/gke/README.md](../gke/README.md) を参照してください。

## クイックスタート

### 1. Dockerイメージのビルド

```bash
# リポジトリのルートディレクトリから実行
cd /path/to/openpi

# Dockerイメージをビルド（チェックポイント不要、ボリュームマウントで提供）
docker build -t us-central1-docker.pkg.dev/iret-ag-kddi-retailtech/openpi/openpi-server:latest \
  -f deploy/docker/inference.Dockerfile .

# コンテナレジストリにプッシュ
docker push us-central1-docker.pkg.dev/iret-ag-kddi-retailtech/openpi/openpi-server:latest
```

### 2. Helmチャートのデプロイ

```bash
# namespaceを作成（必要に応じて）
kubectl create namespace openpi

# Helmチャートをインストール
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  --set image.tag=latest
```

### 3. デプロイの確認

```bash
# Podの状態を確認
kubectl get pods -n openpi

# サービスの状態を確認
kubectl get svc -n openpi

# ログを確認
kubectl logs -n openpi -l app.kubernetes.io/name=openpi-inference
```

### 4. 推論サーバーへの接続

#### ローカルからport-forwardで接続

```bash
kubectl port-forward -n openpi svc/openpi-inference 8000:8000
```

その後、Pythonクライアントから接続：

```python
from openpi_client.websocket_client_policy import WebsocketClientPolicy

client = WebsocketClientPolicy(host="localhost", port=8000)
action_chunk = client.infer({
    "observation/image": ...,  # resized uint8
    "observation/wrist_image": ...,  # resized uint8
    "observation/state": state,
    "prompt": "pick up the fork",
})["actions"]
```

#### クラスタ内から接続

サービス名を使用して接続：

```python
client = WebsocketClientPolicy(
    host="openpi-inference.openpi.svc.cluster.local",
    port=8000
)
```

## GKE Autopilot での GPU 対応

デプロイメントはデフォルトで GKE Autopilot 用に最適化されています。GPU リクエストを検出すると、GKE が自動的に NVIDIA L4 GPU 搭載ノードをプロビジョニングします。

チェックポイント配信とマウント方法については、[deploy/gke/README.md](../gke/README.md) を参照してください。

### GCS からチェックポイントをダウンロード（GKE/GDC 推奨）

initContainer で GCS からチェックポイントを自動ダウンロードします。

```bash
# バケット名とパスを設定してデプロイ
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  -f values-gke.yaml \
  --set checkpoint.storageMethod=gcs \
  --set checkpoint.gcs.bucket=your-bucket-name \
  --set checkpoint.gcs.path=piper_1016_pi0/50000
```

## 設定オプション

主要な設定項目を `values.yaml` でカスタマイズできます：

### 基本設定

```yaml
replicaCount: 1

image:
  repository: us-central1-docker.pkg.dev/iret-ag-kddi-retailtech/openpi/openpi-server
  tag: "latest"
  pullPolicy: Always

server:
  args: "policy:checkpoint --policy.config=piper_1016_pi0 --policy.dir=/app/checkpoints/piper_1016_pi0/99999 --port 8000"
  port: 8000

resources:
  limits:
    nvidia.com/gpu: 1
    memory: 16Gi
    cpu: 4
  requests:
    nvidia.com/gpu: 1
    memory: 8Gi
    cpu: 2
```

## チェックポイントストレージの選択

openpi-inferenceは複数のチェックポイントストレージ方法をサポートしています：

### 1. PVC (Persistent Volume Claim) - 本番環境推奨

```yaml
checkpoint:
  enabled: true
  storageMethod: "pvc"
  pvc:
    name: "openpi-checkpoints-pvc"
```

### 2. Google Cloud Storage (GCS)

#### initContainer でダウンロード（GKE/GDC 推奨⭐️）

initContainer で GCS から直接チェックポイントをダウンロードし、emptyDir に展開します。

```yaml
checkpoint:
  enabled: true
  storageMethod: "gcs"
  gcs:
    bucket: "your-bucket-name"
    path: "piper_1016_pi0/50000"
    sizeLimit: "50Gi"
```

**利点:**
- 追加インフラ不要（Filestore、NFS サーバー不要）
- GKE と GDC Connected 両方で動作
- Workload Identity で認証
- 起動時のみダウンロード、実行中は高速アクセス

### 3. hostPath - 開発環境用

```yaml
checkpoint:
  enabled: true
  storageMethod: "hostPath"
  hostPath:
    path: "/data/checkpoints"
```

## カスタマイズ例

### 異なるチェックポイントを使用

```bash
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  --set server.args="policy:checkpoint --policy.config=my_config --policy.dir=/app/checkpoints/my_model/12345 --port 8000"
```

### リソースを調整

```bash
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  --set resources.limits.memory=32Gi \
  --set resources.requests.memory=16Gi
```

### 特定のGPUノードにデプロイ

```bash
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  --set nodeSelector."nvidia\.com/gpu\.present"=true
```

## 管理コマンド

### アップグレード

```bash
helm upgrade openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  --set image.tag=v1.0.1
```

### ロールバック

```bash
helm rollback openpi-inference -n openpi
```

### アンインストール

```bash
helm uninstall openpi-inference -n openpi
```

## トラブルシューティング

### Podが起動しない

```bash
# イベントを確認
kubectl describe pod -n openpi -l app.kubernetes.io/name=openpi-inference

# ログを確認
kubectl logs -n openpi -l app.kubernetes.io/name=openpi-inference
```

### GPU認識の問題

```bash
# GPUが利用可能か確認
kubectl describe node <node-name> | grep nvidia.com/gpu

# GPU Operatorの状態を確認
kubectl get pods -n gpu-operator
```

### WebSocket接続エラー

ヘルスチェックエンドポイントを確認：

```bash
kubectl port-forward -n openpi svc/openpi-inference 8000:8000
curl http://localhost:8000/healthz
```

## 参考資料

- [OpenPI Documentation](https://github.com/Physical-Intelligence/openpi)
- [Remote Inference Guide](../../../docs/remote_inference.md)
- [GKE Deployment Guide](../gke/README.md)
