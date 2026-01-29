#!/usr/bin/env python3
"""OpenPI 推論サーバーのテストスクリプト"""

import numpy as np
from openpi_client.websocket_client_policy import WebsocketClientPolicy

def test_inference():
    """推論サーバーに接続してテスト推論を実行"""
    
    print("🔌 推論サーバーに接続中 (localhost:8000)...")
    try:
        client = WebsocketClientPolicy(host="localhost", port=8000)
        print("✓ 接続成功")
    except Exception as e:
        print(f"✗ 接続エラー: {e}")
        return
    
    # ダミーの観測データを作成 (ALOHA format)
    print("\n📊 テストデータを準備中...")
    test_observation = {
        "images": {
            "cam_high": np.zeros((224, 224, 3), dtype=np.uint8),
            "cam_left_wrist": np.zeros((224, 224, 3), dtype=np.uint8),
            "cam_right_wrist": np.zeros((224, 224, 3), dtype=np.uint8),
        },
        "state": np.zeros(32, dtype=np.float32),  # piper_1016_pi0 expects 32-dim state
        "prompt": "pick up the fork",
    }
    print(f"  - cam_high: {test_observation['images']['cam_high'].shape}")
    print(f"  - cam_left_wrist: {test_observation['images']['cam_left_wrist'].shape}")
    print(f"  - cam_right_wrist: {test_observation['images']['cam_right_wrist'].shape}")
    print(f"  - State: {test_observation['state'].shape}")
    print(f"  - Prompt: '{test_observation['prompt']}'")
    
    # 推論を実行
    print("\n🤖 推論を実行中...")
    try:
        result = client.infer(test_observation)
        print("✓ 推論成功！")
        
        # 結果を表示
        if "actions" in result:
            actions = result["actions"]
            print(f"\n📈 推論結果:")
            print(f"  - Action shape: {actions.shape}")
            print(f"  - Action dtype: {actions.dtype}")
            print(f"  - Action range: [{actions.min():.4f}, {actions.max():.4f}]")
            print(f"  - First action: {actions[0] if len(actions) > 0 else 'N/A'}")
        else:
            print(f"\n📋 結果: {result}")
            
    except Exception as e:
        print(f"✗ 推論エラー: {e}")
        import traceback
        traceback.print_exc()
        return
    
    print("\n✅ テスト完了")

if __name__ == "__main__":
    test_inference()
