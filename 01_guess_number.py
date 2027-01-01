"""示例1：猜数字游戏 —— 练习基础语法
知识点：变量、循环、条件判断、输入处理、异常处理、random 模块
"""

import random


def main():
    secret = random.randint(1, 100)
    max_attempts = 7
    attempts = 0

    print("=== 猜数字游戏 ===")
    print(f"我已想好一个 1-100 之间的数字，你有 {max_attempts} 次机会。")

    while attempts < max_attempts:
        try:
            guess = int(input("请输入你的猜测: "))
        except ValueError:
            print("请输入有效数字！")
            continue

        attempts += 1
        if guess < secret:
            print("太小了！")
        elif guess > secret:
            print("太大了！")
        else:
            print(f"恭喜！你用了 {attempts} 次猜中了数字 {secret}。")
            break
    else:
        print(f"游戏结束，正确答案是 {secret}。")


if __name__ == "__main__":
    main()
