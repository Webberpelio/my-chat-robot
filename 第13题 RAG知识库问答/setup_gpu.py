#!/usr/bin/env python3
"""
GPU 环境检测与 PyTorch 安装脚本。

检测当前系统是否有支持 CUDA 11.8 的 GPU：
  - 有：自动卸载现有 torch 并安装 cu118 版本
  - 无：提示用户当前环境不支持 GPU 加速

使用方式：
  python setup_gpu.py
"""
import subprocess
import sys


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print(f"  > {' '.join(cmd)}")
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def has_nvidia_smi() -> bool:
    """检测 nvidia-smi 是否可用。"""
    try:
        result = run(["nvidia-smi"], check=False)
        return result.returncode == 0
    except FileNotFoundError:
        return False


def get_cuda_version_from_nvidia_smi() -> str | None:
    """从 nvidia-smi 输出中提取 CUDA 版本。"""
    try:
        result = run(["nvidia-smi"], check=False)
        if result.returncode != 0:
            return None
        for line in result.stdout.splitlines():
            if "CUDA Version" in line:
                # 典型格式: "CUDA Version: 11.8"
                parts = line.split("CUDA Version:")
                if len(parts) >= 2:
                    return parts[1].strip().split()[0]
        return None
    except Exception:
        return None


def parse_cuda_major_minor(version_str: str) -> tuple[int, int] | None:
    """解析 CUDA 版本字符串为主版本号和次版本号。"""
    try:
        parts = version_str.split(".")
        return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return None


def main():
    print("=" * 60)
    print("  GPU 环境检测与 PyTorch (CUDA 11.8) 安装脚本")
    print("=" * 60)
    print()

    # 1. 检测 nvidia-smi
    print("[1/3] 检测 NVIDIA GPU 驱动...")
    if not has_nvidia_smi():
        print()
        print("  ✗ 未检测到 nvidia-smi，当前系统可能没有安装 NVIDIA GPU 驱动。")
        print("  提示：请先安装 NVIDIA 显卡驱动，然后重新运行此脚本。")
        print("  下载地址：https://www.nvidia.cn/drivers/")
        sys.exit(1)

    print("  ✓ nvidia-smi 可用")
    print()

    # 2. 检测 CUDA 版本
    print("[2/3] 检测 CUDA 版本...")
    cuda_version = get_cuda_version_from_nvidia_smi()
    if cuda_version is None:
        print("  ✗ 无法从 nvidia-smi 获取 CUDA 版本信息。")
        print("  提示：请检查 nvidia-smi 输出是否正常。")
        sys.exit(1)

    print(f"  检测到 CUDA 版本: {cuda_version}")

    cuda_mm = parse_cuda_major_minor(cuda_version)
    if cuda_mm is None:
        print(f"  ✗ 无法解析 CUDA 版本: {cuda_version}")
        sys.exit(1)

    # CUDA 11.8 需要主版本=11, 次版本>=8
    major, minor = cuda_mm
    if major < 11 or (major == 11 and minor < 8):
        print()
        print(f"  ✗ 当前 CUDA 版本 {cuda_version} 低于 11.8，不支持 cu118 版本的 PyTorch。")
        print(f"  提示：请升级 NVIDIA 驱动以获得 CUDA 11.8 或更高版本支持。")
        print(f"  下载地址：https://www.nvidia.cn/drivers/")
        sys.exit(1)

    print(f"  ✓ CUDA {cuda_version} 满足 cu118 最低要求 (>=11.8)")
    print()

   # 3. 安装 PyTorch cu118
    print("[3/3] 安装 PyTorch (CUDA 11.8 版本)...")
    print("  卸载现有 torch...")
    run([sys.executable, "-m", "pip", "uninstall", "torch", "-y"], check=False)

    print("  安装 torch==2.7.1+cu118 (官方国内加速)...")
    print("  等待进度条显示（约2.8GB）...\n")

    result = subprocess.run(
        [
            sys.executable, "-m", "pip", "install",
            "torch==2.7.1",
            "--index-url", "https://download.pytorch.org/whl/cu118",
            "--no-cache-dir"
        ],
        text=True
    )

    if result.returncode != 0:
        print("\n  ✗ PyTorch 安装失败！手动命令：")
        print("  pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cu118")
        sys.exit(1)

    print("\n" + "="*60)
    print("  ✓ GPU 版 PyTorch 安装完成！")
    print("  下一步执行：pip install -r requirements.txt")
    print("="*60)


if __name__ == "__main__":
    main()
