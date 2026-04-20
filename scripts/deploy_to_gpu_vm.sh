#!/usr/bin/env bash
# deploy_to_gpu_vm.sh — bootstrap cuadmix on a remote NVIDIA GPU VM.
#
# Assumes the VM has:
#  - NVIDIA driver + CUDA runtime installed (check: nvidia-smi)
#  - Python 3.10+ available (apt install python3-venv)
#  - Network access to PyPI + pytorch.org wheels
#
# The script is idempotent. Re-run when the source changes.
#
# Edit the three config vars below for your VM, then run.

set -euo pipefail

INSTANCE="my-gpu-vm"                       # hostname or gcloud instance name
SSH_CMD="ssh ${INSTANCE}"                  # or: "gcloud compute ssh ${INSTANCE} --zone=ZONE --tunnel-through-iap"
SCP_CMD="scp"                              # or equivalent
REMOTE_ROOT="/tmp/cuadmix-work"

here() { cd "$(dirname "$0")/.."; }
here

echo "▶ Packaging cuadmix source ..."
rsync -a --exclude='.venv' --exclude='__pycache__' --exclude='*.pyc' \
      --exclude='.pytest_cache' --exclude='.git' --exclude='dist' --exclude='build' \
      "$(pwd)/" /tmp/cuadmix-clean/
tar -czf /tmp/cuadmix-src.tgz -C /tmp cuadmix-clean

echo "▶ Uploading to ${INSTANCE} ..."
${SCP_CMD} /tmp/cuadmix-src.tgz "${INSTANCE}:/tmp/"

echo "▶ Installing on ${INSTANCE} ..."
${SSH_CMD} "
  set -e
  sudo apt-get install -y python3-venv python3-pip >/dev/null 2>&1 || true
  rm -rf ${REMOTE_ROOT} && mkdir -p ${REMOTE_ROOT}
  tar -xzf /tmp/cuadmix-src.tgz -C ${REMOTE_ROOT}
  cd ${REMOTE_ROOT}/cuadmix-clean
  python3 -m venv .venv
  .venv/bin/pip install --quiet --upgrade pip wheel
  # PyTorch with matching CUDA — change cu128 to your CUDA version as needed
  .venv/bin/pip install --quiet torch --index-url https://download.pytorch.org/whl/cu128
  .venv/bin/pip install --quiet -e .
  .venv/bin/python -c 'import torch, cuadmix; print(\"cuadmix\", cuadmix.__version__); print(\"torch\", torch.__version__); print(\"cuda:\", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"\")'
"

echo
echo "✓ Done. Run cuadmix on the GPU VM with, e.g.:"
echo "   ${SSH_CMD} 'cd ${REMOTE_ROOT}/cuadmix-clean && \\"
echo "               .venv/bin/python -m cuadmix.cli <bed-prefix> <K> --supervised --device cuda'"
