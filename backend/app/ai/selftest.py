"""Check PyTorch inside the AI worker: python -m app.ai.selftest [--require-cuda]"""

import argparse
import sys

import torch
import torchvision

from app.ai.device import gpu_memory, select_device


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-cuda", action="store_true", help="fail instead of using the CPU")
    args = parser.parse_args(argv)

    print(f"torch          {torch.__version__}")
    print(f"torchvision    {torchvision.__version__}")
    print(f"CUDA runtime   {torch.version.cuda}")
    print(f"CUDA available {torch.cuda.is_available()}")
    try:
        info = select_device("cuda" if args.require_cuda else "auto")
    except RuntimeError as error:
        print(f"RESULT         FAIL: {error}")
        return 1
    if info.type == "cuda":
        print(f"GPU            {info.name}, capability {torch.cuda.get_device_capability(0)}")

    a = torch.randn(1024, 1024, device=info.type)
    product = a @ torch.eye(1024, device=info.type)
    if not torch.allclose(product, a):
        print("RESULT         FAIL: wrong matrix multiplication result")
        return 1
    if info.type == "cuda":
        torch.cuda.synchronize()
        print(f"GPU memory     {gpu_memory()} MB (total, free)")
    print(f"matrix 1024    ok on {product.device}")
    print(f"RESULT         PASS on {info.type}" + (f" ({info.reason})" if info.type == "cpu" else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
