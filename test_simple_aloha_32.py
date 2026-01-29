import numpy as np
from openpi_client.websocket_client_policy import WebsocketClientPolicy

def test_aloha_32():
    client = WebsocketClientPolicy(host="localhost", port=8000)
    print(f"Server metadata: {client.get_server_metadata()}")
    
    # Try with 32-dim state (14-dim + 18 zeros padding)
    state_14 = np.ones(14, dtype=np.float32)
    state_32 = np.pad(state_14, (0, 18), mode='constant', constant_values=0)
    
    obs = {
        "state": state_32,
        "images": {
            "cam_high": np.random.randint(256, size=(3, 224, 224), dtype=np.uint8),
            "cam_low": np.random.randint(256, size=(3, 224, 224), dtype=np.uint8),
            "cam_left_wrist": np.random.randint(256, size=(3, 224, 224), dtype=np.uint8),
            "cam_right_wrist": np.random.randint(256, size=(3, 224, 224), dtype=np.uint8),
        },
        "prompt": "do something",
    }
    
    try:
        result = client.infer(obs)
        print("Success!")
        print(f"Action shape: {result.get('actions', np.array([])).shape if 'actions' in result else 'No actions'}")
        return True
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    test_aloha_32()
