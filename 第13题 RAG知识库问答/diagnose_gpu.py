#!/usr/bin/env python3
"""
GPU 检测诊断脚本 - 用于诊断为什么项目启动时检测不到 GPU
运行方式: python diagnose_gpu.py
"""
import os
import sys

print("=" * 60)
print("GPU 检测诊断报告")
print("=" * 60)
print()

# 1. 检查 CUDA 相关环境变量
print("[1] CUDA 环境变量检查")
cuda_vars = [
    "CUDA_VISIBLE_DEVICES",
    "CUDA_HOME",
    "CUDA_PATH",
    "TORCH_CUDA_ARCH_LIST",
    "NVIDIA_VISIBLE_DEVICES",
    "HF_HUB_OFFLINE",
]
for var in cuda_vars:
    value = os.environ.get(var, "(未设置)")
    print(f"  {var} = {value}")
print()

# 2. 检查 torch 导入和 CUDA 可用性
print("[2] PyTorch CUDA 检测")
try:
    import torch
    print(f"  PyTorch 版本: {torch.__version__}")
    print(f"  CUDA 可用: {torch.cuda.is_available()}")
    print(f"  CUDA 版本: {torch.version.cuda if hasattr(torch.version, 'cuda') else 'N/A'}")
    print(f"  GPU 数量: {torch.cuda.device_count()}")

    if torch.cuda.is_available():
        print(f"  GPU 0 名称: {torch.cuda.get_device_name(0)}")
        print(f"  GPU 0 显存: {torch.cuda.get_device_properties(0).total_mem / 1024**3:.1f} GB")
except ImportError as e:
    print(f"  ✗ torch 导入失败: {e}")
except Exception as e:
    print(f"  ✗ 检测异常: {e}")
print()

# 3. 检查 sentence-transformers
print("[3] Sentence-Transformers 检测")
try:
    from sentence_transformers import SentenceTransformer
    print(f"  SentenceTransformer 已安装")

    # 测试在不同设备上的加载
    print("  测试 CPU 加载...")
    model_cpu = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
    print("  ✓ CPU 加载成功")

    if torch.cuda.is_available():
        print("  测试 CUDA 加载...")
        try:
            model_cuda = SentenceTransformer("all-MiniLM-L6-v2", device="cuda")
            print("  ✓ CUDA 加载成功")
            del model_cuda
        except Exception as e:
            print(f"  ✗ CUDA 加载失败: {e}")

    del model_cpu
except ImportError as e:
    print(f"  ✗ sentence-transformers 导入失败: {e}")
except Exception as e:
    print(f"  ✗ 检测异常: {e}")
print()

# 4. 测试 device.py 中的 detect_device 函数
print("[4] 测试 app.core.device 模块")
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from app.core.device import detect_device, is_gpu_available

    print(f"  detect_device() = {detect_device()}")
    print(f"  is_gpu_available() = {is_gpu_available()}")
except ImportError as e:
    print(f"  ✗ 模块导入失败: {e}")
except Exception as e:
    print(f"  ✗ 检测异常: {e}")
print()

# 5. 检查 nvidia-smi
print("[5] nvidia-smi 检查")
import subprocess
try:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
        capture_output=True,
        text=True,
        check=False
    )
    if result.returncode == 0:
        print(f"  {result.stdout.strip()}")
    else:
        print(f"  ✗ nvidia-smi 执行失败")
except FileNotFoundError:
    print("  ✗ nvidia-smi 未找到")
except Exception as e:
    print(f"  ✗ 异常: {e}")
print()

# 6. 结论
print("=" * 60)
print("诊断结论")
print("=" * 60)
if torch.cuda.is_available() if 'torch' in dir() else False:
    print("✓ PyTorch 可以检测到 CUDA")
    print()
    print("如果项目启动时仍然检测不到 GPU，可能的原因：")
    print("  1. uvicorn reload 模式的多进程问题 - 尝试不使用 reload")
    print("  2. 进程启动顺序问题 - 检查启动日志中的设备检测输出")
else:
    print("✗ PyTorch 无法检测到 CUDA")
    print()
    print("建议运行: python setup_gpu.py")
