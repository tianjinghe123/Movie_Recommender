import sys
print("正在载入系统依赖项 (NumPy, SciPy, Scikit-Learn, Pandas 等)...", flush=True)
print("提示：Anaconda 首次加载大型科学计算库可能需要 10-30 秒，请耐心等待，请勿中断程序。", flush=True)

from app import main

if __name__ == "__main__":
    main()
