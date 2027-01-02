"""Agent 学习包测试 —— 全部离线运行，验证工具、LCEL 链与 LangGraph 循环。"""

import unittest

from agent_app import agent, chain
from agent_app.tools import calculator, get_weather


class ToolsTest(unittest.TestCase):
    def test_calculator(self):
        self.assertEqual(calculator.invoke({"expression": "12 * 5 + 3"}), "12 * 5 + 3 = 63")
        self.assertIn("计算失败", calculator.invoke({"expression": "__import__('os')"}))
        self.assertIn("计算失败", calculator.invoke({"expression": "1 / 0"}))

    def test_calculator_rejects_code_injection(self):
        """安全测试：绝不能执行任意 Python 代码。"""
        result = calculator.invoke({"expression": "open('secret.txt').read()"})
        self.assertIn("计算失败", result)

    def test_get_weather(self):
        self.assertIn("晴", get_weather.invoke({"city": "北京"}))
        self.assertIn("暂无", get_weather.invoke({"city": "火星"}))


class ChainTest(unittest.TestCase):
    def test_chain_runs_offline(self):
        out = chain.ask("你好")
        self.assertIn("你好", out)


class AgentGraphTest(unittest.TestCase):
    def test_agent_calls_calculator(self):
        result = agent.run("帮我算 6 * 7", verbose=False)
        self.assertIn("42", result)

    def test_agent_calls_weather(self):
        result = agent.run("上海天气怎么样", verbose=False)
        self.assertIn("多云", result)

    def test_agent_direct_answer_without_tool(self):
        result = agent.run("随便聊两句", verbose=False)
        self.assertIn("离线模型收到", result)

    def test_graph_has_expected_nodes(self):
        """检查编译后的图包含 agent 与 tools 两个节点。"""
        nodes = set(agent.build_agent().get_graph().nodes)
        self.assertIn("agent", nodes)
        self.assertIn("tools", nodes)


if __name__ == "__main__":
    unittest.main()
