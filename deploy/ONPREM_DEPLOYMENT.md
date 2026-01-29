# OpenPI 推論サーバー - オンプレミス K8s デプロイガイド

## 前提条件

- Kubernetes クラスタ稼働中
- すべての計算ノードに以下がインストール済み：
  - NVIDIA GPU ドライバ
  - nvidia-docker または containerd + nvidia-runtime
  - kubelet が GPU リソースを認識している

## デプロイ手順

### 1️⃣ チェックポイントをホストマシンに配置

```bash
# すべての GPU ノードで実行
mkdir -p /data/openpi/checkpoints

# SSH でリモートからコピー
scp -r checkpoints/piper_1016_pi0/50000 root@worker:/data/openpi/checkpoints/piper_1016_pi0/
```

### 2️⃣ ディレクトリ権限を設定

```bash
# すべての GPU ノードで実行
chmod 755 /data/openpi/checkpoints -R
```

### 3️⃣ Helm でデプロイ

```bash
# オンプレミス用 values でデプロイ
helm install openpi-inference ./deploy/helm/openpi-inference \
  --namespace openpi \
  --create-namespace \
  -f deploy/helm/openpi-inference/values-onprem.yaml \
  --set image.repository=registry.local/openpi-server \
  --set image.tag=lean \
  --set checkpoint.hostPath.path=/data/openpi/checkpoints
```

### 4️⃣ デプロイを確認

```bash
# Pod の状態を確認
kubectl get pods -n openpi -w

# Pod が Running になるまで待機
# 例: openpi-inference-xxxxx-xxxxx   1/1     Running

# ログを確認
kubectl logs -n openpi -f -l app.kubernetes.io/name=openpi-inference

# サービスを確認
kubectl get svc -n openpi
```

### 5️⃣ 推論サーバーをテスト

```bash
# Port-forward でローカルから接続
kubectl port-forward -n openpi svc/openpi-inference 8000:8000 &

# Python クライアントでテスト
python3 <<'EOF'
from openpi_client.websocket_client_policy import WebsocketClientPolicy
import numpy as np

# クライアント作成
client = WebsocketClientPolicy(host="localhost", port=8000)

# ダミーデータで推論テスト
test_input = {
    "observation/image": np.zeros((224, 224, 3), dtype=np.uint8),
    "observation/wrist_image": np.zeros((224, 224, 3), dtype=np.uint8),
    "observation/state": np.zeros(7, dtype=np.float32),
    "prompt": "test action",
}

try:
    result = client.infer(test_input)
    print("✓ Inference successful!")
    print(f"Action shape: {result['actions'].shape}")
except Exception as e:
    print(f"✗ Error: {e}")
EOF
```

## トラブルシューティング

### Pod が Pending 状態

```bash
# 詳細情報を確認
kubectl describe pod -n openpi <pod-name>

# 出力例:
# - 0/3 nodes are available: 3 node(s) didn't match node selector

# 原因: nodeSelector が一致していない
# 解決: ラベルが正しく付与されているか確認
kubectl get nodes --show-labels

# 必要に応じてラベルを付与
kubectl label nodes <node> accelerator=nvidia-gpu
```

### Pod が CrashLoopBackOff

```bash
# ログを確認
kubectl logs -n openpi <pod-name>

# 一般的な原因:
# 1. チェックポイントが見つからない
#    → /data/openpi/checkpoints に正しくコピーされているか確認
# 2. イメージ pull エラー
#    → レジストリ認証情報を確認
# 3. GPU が認識されていない
#    → nvidia-smi で GPU ドライバを確認
```

### チェックポイント読み込みエラー

```bash
# Pod 内からマウント確認
kubectl exec -n openpi <pod-name> -- ls -la /app/checkpoints/

# ホストマシンからチェックポイント確認
ls -la /data/openpi/checkpoints/

# アクセス権限確認
ls -la /data/openpi/

# 必要に応じて権限変更
chmod 755 /data/openpi/ -R
```

### ディスク容量不足

```bash
# ノードの容量確認
kubectl top nodes

# Pod のディスク使用量確認
kubectl exec -n openpi <pod-name> -- df -h /app

# ホストマシンの空き容量確認
df -h /data/openpi/
```

## 運用

### ログ確認

```bash
# 全ポッドのログをストリーム表示
kubectl logs -n openpi -f -l app.kubernetes.io/name=openpi-inference

# 過去 100 行を表示
kubectl logs -n openpi -l app.kubernetes.io/name=openpi-inference --tail=100
```

### アップグレード

```bash
# チェックポイントを新バージョンに更新
# ホストマシンのチェックポイント更新

# Helm をアップグレード
helm upgrade openpi-inference ./deploy/helm/openpi-inference \
  -f deploy/helm/openpi-inference/values-onprem.yaml
```

### アンインストール

```bash
# Helm をアンインストール
helm uninstall openpi-inference -n openpi

# namespace も削除する場合
kubectl delete namespace openpi
```
