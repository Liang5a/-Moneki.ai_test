"""测试夹具。

检索这块在测试里整个换成固定返回，这样测试就不用跟着知识库一起改，
跑起来也快。要看真实检索效果直接起服务问两句就行。

【阅读提示 · 与公开测评的关系】
本文件把 Retriever.search 整个 mock 成固定返回 KB-013，所以：
  - pytest 全绿 只证明"接口能返回 200 + 字段类型对"
  - pytest 全绿 不证明"检索命中了正确文档 / metrics 数字正确"
  - 真实的检索质量与指标口径只能通过 eval/run_eval.py 公开测评来验证
公开测评跑的是真实服务（uvicorn 启动的进程），不会经过这里的 mock。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 写死的假文档正文。无论测试问什么问题，检索都会返回这一段话。
FAKE_TEXT = "退款政策 v2 > 三、时限：外卖订单在订单送达后 24 小时内可以申请退款。"


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    # VAR_DIR 指向 pytest 的临时目录：测试用的清洗表 clean.db 写在临时目录里，
    # 不污染 starter/var/ 下真实服务在用的产物。
    os.environ["VAR_DIR"] = str(tmp_path_factory.mktemp("var"))

    # 清掉 LLM 相关环境变量，强制走 mock 模式（settings.llm_mode == "mock"）。
    # 与 test_health_ok 里断言 body["llm_mode"] == "mock" 配套。
    for key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        os.environ.pop(key, None)

    from fastapi.testclient import TestClient

    from kbqa import retriever as retriever_module
    from kbqa import server

    def fake_search(self, query, top_k=5, **kwargs):
        # 【关键风险点】不管 query 是什么，永远只返回 KB-013 这一条命中，
        # score 写死 42.0。这意味着：
        #   - 测试永远不触发真实的 BM25 打分、别名扩展、时效过滤、补齐逻辑
        #   - R01~R15 那 15 道检索题在 pytest 里根本不会被验证
        #   - "检索命中率 95%" 这种交接文档里的说法，pytest 无法佐证也无法证伪
        hit = retriever_module.Hit(
            doc_id="KB-013",
            chunk_id="KB-013#1",
            score=42.0,
            text=FAKE_TEXT,
            source_text=FAKE_TEXT,
            meta={"title": "退款政策 v2", "status": "现行"},
        )
        return retriever_module.SearchResult(
            hits=[hit][:top_k],
            query=query,
            terms=[],
            expansions=[],
            filtered=[],
            coverage=1.0,  # 覆盖率写死 1.0， planner 的"越界判断"在测试里也失效
        )

    # 用 fake_search 替换 Retriever 类的 search 方法（影响整个类，不只是实例）。
    retriever_module.Retriever.search = fake_search

    # 返回 FastAPI 的测试客户端。测试全程不会监听 8000 端口，只在内存里调 app。
    return TestClient(server.app)
