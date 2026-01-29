# Copilot Instructions for openpi

These instructions help AI coding agents work productively in this repo by summarizing architecture, workflows, and project-specific conventions.

## Big Picture
- **Models:** Vision‑Language‑Action (VLA) models `pi0` (diffusion) and `pi0_fast` (autoregressive FAST) under [src/openpi/models](src/openpi/models).
- **Policies:** Runtime wrapper `Policy` with input/output transform pipelines in [src/openpi/policies](src/openpi/policies); trained policies created via [policy_config.py](src/openpi/policies/policy_config.py).
- **Transforms:** Declarative data transforms in [src/openpi/transforms.py](src/openpi/transforms.py) compose the data flow from raw env → model inputs → model outputs → env actions.
- **Training:** Config-driven pipeline in [src/openpi/training](src/openpi/training) orchestrated by [scripts/train.py](scripts/train.py).
- **Serving:** WebSocket policy server in [src/openpi/serving/websocket_policy_server.py](src/openpi/serving/websocket_policy_server.py); remote usage documented in [docs/remote_inference.md](docs/remote_inference.md).
- **Client:** Minimal client package in [packages/openpi-client](packages/openpi-client) with `WebsocketClientPolicy` for querying servers.

## Data & Transforms (critical)
- **Observation schema:** `Observation.from_dict()` in [model.py](src/openpi/models/model.py#L57) expects nested dict: `image{base_0_rgb,left_wrist_0_rgb,right_wrist_0_rgb}`, `image_mask`, `state`, optional `tokenized_prompt(+mask)` and FAST-specific masks.
- **Image handling:** Server-side `preprocess_observation()` resizes/pads to 224×224; clients should also resize/uint8 to reduce bandwidth (see [openpi_client/image_tools.py](packages/openpi-client/src/openpi_client/image_tools.py)).
- **Normalization:** Use `Normalize`/`Unnormalize` with stats loaded from the checkpoint’s `assets/<asset_id>` (see [policy_config.py](src/openpi/policies/policy_config.py#L36)). Quantile normalization supported; see [docs/norm_stats.md](docs/norm_stats.md).
- **Tokenization:** `pi0` uses `TokenizePrompt`; `pi0_fast` uses `TokenizeFASTInputs` and `ExtractFASTActions` to decode tokens into actions (see [transforms.py](src/openpi/transforms.py)).
- **Repacking:** Use `RepackTransform`/`transform_dict()` to rename/reshape incoming env data to the model schema.

## Core Workflows (commands)
- **Install (uv):**
  ```bash
  GIT_LFS_SKIP_SMUDGE=1 uv sync
  GIT_LFS_SKIP_SMUDGE=1 uv pip install -e .
  ```
- **Compute norm stats:**
  ```bash
  uv run scripts/compute_norm_stats.py --config-name <train_config>
  ```
- **Train (single node, FSDP):**
  ```bash
  XLA_PYTHON_CLIENT_MEM_FRACTION=0.9 \
  uv run scripts/train.py <train_config> --exp-name=<name> --overwrite
  ```
- **Serve trained checkpoint:**
  ```bash
  uv run scripts/serve_policy.py policy:checkpoint \
    --policy.config=<train_config> --policy.dir=<ckpt_dir> --port 8000
  ```
- **Default remote server (env):** `uv run scripts/serve_policy.py --env=[DROID|ALOHA|LIBERO]`

## Remote Inference
- **Server:** Streams actions over WebSocket; first frame is metadata; subsequent frames are `infer()` results with timing (see [websocket_policy_server.py](src/openpi/serving/websocket_policy_server.py#L15)).
- **Client:**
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
- **K8s:** See [deploy/k8s/openpi-server.yaml](deploy/k8s/openpi-server.yaml) for `SERVER_ARGS` pattern, `OPENPI_DATA_HOME`, GPU limits, health probes.

## Conventions & Patterns
- **Transforms are unbatched:** Operate on numpy leaves; batching/JAX arrays happen inside policy `.infer()` (see [policy.py](src/openpi/policies/policy.py#L26)).
- **FAST vs diffusion:** FAST pipelines add token masks and post‑decode actions; diffusion (`pi0`) predicts action chunks directly.
- **Checkpoints:** Params in `params/` restored with `restore_params()` handling `nnx.State` `value` suffix (see [model.py](src/openpi/models/model.py#L167)).
- **Device sharding:** Training uses FSDP via `fsdp_devices` and Orbax checkpoints; single‑node only per README.
- **Examples:** End‑to‑end env adapters and Docker compose files in [examples/*](examples) and per‑env READMEs.

## Where to Modify
- **New robot/env:** Add repack + data/model transforms; update training config in [src/openpi/training/config.py](src/openpi/training/config.py) and env‑specific policy in [src/openpi/policies](src/openpi/policies).
- **Serving tweaks:** Edit [scripts/serve_policy.py](scripts/serve_policy.py) for ports/prompts/recording; extend [websocket_policy_server.py](src/openpi/serving/websocket_policy_server.py) for auth/health.

If any section is unclear or missing details for your use case, tell me what you’re building (robot/env, training data, deploy target), and I’ll refine these instructions.