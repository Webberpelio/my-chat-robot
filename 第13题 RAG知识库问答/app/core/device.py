"""
GPU 设备检测工具模块。
自动检测 CUDA 可用性，决定 embedding 模型使用的推理设备。
"""
from app.core.logger import logger


def detect_device() -> str:
    """检测最佳推理设备：有 CUDA GPU 则返回 'cuda'，否则返回 'cpu'。"""
    try:
        import torch
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            gpu_mem = getattr(props, "total_memory", getattr(props, "total_mem", 0)) / (1024 ** 3)
            logger.info(f"检测到 GPU: {gpu_name} ({gpu_mem:.1f} GB)，使用 CUDA 加速")
            return "cuda"
        else:
            logger.info("未检测到可用 GPU，使用 CPU 推理")
            return "cpu"
    except ImportError:
        logger.warning("torch 未安装或导入失败，使用 CPU 推理")
        return "cpu"
    except Exception as e:
        logger.warning(f"GPU 检测异常({type(e).__name__}: {e})，降级为 CPU 推理")
        return "cpu"


def is_gpu_available() -> bool:
    """快速判断 CUDA GPU 是否可用。"""
    try:
        import torch
        return torch.cuda.is_available()
    except Exception:
        return False
