"""兼容旧入口：实际生成逻辑已迁移到项目根目录的 generate_data.py。

运行方式：python scripts/generate_mock_products.py
"""

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "generate_data.py"), run_name="__main__")
