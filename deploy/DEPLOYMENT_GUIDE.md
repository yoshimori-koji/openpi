# OpenPI 推論サーバー デプロイメントガイド

## GKE でのデプロイ

### 前提条件
- GKE クラスタが稼働中
- kubectl が設定済み
- Artifact Registry にイメージが存在

### デプロイ手順

```bash
# 1. namespace を作成
kubectl create namespace openpi

# 2. GCS からチェックポイントをダウンロード（推奨）
# Workload Identity を使用する場合
# Helm が自動的に initContainer でダウンロードします
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  -f deploy/helm/openpi-inference/values-gke.yaml \
  --set checkpoint.storageMethod=gcs \
  --set checkpoint.gcs.bucket=iret-ag-kddi-retailtech-openpi-checkpoints \
  --set checkpoint.gcs.path=piper_1016_pi0/50000

# または PVC を使用する場合
# 2a. PVC を作成（チェックポイント用）
kubectl apply -f - <<EOF
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: openpi-checkpoints-pvc
  namespace: openpi
spec:
  accessModes:
    - ReadOnlyMany
  resources:
    requests:
      storage: 100Gi
  storageClassName: "standard"
EOF

# 2b. チェックポイントを PVC にコピー
# 方法A: ローカルから kubectl cp でコピー
kubectl run -n openpi copy-checkpoint \
  --image=alpine:latest \
  -it --rm -- sleep 3600 &
sleep 10
kubectl cp checkpoints/piper_1016_pi0/99999 \
  openpi/copy-checkpoint:/mnt/checkpoints/piper_1016_pi0/
kubectl delete pod -n openpi copy-checkpoint

# 方法B: GCS から一時 Pod で gsutil コピー
kubectl run -n openpi gcs-copy \
  --image=google/cloud-sdk:latest \
  --serviceaccount=openpi-sa \
  -it --rm -- gsutil -m cp -r \
  gs://your-bucket/checkpoints/piper_1016_pi0/99999 \
  /mnt/checkpoints/piper_1016_pi0/

# 2c. Helm でデプロイ（PVC 使用）
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  -f deploy/helm/openpi-inference/values-gke.yaml

# 3. デプロイ確認
kubectl get pods -n openpi -w
kubectl logs -n openpi -l app.kubernetes.io/name=openpi-inference
```

---

## オンプレミス K8s でのデプロイ

### 前提条件
- K8s クラスタが稼働中
- すべての計算ノードに以下がインストール済み：
  - NVIDIA GPU ドライバ
  - nvidia-docker または containerd + nvidia-runtime
- チェックポイントファイルをホストマシンに配置済み

### デプロイ前の準備

#### Step 1: ホストマシンにチェックポイントを配置

```bash
# すべての計算ノードで実行
mkdir -p /data/openpi/checkpoints

# チェックポイントをコピー
# オプション A: NFS マウント
mount -t nfs nfs-server:/export/checkpoints /data/openpi/checkpoints

# オプション B: ローカルにコピー
scp -r checkpoints/piper_1016_pi0/99999 root@worker-node:/data/openpi/checkpoints/piper_1016_pi0/
```

#### Step 2: ノードラベルを設定（GPU ノード識別用）

```bash
# GPU ノードにラベルを付与
kubectl label nodes worker-1 accelerator=nvidia-gpu
kubectl label nodes worker-2 accelerator=nvidia-gpu

# または既存のラベルを確認
kubectl get nodes --show-labels | grep gpu
```

### デプロイ手順

```bash
# 1. namespace を作成
kubectl create namespace openpi

# 2. イメージレジストリの認証情報を設定（内部レジストリの場合）
kubectl create secret docker-registry regcred \
  --docker-server=internal-registry.example.com \
  --docker-username=user \
  --docker-password=pass \
  -n openpi

# 3. オンプレミス用 values でデプロイ
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  -f deploy/helm/openpi-inference/values-onprem.yaml \
  --set checkpoint.hostPath.path=/data/openpi/checkpoints \
  --set nodeSelector.accelerator=nvidia-gpu  # GPU ノード選択

# 4. デプロイ確認
kubectl get pods -n openpi -w
kubectl logs -n openpi -l app.kubernetes.io/name=openpi-inference -f
```

### トラブルシューティング

#### Pod が Pending 状態

```bash
# イベント確認
kubectl describe pod -n openpi <pod-name>

# ノードの確認
kubectl get nodes
kubectl describe node <node-name>

# ストレージマウント確認
kubectl exec -n openpi <pod-name> -- ls -la /app/checkpoints
```

#### イメージ Pull エラー

```bash
# イメージレジストリへのアクセス確認
kubectl logs -n openpi <pod-name>

# レジストリ認証情報を更新
kubectl create secret docker-registry regcred \
  --docker-server=... \
  --docker-username=... \
  --docker-password=... \
  -n openpi \
  --dry-run=client -o yaml | kubectl apply -f -
```

#### チェックポイント読み込みエラー

```bash
# ホストマシン上のチェックポイント権限確認
ls -la /data/openpi/checkpoints/

# Pod 内からマウント確認
kubectl exec -n openpi <pod-name> -- ls -la /app/checkpoints/

# 必要に応じて権限変更
chmod 755 /data/openpi/checkpoints -R
```