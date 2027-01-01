"""示例3：词频统计 —— 练习字符串、字典与标准库
知识点：正则表达式、collections.Counter、文件读写、函数抽象
"""

import re
from collections import Counter
from pathlib import Path

SAMPLE_FILE = Path("sample.txt")


def count_words(text):
    """统计文本中每个单词出现的次数，返回 Counter 对象。"""
    words = re.findall(r"\b\w+\b", text.lower())
    return Counter(words)


def main():
    # 若当前目录有 sample.txt 则读取它，否则创建示例文件
    if SAMPLE_FILE.exists():
        text = SAMPLE_FILE.read_text(encoding="utf-8")
    else:
        text = (
            "Python is great. Python is fun.\n"
            "Learning Python by doing is the best way.\n"
            "Practice makes perfect, so keep coding in Python."
        )
        SAMPLE_FILE.write_text(text, encoding="utf-8")
        print("已创建 sample.txt，你可以修改它再运行。")

    counter = count_words(text)
    print("\n词频统计（前 10）:")
    for word, count in counter.most_common(10):
        print(f"  {word:<12} {count}")


if __name__ == "__main__":
    main()
