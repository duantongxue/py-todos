"""示例2：命令行记账本 —— 练习文件读写与 JSON
知识点：函数、文件读写、JSON 序列化、路径处理、异常、简单交互
"""

import json
from pathlib import Path

DATA_FILE = Path("expenses.json")


def load_expenses():
    """从 JSON 文件加载账单，文件不存在或损坏时返回空列表。"""
    if not DATA_FILE.exists():
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def save_expenses(expenses):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(expenses, f, ensure_ascii=False, indent=2)


def add_expense(amount, category, note=""):
    expenses = load_expenses()
    expenses.append({"amount": amount, "category": category, "note": note})
    save_expenses(expenses)
    print(f"已记录：{category} - {amount:.2f} 元")


def show_summary():
    expenses = load_expenses()
    if not expenses:
        print("暂无记录。")
        return
    total = sum(e["amount"] for e in expenses)
    print(f"共 {len(expenses)} 笔记录，总支出 {total:.2f} 元")
    for e in expenses:
        print(f"  - {e['category']}: {e['amount']:.2f} {e['note']}")


def main():
    while True:
        print("\n===== 简易记账本 =====")
        print("1. 记一笔  2. 查看统计  3. 退出")
        choice = input("请选择: ").strip()

        if choice == "1":
            try:
                amount = float(input("金额: "))
                category = input("类别（如 餐饮/交通）: ")
                note = input("备注（可选）: ")
                add_expense(amount, category, note)
            except ValueError:
                print("金额必须是数字！")
        elif choice == "2":
            show_summary()
        elif choice == "3":
            print("再见！")
            break
        else:
            print("无效选择，请重试。")


if __name__ == "__main__":
    main()
